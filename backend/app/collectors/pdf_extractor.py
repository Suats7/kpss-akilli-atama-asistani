from __future__ import annotations

import io
import re

from pypdf import PdfReader

from app.security.sanitizer import sanitize_plain_text
from app.security.ssrf import SSRFBlockedError, validate_official_url

_OFFICIAL_URL_RE = re.compile(
    r"https://[A-Za-z0-9.\-]+\.(?:gov|edu|bel)\.tr(?:/[^\s<>\"')\].,;]*)?",
    re.IGNORECASE,
)


def extract_text_from_pdf_bytes(
    pdf_bytes: bytes,
    *,
    max_pages: int = 15,
    max_chars: int = 20000,
) -> str:
    """PDF baytlarından güvenli biçimde düz metin çıkarır; bozuk/şifreli PDF'te çökmez."""
    if not pdf_bytes or not pdf_bytes.lstrip().startswith(b"%PDF-"):
        return ""
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes), strict=False)
        if getattr(reader, "is_encrypted", False):
            try:
                reader.decrypt("")
            except Exception:
                return ""
        chunks: list[str] = []
        total_len = 0
        for page in reader.pages[:max_pages]:
            try:
                raw_page = page.extract_text() or ""
            except Exception:
                continue
            cleaned = sanitize_plain_text(raw_page, max_len=max_chars)
            if cleaned:
                chunks.append(cleaned)
                total_len += len(cleaned)
                if total_len >= max_chars:
                    break
        merged = " ".join(chunks)
        return sanitize_plain_text(merged, max_len=max_chars)
    except Exception:
        return ""


def extract_official_url_from_text(text: str) -> str | None:
    """Metin içindeki ilk doğrulanmış resmî HTTPS (.gov.tr/.edu.tr/.bel.tr) URL'sini döner."""
    if not text:
        return None
    for match in _OFFICIAL_URL_RE.finditer(text):
        candidate = match.group(0).rstrip(".,;:)")
        try:
            return validate_official_url(candidate, resolve_dns=False)
        except SSRFBlockedError:
            continue
    return None
