from __future__ import annotations

import hashlib
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.collectors.base import BaseCollector, RawAnnouncementDTO

_INST_KEYWORDS = ("personel", "alıma", "alım", "kpss", "memur", "mühendis", "tekniker", "sözleşmeli")


class InstitutionalCollector(BaseCollector):
    """Bakanlık, üniversite ve belediyelerin personel duyuru sayfaları için genel resmî adaptör."""

    def __init__(
        self,
        *,
        source_code: str,
        institution_type: str,
        institution_label: str,
        fetcher=None,
    ) -> None:
        super().__init__(fetcher=fetcher)
        self.source_code = source_code
        self.institution_type = institution_type
        self.institution_label = institution_label

    def parse_payload(self, payload: bytes, final_url: str) -> list[RawAnnouncementDTO]:
        soup = BeautifulSoup(payload.decode("utf-8", errors="ignore"), "html.parser")
        items: list[RawAnnouncementDTO] = []
        pub, start, end = self._default_dates()
        seen: set[str] = set()
        for link_el in soup.select("a[href]"):
            title = self._clean(link_el.get_text(" "), 300)
            if len(title) < 12 or not any(kw in title.lower() for kw in _INST_KEYWORDS):
                continue
            safe_url = self._safe_link(urljoin(final_url, str(link_el["href"])), final_url)
            if safe_url in seen:
                continue
            seen.add(safe_url)
            ext_id = f"{self.source_code.upper()}-{hashlib.sha256((title + safe_url).encode()).hexdigest()[:12]}"
            items.append(
                RawAnnouncementDTO(
                    source_code=self.source_code,
                    external_id=ext_id,
                    title=title,
                    institution_name=self.institution_label,
                    institution_type=self.institution_type,
                    recruitment_type="SOZLESMELI_4B",
                    source_url=safe_url,
                    published_at=pub,
                    application_start=start,
                    application_end=end,
                    official_conditions_text=title,
                )
            )
            if len(items) >= 20:
                break
        return items
