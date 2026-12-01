from __future__ import annotations

import hashlib
import time
from datetime import timedelta
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.collectors.base import BaseCollector, RawAnnouncementDTO
from app.collectors.pdf_extractor import extract_official_url_from_text
from app.collectors.turkish_dates import parse_single_turkish_date, parse_turkish_date_range
from app.db.base import utc_now
from app.matching.catalogs import fold_ascii_tr

_OSYM_KEYWORDS = (
    "kpss",
    "ekpss",
    "tercih",
    "yerlestirme",
    "kilavuz",
    "atama",
    "kamu personeli",
)

_PRIORITY_PLACEMENT_KEYWORDS = ("tercih", "yerlestirme", "kilavuz", "atama", "basvuru")


class OsymCollector(BaseCollector):
    """ÖSYM (/Duyurular/Index) KPSS yerleştirme, tercih kılavuzu ve sınav duyuruları toplayıcısı."""

    source_code = "osym"
    institution_type = "MERKEZI_ATAMA"
    default_recruitment_type = "MERKEZI_ATAMA"

    def __init__(self, fetcher=None, *, max_detail_fetches: int = 6, polite_delay: float = 0.15) -> None:
        super().__init__(fetcher=fetcher)
        self.max_detail_fetches = max_detail_fetches
        self.polite_delay = polite_delay

    def collect(self, feed_url: str) -> list[RawAnnouncementDTO]:
        with self.fetcher.open_session() as session:
            raw_bytes, final_url = self.fetcher.fetch_bytes(feed_url, client=session)
            base_items = self.parse_payload(raw_bytes, final_url)
            enriched: list[RawAnnouncementDTO] = []
            detail_fetches = 0

            for dto in base_items:
                title_fold = fold_ascii_tr(dto.title)
                should_fetch_detail = (
                    detail_fetches < self.max_detail_fetches
                    and dto.source_url != final_url
                    and (
                        any(pk in title_fold for pk in _PRIORITY_PLACEMENT_KEYWORDS)
                        or detail_fetches < 3
                    )
                )
                if not should_fetch_detail:
                    enriched.append(dto)
                    continue

                detail_fetches += 1
                try:
                    if detail_fetches > 1 and self.polite_delay > 0:
                        time.sleep(self.polite_delay)
                    det_bytes, det_url = self.fetcher.fetch_bytes(
                        dto.source_url,
                        referer=final_url,
                        client=session,
                    )
                    det_soup = BeautifulSoup(det_bytes.decode("utf-8", errors="ignore"), "html.parser")
                    for tag in det_soup(["script", "style", "nav", "header", "footer"]):
                        tag.decompose()
                    body_text = self._clean(det_soup.get_text(" "), 6000)

                    # Detay sayfasında doğrudan ÖSYM PDF kılavuz linki varsa metne ekle
                    guide_links = [
                        self._safe_link(urljoin(det_url, str(a["href"])), det_url)
                        for a in det_soup.select('a[href$=".pdf"], a[href*=".pdf"]')
                    ]
                    extra_pdf_note = f" İlgili Kılavuz/Belge: {guide_links[0]}" if guide_links else ""
                    merged_text = self._clean(f"{body_text}{extra_pdf_note}", 6000) or dto.official_conditions_text

                    date_range = parse_turkish_date_range(merged_text, reference_now=dto.published_at)
                    start_dt, end_dt = date_range if date_range else (dto.application_start, dto.application_end)
                    guide_url = extract_official_url_from_text(extra_pdf_note) or dto.source_url

                    enriched.append(
                        RawAnnouncementDTO(
                            source_code=dto.source_code,
                            external_id=dto.external_id,
                            title=dto.title,
                            institution_name=dto.institution_name,
                            institution_type=dto.institution_type,
                            recruitment_type=dto.recruitment_type,
                            source_url=guide_url if guide_url.endswith(".pdf") else dto.source_url,
                            published_at=dto.published_at,
                            application_start=start_dt,
                            application_end=end_dt,
                            official_conditions_text=merged_text,
                        )
                    )
                except Exception:
                    enriched.append(dto)

            return enriched

    def parse_payload(self, payload: bytes, final_url: str) -> list[RawAnnouncementDTO]:
        soup = BeautifulSoup(payload.decode("utf-8", errors="ignore"), "html.parser")
        items: list[RawAnnouncementDTO] = []
        now = utc_now()
        seen: set[str] = set()
        for link_el in soup.select("a[href]"):
            title = self._clean(link_el.get_text(" "), 300)
            title_fold = fold_ascii_tr(title)
            if len(title) < 12 or not any(kw in title_fold for kw in _OSYM_KEYWORDS):
                continue

            href = str(link_el["href"]).strip()
            # Kategori filtre linklerini (/SinavGrubu/Index/...) ilan olarak alma
            if "/sinavgrubu/" in href.lower() or href.startswith("#"):
                continue

            safe_url = self._safe_link(urljoin(final_url, href), final_url)
            if safe_url in seen:
                continue
            seen.add(safe_url)

            pub_date = parse_single_turkish_date(title) or now
            # Duyuru yayımından itibaren 21 günlük aktif takip penceresi (eski duyurular otomatik EXPIRED olur)
            app_start = pub_date
            app_end = pub_date + timedelta(days=21)

            ext_id = f"OSYM-{hashlib.sha256(safe_url.encode('utf-8')).hexdigest()[:16]}"
            items.append(
                RawAnnouncementDTO(
                    source_code=self.source_code,
                    external_id=ext_id,
                    title=title,
                    institution_name="ÖSYM (Merkezi Yerleştirme & KPSS)",
                    institution_type=self.institution_type,
                    recruitment_type=self.default_recruitment_type,
                    source_url=safe_url,
                    published_at=pub_date,
                    application_start=app_start,
                    application_end=app_end,
                    official_conditions_text=(
                        f"ÖSYM resmî duyurusu: {title}. Merkezi yerleştirme ve tercih işlemleri için "
                        "kılavuz koşullarını ve nitelik kodlarını ÖSYM üzerinden inceleyiniz."
                    ),
                )
            )
            if len(items) >= 15:
                break
        return items
