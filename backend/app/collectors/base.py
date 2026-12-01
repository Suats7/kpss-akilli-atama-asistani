from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from urllib.parse import urljoin
from xml.etree.ElementTree import Element

import defusedxml.ElementTree as DefusedET
import httpx

from app.db.base import utc_now
from app.security.sanitizer import sanitize_plain_text
from app.security.ssrf import SSRFBlockedError, validate_official_url

MAX_RESPONSE_BYTES = 5 * 1024 * 1024  # 5 MB akış limiti
DEFAULT_TIMEOUT_SECONDS = 12.0
MAX_REDIRECTS = 3

DEFAULT_BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/rss+xml, application/xml, text/html, application/pdf;q=0.9, */*;q=0.8",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.5",
}


class CollectorFetchError(RuntimeError):
    """Resmî kaynak erişim veya ayrıştırma hatası."""


@dataclass(frozen=True)
class RawAnnouncementDTO:
    source_code: str
    external_id: str
    title: str
    institution_name: str
    institution_type: str
    recruitment_type: str
    source_url: str
    published_at: datetime
    application_start: datetime
    application_end: datetime
    official_conditions_text: str
    extra_hints: dict[str, object] = field(default_factory=dict)

    def compute_content_hash(self) -> str:
        payload = "|".join(
            [
                self.source_code,
                self.external_id,
                self.title,
                self.source_url,
                self.official_conditions_text[:1000],
            ]
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class SafeHttpFetcher:
    """SSRF, redirect zinciri ve büyük boyutlu yanıt korumalı HTTP istemcisi."""

    def __init__(self, client: httpx.Client | None = None, *, resolve_dns: bool = True) -> None:
        self._external_client = client
        self._resolve_dns = resolve_dns

    @contextmanager
    def open_session(self) -> Iterator[httpx.Client]:
        if self._external_client is not None:
            yield self._external_client
            return
        client = httpx.Client(timeout=DEFAULT_TIMEOUT_SECONDS, follow_redirects=False)
        try:
            yield client
        finally:
            client.close()

    def fetch_bytes(
        self,
        url: str,
        *,
        referer: str | None = None,
        client: httpx.Client | None = None,
    ) -> tuple[bytes, str]:
        current_url = validate_official_url(url, resolve_dns=self._resolve_dns)
        headers = dict(DEFAULT_BROWSER_HEADERS)
        if referer:
            headers["Referer"] = validate_official_url(referer, resolve_dns=False)

        active_client = client or self._external_client
        own_client = active_client is None
        if active_client is None:
            active_client = httpx.Client(timeout=DEFAULT_TIMEOUT_SECONDS, follow_redirects=False)

        try:
            for _ in range(MAX_REDIRECTS + 1):
                with active_client.stream("GET", current_url, headers=headers) as resp:
                    if resp.status_code in {301, 302, 303, 307, 308}:
                        location = resp.headers.get("location")
                        if not location:
                            raise CollectorFetchError("Yönlendirme yanıtında Location başlığı eksik.")
                        next_url = urljoin(current_url, location)
                        current_url = validate_official_url(next_url, resolve_dns=self._resolve_dns)
                        continue

                    if resp.status_code >= 400:
                        raise CollectorFetchError(
                            f"Resmî kaynak HTTP {resp.status_code} hatası döndürdü: {current_url}"
                        )

                    chunks: list[bytes] = []
                    total = 0
                    for chunk in resp.iter_bytes(chunk_size=16384):
                        total += len(chunk)
                        if total > MAX_RESPONSE_BYTES:
                            raise CollectorFetchError("Kaynak yanıt boyutu 5 MB güvenlik sınırını aştı.")
                        chunks.append(chunk)
                    return b"".join(chunks), current_url

            raise CollectorFetchError("Maksimum yönlendirme sayısı (3) aşıldı.")
        except SSRFBlockedError:
            raise
        except httpx.HTTPError as exc:
            raise CollectorFetchError(f"Ağ bağlantı hatası: {exc}") from exc
        finally:
            if own_client:
                active_client.close()


def parse_rss_xml_safely(xml_bytes: bytes) -> Element:
    """defusedxml ile XXE ve entity expansion saldırılarına karşı güvenli XML ayrıştırma."""
    return DefusedET.fromstring(xml_bytes)


class BaseCollector(ABC):
    source_code: str
    institution_type: str
    default_recruitment_type: str = "SOZLESMELI_4B"

    def __init__(self, fetcher: SafeHttpFetcher | None = None) -> None:
        self.fetcher = fetcher or SafeHttpFetcher()

    @abstractmethod
    def parse_payload(self, payload: bytes, final_url: str) -> list[RawAnnouncementDTO]:
        """Ham HTML veya RSS/XML içeriğini doğrulanmış RawAnnouncementDTO listesine dönüştürür."""

    def collect(self, feed_url: str) -> list[RawAnnouncementDTO]:
        raw_bytes, final_url = self.fetcher.fetch_bytes(feed_url)
        return self.parse_payload(raw_bytes, final_url)

    def _safe_link(self, raw_link: str | None, fallback_url: str) -> str:
        if not raw_link:
            return fallback_url
        candidate = urljoin(fallback_url, raw_link.strip())
        try:
            return validate_official_url(candidate, resolve_dns=False)
        except SSRFBlockedError:
            return fallback_url

    @staticmethod
    def _default_dates() -> tuple[datetime, datetime, datetime]:
        now = utc_now()
        return now, now, now + timedelta(days=15)

    @staticmethod
    def _clean(text: str | None, max_len: int = 3000) -> str:
        return sanitize_plain_text(text, max_len=max_len)
