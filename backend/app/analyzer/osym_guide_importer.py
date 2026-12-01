from __future__ import annotations

import csv
import io
import re

from pydantic import BaseModel, Field

from app.analyzer.rule_parser import KNOWN_EXTRA_CODES, KNOWN_GRAD_CODES
from app.matching.catalogs import DEFAULT_SCORE_TYPE_BY_LEVEL, fold_ascii_tr
from app.security.sanitizer import sanitize_plain_text

MAX_TABLE_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_TABLE_ROWS = 500

_CODE_RE = re.compile(r"\b([23467]\d{3})\b")
_SCORE_TYPE_RE = re.compile(r"\b(P(?:93|94|[1-9]|[1-3]\d|4[0-8]))\b", re.IGNORECASE)


class OsymGuideRow(BaseModel):
    kadro_kodu: str
    institution_name: str
    position_title: str
    city: str = "Türkiye Geneli"
    quota: int = Field(default=1, ge=1, le=50000)
    education_level: str = "LISANS"
    score_type: str = "P3"
    min_kpss_score: float | None = None
    required_grad_codes: list[str] = Field(default_factory=list)
    required_extra_codes: list[str] = Field(default_factory=list)
    required_departments: list[str] = Field(default_factory=list)
    historical_cutoff_score: float | None = None
    historical_cutoff_period: str | None = None
    special_conditions: list[str] = Field(default_factory=list)


def decode_uploaded_table_bytes(raw_bytes: bytes) -> str:
    try:
        return raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw_bytes.decode("windows-1254", errors="replace")


def _detect_delimiter(header_line: str) -> str:
    candidates = ["\t", ";", "|", ","]
    best = ";"
    best_count = 0
    for delim in candidates:
        cnt = header_line.count(delim)
        if cnt > best_count:
            best = delim
            best_count = cnt
    return best


def _map_headers(headers: list[str]) -> dict[str, int]:
    mapping: dict[str, int] = {}
    for idx, raw_col in enumerate(headers):
        col = fold_ascii_tr(raw_col)
        if not col:
            continue
        if any(k in col for k in ("kadro kod", "tercih kod", "osym kod")) and "kadro_kodu" not in mapping:
            mapping["kadro_kodu"] = idx
        elif any(k in col for k in ("kurum", "bakanlik", "universite")) and "institution" not in mapping:
            mapping["institution"] = idx
        elif any(k in col for k in ("unvan", "pozisyon", "kadro adi", "kadro")) and "position" not in mapping:
            mapping["position"] = idx
        elif any(k in col for k in ("sehir", "yerlesim")) or col in {"il", "ili"}:
            if "city" not in mapping:
                mapping["city"] = idx
        elif any(k in col for k in ("kontenjan", "adet", "kisi")) and "quota" not in mapping:
            mapping["quota"] = idx
        elif any(k in col for k in ("ogrenim", "duzey", "seviye")) and "education_level" not in mapping:
            mapping["education_level"] = idx
        elif "puan tur" in col and "score_type" not in mapping:
            mapping["score_type"] = idx
        elif any(k in col for k in ("nitelik", "kodlar")) and "qual_codes" not in mapping:
            mapping["qual_codes"] = idx
        elif any(k in col for k in ("bolum", "mezuniyet", "alan")) and "departments" not in mapping:
            mapping["departments"] = idx
        elif any(k in col for k in ("asgari puan", "min puan")) and "min_score" not in mapping:
            mapping["min_score"] = idx
        elif any(k in col for k in ("taban", "en kucuk", "referans")) and "cutoff_score" not in mapping:
            mapping["cutoff_score"] = idx
        elif any(k in col for k in ("donem", "kilavuz")) and "cutoff_period" not in mapping:
            mapping["cutoff_period"] = idx
        elif any(k in col for k in ("ozel sart", "kosul", "aciklama")) and "special_conditions" not in mapping:
            mapping["special_conditions"] = idx
    return mapping


def _parse_float_tr(raw: str) -> float | None:
    cleaned = raw.strip().replace(",", ".")
    if not cleaned:
        return None
    m = re.search(r"(\d{2,3}(?:\.\d{1,2})?)", cleaned)
    if not m:
        return None
    val = float(m.group(1))
    if 30.0 <= val <= 100.0:
        return round(val, 2)
    return None


def _parse_int_positive(raw: str, default: int = 1) -> int:
    m = re.search(r"\d+", raw or "")
    if not m:
        return default
    return max(1, min(50000, int(m.group(0))))


def parse_osym_tabular_text(
    raw_text: str,
    *,
    default_period: str = "KPSS Merkezi Yerleştirme",
) -> tuple[list[OsymGuideRow], list[str]]:
    """CSV / TSV biçimindeki ÖSYM tercih kılavuzu tablosunu güvenli şekilde ayrıştırır."""
    text = raw_text.lstrip("\ufeff").strip()
    if not text:
        return [], ["Boş tablo metni gönderildi."]

    lines = [ln for ln in re.split(r"\r?\n", text) if ln.strip()]
    if len(lines) < 2:
        return [], ["Tabloda başlık satırına ek olarak en az bir kadro satırı bulunmalıdır."]

    delimiter = _detect_delimiter(lines[0])
    reader = csv.reader(io.StringIO("\n".join(lines)), delimiter=delimiter)
    raw_rows = list(reader)
    if len(raw_rows) < 2:
        return [], ["Tablo satırları okunamadı."]

    col_map = _map_headers(raw_rows[0])
    warnings: list[str] = []
    if "institution" not in col_map or "position" not in col_map:
        return [], [
            "Başlık satırında 'Kurum' ve 'Kadro/Unvan' sütunları tanımlanamadı. "
            "Örn: Kurum Adı;Kadro Unvanı;Şehir;Kontenjan;Nitelik Kodları;Taban Puan"
        ]

    parsed_rows: list[OsymGuideRow] = []
    data_rows = raw_rows[1:]
    if len(data_rows) > MAX_TABLE_ROWS:
        warnings.append(
            f"Tablo {len(data_rows)} satır içeriyor; güvenlik ve hız sınırı nedeniyle ilk {MAX_TABLE_ROWS} satır işlendi."
        )
        data_rows = data_rows[:MAX_TABLE_ROWS]

    for row_idx, cells in enumerate(data_rows, start=2):
        def cell(key: str) -> str:
            pos = col_map.get(key)
            if pos is None or pos >= len(cells):
                return ""
            return sanitize_plain_text(cells[pos], max_len=400)

        inst = cell("institution")
        pos_title = cell("position")
        if not inst or not pos_title:
            warnings.append(f"Satır {row_idx}: Kurum veya kadro adı boş olduğu için atlandı.")
            continue

        kadro_kodu = cell("kadro_kodu") or f"ROW-{row_idx - 1:04d}"
        city = cell("city") or "Türkiye Geneli"
        quota = _parse_int_positive(cell("quota"), default=1)

        # Nitelik kodlarını ayır
        raw_codes = sorted(set(_CODE_RE.findall(cell("qual_codes") + " " + pos_title)))
        grad_codes = [c for c in raw_codes if c in KNOWN_GRAD_CODES or c[0] in {"2", "3", "4"}]
        extra_codes = [c for c in raw_codes if c in KNOWN_EXTRA_CODES or (c not in grad_codes and c[0] in {"6", "7"})]

        # Öğrenim düzeyi tespiti
        raw_lvl = fold_ascii_tr(cell("education_level") + " " + cell("score_type"))
        if "ortaogretim" in raw_lvl or "lise" in raw_lvl or "p94" in raw_lvl:
            education_level = "ORTAOGRETIM"
        elif "onlisans" in raw_lvl or "on lisans" in raw_lvl or "p93" in raw_lvl:
            education_level = "ONLISANS"
        elif "lisans" in raw_lvl or "p3" in raw_lvl:
            education_level = "LISANS"
        elif grad_codes:
            prefix = grad_codes[0][0]
            education_level = "ORTAOGRETIM" if prefix == "2" else "ONLISANS" if prefix == "3" else "LISANS"
        else:
            education_level = "LISANS"

        if not grad_codes:
            grad_codes = [
                "2001" if education_level == "ORTAOGRETIM" else "3001" if education_level == "ONLISANS" else "4001"
            ]

        score_m = _SCORE_TYPE_RE.search(cell("score_type") or cell("education_level") or "")
        score_type = score_m.group(1).upper() if score_m else DEFAULT_SCORE_TYPE_BY_LEVEL[education_level]

        raw_depts = cell("departments")
        depts = [d.strip() for d in re.split(r"[/,|]+", raw_depts) if d.strip()] if raw_depts else []

        min_score = _parse_float_tr(cell("min_score"))
        cutoff_score = _parse_float_tr(cell("cutoff_score"))
        cutoff_period = (cell("cutoff_period") or default_period)[:64] if cutoff_score is not None else None

        raw_cond = cell("special_conditions")
        specials = [c.strip() for c in re.split(r"[|;]+", raw_cond) if c.strip()] if raw_cond else []

        parsed_rows.append(
            OsymGuideRow(
                kadro_kodu=kadro_kodu[:40],
                institution_name=inst[:220],
                position_title=pos_title[:190],
                city=city[:80],
                quota=quota,
                education_level=education_level,
                score_type=score_type,
                min_kpss_score=min_score,
                required_grad_codes=grad_codes,
                required_extra_codes=extra_codes,
                required_departments=depts,
                historical_cutoff_score=cutoff_score,
                historical_cutoff_period=cutoff_period,
                special_conditions=specials,
            )
        )

    return parsed_rows, warnings
