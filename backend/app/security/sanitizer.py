from __future__ import annotations

import re

from bs4 import BeautifulSoup

from app.security.ssrf import SSRFBlockedError, validate_official_url

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTISPACE_RE = re.compile(r"[ \t\r\n]+")


def sanitize_plain_text(raw: str | None, max_len: int = 8000) -> str:
    """HTML etiketlerini ve kontrol karakterlerini temizleyerek güvenli düz metin döndürür."""
    if not raw:
        return ""
    soup = BeautifulSoup(str(raw), "html.parser")
    for tag in soup(["script", "style", "iframe", "object", "embed", "noscript"]):
        tag.decompose()
    text = soup.get_text(" ")
    text = _CONTROL_CHARS_RE.sub("", text)
    text = _MULTISPACE_RE.sub(" ", text).strip()
    if len(text) > max_len:
        return text[: max_len - 1].rstrip() + "…"
    return text


def validate_safe_external_link(url: str) -> str:
    """Dış bağlantıların yalnızca resmî HTTPS adresleri olmasını zorunlu kılar."""
    try:
        return validate_official_url(url, resolve_dns=False)
    except SSRFBlockedError:
        return "https://www.kariyerkapisi.gov.tr/"


def wrap_untrusted_for_llm(text: str, max_len: int = 10000) -> str:
    """Prompt-injection riskine karşı dış metni temizleyip açık sınır etiketine alır."""
    cleaned = sanitize_plain_text(text, max_len=max_len)
    cleaned = cleaned.replace("</UNTRUSTED_ANNOUNCEMENT_TEXT>", "[KAPATILDI]")
    return f"<UNTRUSTED_ANNOUNCEMENT_TEXT>\n{cleaned}\n</UNTRUSTED_ANNOUNCEMENT_TEXT>"
