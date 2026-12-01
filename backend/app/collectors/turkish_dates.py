from __future__ import annotations

import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

TR_TZ = ZoneInfo("Europe/Istanbul")

_MONTH_MAP: dict[str, int] = {
    "ocak": 1,
    "şubat": 2,
    "subat": 2,
    "mart": 3,
    "nisan": 4,
    "mayıs": 5,
    "mayis": 5,
    "haziran": 6,
    "temmuz": 7,
    "ağustos": 8,
    "agustos": 8,
    "eylül": 9,
    "eylul": 9,
    "ekim": 10,
    "kasım": 11,
    "kasim": 11,
    "aralık": 12,
    "aralik": 12,
}

_DOT_RANGE_RE = re.compile(
    r"(\d{1,2})\.(\d{1,2})\.(\d{4})\s*[-–]\s*(\d{1,2})\.(\d{1,2})\.(\d{4})"
)
_MONTH_PATTERN = "|".join(sorted(_MONTH_MAP.keys(), key=len, reverse=True))
_TEXT_RANGE_RE = re.compile(
    rf"(\d{{1,2}})\s+({_MONTH_PATTERN})(?:\s+(\d{{4}}))?\s*[-–]\s*(\d{{1,2}})\s+({_MONTH_PATTERN})(?:\s+(\d{{4}}))?",
    re.IGNORECASE,
)
_SINGLE_TEXT_RE = re.compile(
    rf"(\d{{1,2}})\s+({_MONTH_PATTERN})\s+(\d{{4}})",
    re.IGNORECASE,
)
_SINGLE_DOT_RE = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4})")


def _month_num(raw: str) -> int | None:
    return _MONTH_MAP.get(raw.strip().lower())


def parse_turkish_date_range(
    text: str | None,
    *,
    reference_now: datetime | None = None,
) -> tuple[datetime, datetime] | None:
    """Türkçe tarih aralıklarını ('30 Kasım - 15 Aralık', '13 Ocak - 20 Ocak', '02.12.2026 - 09.12.2026') UTC datetime çiftine çevirir."""
    if not text:
        return None

    ref = reference_now or datetime.now(timezone.utc)
    ref_tr = ref.astimezone(TR_TZ) if ref.tzinfo else ref.replace(tzinfo=timezone.utc).astimezone(TR_TZ)

    dot_m = _DOT_RANGE_RE.search(text)
    if dot_m:
        d1, m1, y1, d2, m2, y2 = (int(dot_m.group(i)) for i in range(1, 7))
        try:
            start_tr = datetime(y1, m1, d1, 0, 0, 0, tzinfo=TR_TZ)
            end_tr = datetime(y2, m2, d2, 23, 59, 59, tzinfo=TR_TZ)
            return start_tr.astimezone(timezone.utc), end_tr.astimezone(timezone.utc)
        except ValueError:
            return None

    txt_m = _TEXT_RANGE_RE.search(text)
    if txt_m:
        d1 = int(txt_m.group(1))
        m1 = _month_num(txt_m.group(2))
        y1 = int(txt_m.group(3)) if txt_m.group(3) else None
        d2 = int(txt_m.group(4))
        m2 = _month_num(txt_m.group(5))
        y2 = int(txt_m.group(6)) if txt_m.group(6) else None
        if m1 is None or m2 is None:
            return None

        base_year = ref_tr.year
        if y1 is None and y2 is None:
            # Yıl sonundayken (Kasım/Aralık) Ocak/Şubat tarihleri gelirse gelecek yıl kabul et
            if ref_tr.month >= 10 and m1 <= 3:
                y1 = base_year + 1
            elif ref_tr.month <= 2 and m1 >= 11:
                y1 = base_year - 1
            else:
                y1 = base_year
            y2 = y1 + 1 if m2 < m1 else y1
        elif y1 is None and y2 is not None:
            y1 = y2 - 1 if m1 > m2 else y2
        elif y2 is None and y1 is not None:
            y2 = y1 + 1 if m2 < m1 else y1

        assert y1 is not None and y2 is not None
        try:
            start_tr = datetime(y1, m1, d1, 0, 0, 0, tzinfo=TR_TZ)
            end_tr = datetime(y2, m2, d2, 23, 59, 59, tzinfo=TR_TZ)
            return start_tr.astimezone(timezone.utc), end_tr.astimezone(timezone.utc)
        except ValueError:
            return None

    return None


def parse_single_turkish_date(text: str | None) -> datetime | None:
    """Tekil Türkçe tarihi ('27 Kasım 2026' veya '30.11.2026') UTC datetime'a çevirir."""
    if not text:
        return None
    m_txt = _SINGLE_TEXT_RE.search(text)
    if m_txt:
        day = int(m_txt.group(1))
        month = _month_num(m_txt.group(2))
        year = int(m_txt.group(3))
        if month:
            try:
                return datetime(year, month, day, 9, 0, 0, tzinfo=TR_TZ).astimezone(timezone.utc)
            except ValueError:
                return None
    m_dot = _SINGLE_DOT_RE.search(text)
    if m_dot:
        day, month, year = int(m_dot.group(1)), int(m_dot.group(2)), int(m_dot.group(3))
        try:
            return datetime(year, month, day, 9, 0, 0, tzinfo=TR_TZ).astimezone(timezone.utc)
        except ValueError:
            return None
    return None
