from __future__ import annotations

import hashlib
import time
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.collectors.base import BaseCollector, RawAnnouncementDTO, parse_rss_xml_safely
from app.collectors.pdf_extractor import (
    extract_official_url_from_text,
    extract_text_from_pdf_bytes,
)
from app.collectors.turkish_dates import parse_turkish_date_range
from app.db.base import utc_now
from app.matching.catalogs import fold_ascii_tr

_PERSONNEL_KEYWORDS = (
    "kpss",
    "personel",
    "memur",
    "muhendis",
    "teknisyen",
    "tekniker",
    "sozlesmeli",
    "kadro",
    "alim",
    "alacak",
    "isci",
    "uzman",
    "avukat",
    "mufettis",
    "hemsire",
    "ilan",
)


def _infer_institution_type(name: str) -> str:
    folded = fold_ascii_tr(name)
    if "universite" in folded or "rektorlu" in folded:
        return "UNIVERSITE"
    if "belediye" in folded or "il ozel idaresi" in folded:
        return "BELEDIYE"
    if "bakanli" in folded or "baskanli" in folded or "genel mudurlu" in folded:
        return "BAKANLIK"
    return "KAMU_KURUMU"


def _infer_recruitment_type(text: str) -> str:
    folded = fold_ascii_tr(text)
    if "isci" in folded:
        return "ISCI"
    if "sozlesmeli" in folded or "4 b" in folded or "4/b" in text.lower():
        return "SOZLESMELI_4B"
    if "merkezi" in folded:
        return "MERKEZI_ATAMA"
    return "KADROLU"


class KariyerKapisiCollector(BaseCollector):
    """Cumhurbaşkanlığı SBB Kamu İlan (kamuilan.sbb.gov.tr) & Kariyer Kapısı toplayıcısı."""

    source_code = "kariyer_kapisi"
    institution_type = "MERKEZI_PORTAL"
    default_recruitment_type = "SOZLESMELI_4B"

    def __init__(self, fetcher=None, *, max_live_pdfs: int = 12, polite_delay: float = 0.15) -> None:
        super().__init__(fetcher=fetcher)
        self.max_live_pdfs = max_live_pdfs
        self.polite_delay = polite_delay

    def collect(self, feed_url: str) -> list[RawAnnouncementDTO]:
        with self.fetcher.open_session() as session:
            raw_bytes, final_url = self.fetcher.fetch_bytes(feed_url, client=session)
            text_preview = raw_bytes.lstrip()[:200].decode("utf-8", errors="ignore").lower()
            if "<rss" in text_preview or "<?xml" in text_preview:
                return self._parse_rss(raw_bytes, final_url)

            entries = self._extract_sbb_entries(raw_bytes, final_url)
            if not entries:
                return self._parse_html(raw_bytes, final_url)

            now = utc_now()
            items: list[RawAnnouncementDTO] = []
            for idx, entry in enumerate(entries[: self.max_live_pdfs]):
                detail_text = ""
                extracted_url: str | None = None
                detail_href = entry.get("detail_href")
                if detail_href:
                    try:
                        if idx > 0 and self.polite_delay > 0:
                            time.sleep(self.polite_delay)
                        pdf_bytes, _ = self.fetcher.fetch_bytes(
                            detail_href,
                            referer=final_url,
                            client=session,
                        )
                        detail_text = extract_text_from_pdf_bytes(pdf_bytes, max_pages=10, max_chars=12000)
                        extracted_url = extract_official_url_from_text(detail_text)
                    except Exception:
                        detail_text = ""

                items.append(
                    self._build_sbb_dto(
                        institution=entry["institution"],
                        patrol=entry["patrol"],
                        date_text=entry["date_text"],
                        source_url=extracted_url or "https://kamuilan.sbb.gov.tr/",
                        conditions_text=detail_text,
                        now=now,
                    )
                )
            return items

    def parse_payload(self, payload: bytes, final_url: str) -> list[RawAnnouncementDTO]:
        text_preview = payload.lstrip()[:200].decode("utf-8", errors="ignore").lower()
        if "<rss" in text_preview or "<?xml" in text_preview:
            return self._parse_rss(payload, final_url)
        entries = self._extract_sbb_entries(payload, final_url)
        if entries:
            now = utc_now()
            return [
                self._build_sbb_dto(
                    institution=e["institution"],
                    patrol=e["patrol"],
                    date_text=e["date_text"],
                    source_url="https://kamuilan.sbb.gov.tr/",
                    conditions_text="",
                    now=now,
                )
                for e in entries[:25]
            ]
        return self._parse_html(payload, final_url)

    def _extract_sbb_entries(self, payload: bytes, final_url: str) -> list[dict[str, str]]:
        soup = BeautifulSoup(payload.decode("utf-8", errors="ignore"), "html.parser")
        entries: list[dict[str, str]] = []
        seen_keys: set[str] = set()
        for link_el in soup.select('a.xx[href*="ilanDetay"], a[href*="ilanDetay.aspx"]'):
            inst_el = link_el.select_one(".black")
            patrol_el = link_el.select_one(".patrol")
            date_el = link_el.select_one(".h5date")

            institution = self._clean(inst_el.get_text(" ") if inst_el else "", 200)
            patrol = self._clean(patrol_el.get_text(" ") if patrol_el else link_el.get_text(" "), 260)
            date_text = self._clean(date_el.get_text(" ") if date_el else "", 80)

            if not patrol or len(patrol) < 6:
                continue
            combined_fold = fold_ascii_tr(f"{institution} {patrol}")
            if not any(kw in combined_fold for kw in _PERSONNEL_KEYWORDS):
                continue

            stable_key = f"{fold_ascii_tr(institution)}|{fold_ascii_tr(patrol)}|{fold_ascii_tr(date_text)}"
            if stable_key in seen_keys:
                continue
            seen_keys.add(stable_key)

            raw_href = str(link_el.get("href", ""))
            detail_href = self._safe_link(urljoin(final_url, raw_href), final_url)
            entries.append(
                {
                    "institution": institution or "Kamu Kurumu (SBB Kamu İlan)",
                    "patrol": patrol,
                    "date_text": date_text,
                    "detail_href": detail_href,
                }
            )
        return entries

    def _build_sbb_dto(
        self,
        *,
        institution: str,
        patrol: str,
        date_text: str,
        source_url: str,
        conditions_text: str,
        now,
    ) -> RawAnnouncementDTO:
        parsed_dates = parse_turkish_date_range(date_text, reference_now=now)
        if not parsed_dates and conditions_text:
            parsed_dates = parse_turkish_date_range(conditions_text, reference_now=now)
        if parsed_dates:
            start_dt, end_dt = parsed_dates
        else:
            _, start_dt, end_dt = self._default_dates()

        # Kararlı external_id: oturum-özel `kod` parametresinden bağımsızdır
        stable_seed = f"{fold_ascii_tr(institution)}|{fold_ascii_tr(patrol)}|{fold_ascii_tr(date_text)}"
        ext_id = f"SBB-{hashlib.sha256(stable_seed.encode('utf-8')).hexdigest()[:16]}"

        title = f"{institution} — {patrol}" if institution not in patrol else patrol
        full_conditions = (
            conditions_text
            if conditions_text
            else f"{institution} {patrol}. Başvuru tarih aralığı: {date_text or 'İlan metninden kontrol ediniz'}."
        )
        return RawAnnouncementDTO(
            source_code=self.source_code,
            external_id=ext_id,
            title=self._clean(title, 310),
            institution_name=self._clean(institution, 230),
            institution_type=_infer_institution_type(institution),
            recruitment_type=_infer_recruitment_type(f"{patrol} {full_conditions[:400]}"),
            source_url=source_url,
            published_at=now,
            application_start=start_dt,
            application_end=end_dt,
            official_conditions_text=self._clean(full_conditions, 12000),
            extra_hints={"date_text": date_text},
        )

    def _parse_rss(self, payload: bytes, final_url: str) -> list[RawAnnouncementDTO]:
        root = parse_rss_xml_safely(payload)
        items: list[RawAnnouncementDTO] = []
        pub, start, end = self._default_dates()
        for item in root.findall(".//item"):
            title = self._clean(item.findtext("title"), 300)
            link = self._safe_link(item.findtext("link"), final_url)
            desc = self._clean(item.findtext("description"), 4000)
            guid = self._clean(item.findtext("guid"), 150) or hashlib.sha256(link.encode()).hexdigest()[:16]
            if not title:
                continue
            items.append(
                RawAnnouncementDTO(
                    source_code=self.source_code,
                    external_id=f"KK-{guid}",
                    title=title,
                    institution_name="Kariyer Kapısı Kamu Kurumu",
                    institution_type=self.institution_type,
                    recruitment_type=self.default_recruitment_type,
                    source_url=link,
                    published_at=pub,
                    application_start=start,
                    application_end=end,
                    official_conditions_text=desc or title,
                )
            )
        return items

    def _parse_html(self, payload: bytes, final_url: str) -> list[RawAnnouncementDTO]:
        soup = BeautifulSoup(payload.decode("utf-8", errors="ignore"), "html.parser")
        items: list[RawAnnouncementDTO] = []
        pub, start, end = self._default_dates()
        seen_links: set[str] = set()
        for link_el in soup.select("a[href]"):
            title = self._clean(link_el.get_text(" "), 300)
            if len(title) < 12:
                continue
            if not any(kw in fold_ascii_tr(title) for kw in _PERSONNEL_KEYWORDS):
                continue
            href = urljoin(final_url, str(link_el["href"]))
            safe_url = self._safe_link(href, final_url)
            if safe_url in seen_links:
                continue
            seen_links.add(safe_url)
            ext_id = f"KK-{hashlib.sha256((title + safe_url).encode()).hexdigest()[:12]}"
            items.append(
                RawAnnouncementDTO(
                    source_code=self.source_code,
                    external_id=ext_id,
                    title=title,
                    institution_name="Kariyer Kapısı Resmî Duyurusu",
                    institution_type=self.institution_type,
                    recruitment_type=self.default_recruitment_type,
                    source_url=safe_url,
                    published_at=pub,
                    application_start=start,
                    application_end=end,
                    official_conditions_text=title,
                )
            )
            if len(items) >= 25:
                break
        return items
