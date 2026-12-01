from __future__ import annotations

import hashlib
import time
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.collectors.base import BaseCollector, RawAnnouncementDTO
from app.collectors.pdf_extractor import extract_text_from_pdf_bytes
from app.collectors.turkish_dates import parse_turkish_date_range
from app.db.base import utc_now
from app.matching.catalogs import fold_ascii_tr

_RELEVANT_HTML_KEYWORDS = (
    "personel",
    "memur",
    "kpss",
    "muhendis",
    "sozlesmeli",
    "alima",
    "alim",
    "sinav",
    "kadro",
    "uzman",
    "tekniker",
    "teknisyen",
)

_PERSONNEL_PDF_KEYWORDS = (
    "kpss",
    "sozlesmeli personel",
    "4/b",
    "memur alim",
    "kamu personeli",
    "nitelik kodu",
    "p93",
    "p94",
    "p3",
    "surekli isci",
    "uzman yardimcisi",
    "mufettis yardimcisi",
    "destek personeli",
    "buro personeli",
    "koruma ve guvenlik",
)

_ACADEMIC_ONLY_MARKERS = (
    "ogretim uyesi",
    "profesör",
    "profesor",
    "docent",
    "doktor ogretim uyesi",
    "arastirma gorevlisi",
    "ogretim gorevlisi",
)


def _decode_rg_html(raw: bytes) -> str:
    head_lower = raw[:1200].lower()
    if b"windows-1254" in head_lower or b"iso-8859-9" in head_lower:
        return raw.decode("windows-1254", errors="replace")
    return raw.decode("utf-8", errors="replace")


def _is_kpss_personnel_pdf(text: str) -> bool:
    folded = fold_ascii_tr(text)
    if any(kw in folded for kw in _PERSONNEL_PDF_KEYWORDS):
        return True
    # Yalnız akademik kadro (2547) duyurularını KPSS listesine alma
    if any(m in folded for m in _ACADEMIC_ONLY_MARKERS) and "kpss" not in folded:
        return False
    return "sozlesmeli" in folded and "personel" in folded and "basvuru" in folded


class ResmiGazeteCollector(BaseCollector):
    """T.C. Resmî Gazete — Çeşitli İlanlar ve PDF personel alım duyuruları toplayıcısı."""

    source_code = "resmi_gazete"
    institution_type = "RESMI_GAZETE"
    default_recruitment_type = "SOZLESMELI_4B"

    def __init__(self, fetcher=None, *, max_pdfs: int = 10, polite_delay: float = 0.15) -> None:
        super().__init__(fetcher=fetcher)
        self.max_pdfs = max_pdfs
        self.polite_delay = polite_delay

    def collect(self, feed_url: str) -> list[RawAnnouncementDTO]:
        with self.fetcher.open_session() as session:
            home_bytes, home_url = self.fetcher.fetch_bytes(feed_url, client=session)
            home_html = _decode_rg_html(home_bytes)
            soup = BeautifulSoup(home_html, "html.parser")

            # Ana sayfadan "b - Çeşitli İlânlar" (genellikle *-4.htm) sayfasını bul
            cesitli_url: str | None = None
            for link_el in soup.select("a[href]"):
                href = str(link_el.get("href", ""))
                txt_fold = fold_ascii_tr(link_el.get_text(" "))
                if "-4.htm" in href.lower() or ("cesitli" in txt_fold and "ilan" in txt_fold):
                    cesitli_url = self._safe_link(urljoin(home_url, href), home_url)
                    break

            target_bytes = home_bytes
            target_url = home_url
            if cesitli_url and cesitli_url != home_url:
                target_bytes, target_url = self.fetcher.fetch_bytes(
                    cesitli_url,
                    referer=home_url,
                    client=session,
                )

            pdf_links = self._extract_pdf_links(target_bytes, target_url)
            if not pdf_links:
                return self.parse_payload(target_bytes, target_url)

            now = utc_now()
            items: list[RawAnnouncementDTO] = []
            for idx, (inst_title, pdf_url) in enumerate(pdf_links[: self.max_pdfs]):
                try:
                    if idx > 0 and self.polite_delay > 0:
                        time.sleep(self.polite_delay)
                    pdf_bytes, final_pdf_url = self.fetcher.fetch_bytes(
                        pdf_url,
                        referer=target_url,
                        client=session,
                    )
                    pdf_text = extract_text_from_pdf_bytes(pdf_bytes, max_pages=12, max_chars=14000)
                except Exception:
                    continue

                if not pdf_text or not _is_kpss_personnel_pdf(pdf_text):
                    continue

                inst_clean = inst_title.rstrip(":").strip() or "T.C. Resmî Gazete İlanı"
                dates = parse_turkish_date_range(pdf_text, reference_now=now)
                if dates:
                    start_dt, end_dt = dates
                else:
                    _, start_dt, end_dt = self._default_dates()

                ext_id = f"RG-{hashlib.sha256(final_pdf_url.encode('utf-8')).hexdigest()[:16]}"
                inst_fold = fold_ascii_tr(inst_clean)
                inst_type = (
                    "UNIVERSITE"
                    if "universite" in inst_fold
                    else "BELEDIYE"
                    if "belediye" in inst_fold
                    else "BAKANLIK"
                    if "bakanli" in inst_fold
                    else "RESMI_GAZETE"
                )
                items.append(
                    RawAnnouncementDTO(
                        source_code=self.source_code,
                        external_id=ext_id,
                        title=self._clean(f"{inst_clean} — Personel Alım İlanı (Resmî Gazete)", 310),
                        institution_name=self._clean(inst_clean, 230),
                        institution_type=inst_type,
                        recruitment_type="SOZLESMELI_4B" if "4/b" in pdf_text.lower() or "sözleşmeli" in pdf_text.lower() else "KADROLU",
                        source_url=final_pdf_url,
                        published_at=now,
                        application_start=start_dt,
                        application_end=end_dt,
                        official_conditions_text=pdf_text,
                    )
                )
            return items

    def _extract_pdf_links(self, payload: bytes, base_url: str) -> list[tuple[str, str]]:
        html = _decode_rg_html(payload)
        soup = BeautifulSoup(html, "html.parser")
        out: list[tuple[str, str]] = []
        seen: set[str] = set()
        for link_el in soup.select('a[href$=".pdf"], a[href*=".pdf"]'):
            href = str(link_el.get("href", "")).strip()
            if not href:
                continue
            pdf_url = self._safe_link(urljoin(base_url, href), base_url)
            if not pdf_url.lower().endswith(".pdf") or pdf_url in seen:
                continue
            seen.add(pdf_url)
            title = self._clean(link_el.get_text(" "), 260) or "Resmî Gazete İlanı"
            out.append((title, pdf_url))
        return out

    def parse_payload(self, payload: bytes, final_url: str) -> list[RawAnnouncementDTO]:
        html = _decode_rg_html(payload)
        soup = BeautifulSoup(html, "html.parser")
        items: list[RawAnnouncementDTO] = []
        pub, start, end = self._default_dates()
        seen: set[str] = set()
        for link_el in soup.select("a[href]"):
            title = self._clean(link_el.get_text(" "), 300)
            if len(title) < 12 or not any(kw in fold_ascii_tr(title) for kw in _RELEVANT_HTML_KEYWORDS):
                continue
            safe_url = self._safe_link(urljoin(final_url, str(link_el["href"])), final_url)
            if safe_url in seen:
                continue
            seen.add(safe_url)
            ext_id = f"RG-{hashlib.sha256((title + safe_url).encode()).hexdigest()[:12]}"
            items.append(
                RawAnnouncementDTO(
                    source_code=self.source_code,
                    external_id=ext_id,
                    title=title,
                    institution_name="T.C. Resmî Gazete İlanı",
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
