from __future__ import annotations

import re
from dataclasses import dataclass

_TR_LOWER_MAP = str.maketrans(
    {
        "İ": "i",
        "I": "ı",
        "Ş": "ş",
        "Ğ": "ğ",
        "Ü": "ü",
        "Ö": "ö",
        "Ç": "ç",
    }
)

_ASCII_FOLD_MAP = str.maketrans(
    {
        "ç": "c",
        "ğ": "g",
        "ı": "i",
        "ö": "o",
        "ş": "s",
        "ü": "u",
    }
)


def normalize_tr(value: str | None) -> str:
    """Türkçe karakter kurallarına uygun normalize metin üretir."""
    if not value:
        return ""
    lowered = value.translate(_TR_LOWER_MAP).lower()
    cleaned = re.sub(r"[^a-z0-9çğıöşü]+", " ", lowered)
    return re.sub(r"\s+", " ", cleaned).strip()


def fold_ascii_tr(value: str | None) -> str:
    """Türkçe karakterleri ASCII karşılıklarına katlayarak esnek eşleşme anahtarı üretir."""
    norm = normalize_tr(value)
    folded = norm.translate(_ASCII_FOLD_MAP)
    # "ve" bağlacını normalize karşılaştırmada opsiyonel hale getir
    tokens = [tok for tok in folded.split() if tok != "ve"]
    return " ".join(tokens)


DEFAULT_SCORE_TYPE_BY_LEVEL: dict[str, str] = {
    "ORTAOGRETIM": "P94",
    "ONLISANS": "P93",
    "LISANS": "P3",
}

ALLOWED_SCORE_TYPES_BY_LEVEL: dict[str, set[str]] = {
    "ORTAOGRETIM": {"P94"},
    "ONLISANS": {"P93"},
    "LISANS": {"P3"} | {f"P{i}" for i in range(1, 49)},
}

GENERAL_GRADUATION_CODES: dict[str, str] = {
    "ORTAOGRETIM": "2001",
    "ONLISANS": "3001",
    "LISANS": "4001",
}

# Atama/güvenlik aşamasında kurumca incelenen özel nitelik kodları (adayın önceden yüklemesi zorunlu değildir)
SPECIAL_ATTESTATION_CODES: frozenset[str] = frozenset({"7225", "7257", "7300"})

LICENSE_TO_CODE: dict[str, str] = {
    "B": "6551",
    "C": "7322",
    "D": "7322",
    "E": "7322",
}

CERTIFICATE_ALIASES: dict[str, tuple[str, ...]] = {
    "6225": (
        "meb bilgisayar isletmenligi",
        "bilgisayar isletmeni sertifikasi",
        "bilgisayar isletmenligi",
        "6225",
    ),
    "7361": (
        "ozel guvenlik kimlik karti",
        "5188",
        "7361",
    ),
}


@dataclass(frozen=True)
class DepartmentEntry:
    education_level: str
    name: str
    codes: tuple[str, ...]
    aliases: tuple[str, ...]


DEPARTMENT_CATALOG: tuple[DepartmentEntry, ...] = (
    # Ortaöğretim
    DepartmentEntry(
        education_level="ORTAOGRETIM",
        name="Bilgisayar",
        codes=("2001", "2023"),
        aliases=(
            "bilgisayar",
            "bilisim teknolojileri",
            "bilisim",
            "web programciligi",
            "ag isletmenligi",
            "veri tabani programciligi",
        ),
    ),
    DepartmentEntry(
        education_level="ORTAOGRETIM",
        name="Elektrik-Elektronik Teknolojisi",
        codes=("2001", "2047"),
        aliases=("elektrik elektronik teknolojisi", "elektrik", "elektronik"),
    ),
    DepartmentEntry(
        education_level="ORTAOGRETIM",
        name="Büro Yönetimi",
        codes=("2001", "2061"),
        aliases=("buro yonetimi", "buro yonetimi sekreterlik", "sekreterlik"),
    ),
    DepartmentEntry(
        education_level="ORTAOGRETIM",
        name="Adalet / İtfaiyecilik / Güvenlik",
        codes=("2001", "2065"),
        aliases=("adalet ortaogretim", "itfaiyecilik yangin guvenligi", "ozel guvenlik lise"),
    ),
    DepartmentEntry(
        education_level="ORTAOGRETIM",
        name="Muhasebe ve Finansman",
        codes=("2001", "2077"),
        aliases=("muhasebe finansman", "muhasebe lise"),
    ),
    DepartmentEntry(
        education_level="ORTAOGRETIM",
        name="Acil Tıp Teknisyenliği / Hemşire Yardımcılığı",
        codes=("2001", "2111"),
        aliases=("acil tip teknisyenligi", "hemsire yardimciligi", "saglik hizmetleri lise"),
    ),
    DepartmentEntry(
        education_level="ORTAOGRETIM",
        name="Genel Lise / Düz Lise",
        codes=("2001",),
        aliases=("genel lise", "duz lise", "anadolu lisesi", "tum ortaogretim"),
    ),
    # Ön Lisans
    DepartmentEntry(
        education_level="ONLISANS",
        name="Bilgisayar Programcılığı",
        codes=("3001", "3249"),
        aliases=(
            "bilgisayar programciligi",
            "bilgisayar teknolojisi",
            "bilgisayar operatorlugu",
            "bilgisayar",
        ),
    ),
    DepartmentEntry(
        education_level="ONLISANS",
        name="Elektrik",
        codes=("3001", "3293"),
        aliases=("elektrik", "elektrik teknolojisi", "elektrik elektronik onlisans"),
    ),
    DepartmentEntry(
        education_level="ONLISANS",
        name="Makine / Mekatronik (Ön Lisans)",
        codes=("3001", "3290"),
        aliases=("makine on lisans", "makine teknolojisi", "mekatronik"),
    ),
    DepartmentEntry(
        education_level="ONLISANS",
        name="İnşaat Teknolojisi",
        codes=("3001", "3361"),
        aliases=("insaat teknolojisi", "insaat teknikerligi"),
    ),
    DepartmentEntry(
        education_level="ONLISANS",
        name="Harita ve Kadastro",
        codes=("3001", "3366"),
        aliases=("harita kadastro", "harita teknikerligi"),
    ),
    DepartmentEntry(
        education_level="ONLISANS",
        name="Adalet",
        codes=("3001", "3003"),
        aliases=("adalet", "adalet meslek yuksekokulu"),
    ),
    DepartmentEntry(
        education_level="ONLISANS",
        name="İlk ve Acil Yardım (Paramedik)",
        codes=("3001", "3005"),
        aliases=("ilk acil yardim", "paramedik"),
    ),
    DepartmentEntry(
        education_level="ONLISANS",
        name="Tıbbi Dokümantasyon ve Sekreterlik",
        codes=("3001", "3047"),
        aliases=("tibbi dokumantasyon sekreterlik", "tibbi sekreterlik"),
    ),
    DepartmentEntry(
        education_level="ONLISANS",
        name="Özel Güvenlik ve Koruma",
        codes=("3001", "3095"),
        aliases=("ozel guvenlik koruma", "guvenlik koruma"),
    ),
    DepartmentEntry(
        education_level="ONLISANS",
        name="Büro Yönetimi ve Yönetici Asistanlığı",
        codes=("3001", "3179"),
        aliases=("buro yonetimi yonetici asistanligi", "buro yonetimi"),
    ),
    DepartmentEntry(
        education_level="ONLISANS",
        name="Muhasebe ve Vergi Uygulamaları",
        codes=("3001", "3319"),
        aliases=("muhasebe vergi uygulamalari", "muhasebe", "bilgisayarli muhasebe"),
    ),
    DepartmentEntry(
        education_level="ONLISANS",
        name="Diğer Ön Lisans Programları",
        codes=("3001",),
        aliases=("diger on lisans", "tum onlisans"),
    ),
    # Lisans
    DepartmentEntry(
        education_level="LISANS",
        name="Elektrik-Elektronik Mühendisliği",
        codes=("4001", "4611"),
        aliases=(
            "elektrik elektronik muhendisligi",
            "elektrik elektronik muh",
            "elektrik muhendisligi",
        ),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="Elektronik ve Haberleşme Mühendisliği",
        codes=("4001", "4619"),
        aliases=("elektronik haberlesme muhendisligi", "elektronik muhendisligi"),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="Bilgisayar Mühendisliği",
        codes=("4001", "4531"),
        aliases=("bilgisayar muhendisligi", "yazilim muhendisligi", "bilgisayar bilimleri"),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="Makine Mühendisliği",
        codes=("4001", "4639"),
        aliases=("makine muhendisligi", "mekatronik muhendisligi"),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="İnşaat Mühendisliği",
        codes=("4001", "4669"),
        aliases=("insaat muhendisligi",),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="Çevre Mühendisliği",
        codes=("4001", "4689"),
        aliases=("cevre muhendisligi",),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="Endüstri Mühendisliği",
        codes=("4001", "4703"),
        aliases=("endustri muhendisligi", "sistem muhendisligi"),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="Mimarlık",
        codes=("4001", "4747"),
        aliases=("mimarlik",),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="Ziraat Mühendisliği",
        codes=("4001", "4825"),
        aliases=("ziraat muhendisligi", "tarla bitkileri", "bahce bitkileri"),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="Hukuk",
        codes=("4001", "4419"),
        aliases=("hukuk", "avukatlik"),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="İktisat / Ekonomi",
        codes=("4001", "4421"),
        aliases=("iktisat", "ekonomi"),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="Maliye",
        codes=("4001", "4429"),
        aliases=("maliye",),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="İşletme / Kamu Yönetimi",
        codes=("4001", "4431"),
        aliases=("isletme", "kamu yonetimi", "siyaset bilimi kamu yonetimi"),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="Hemşirelik",
        codes=("4001", "4605"),
        aliases=("hemsirelik",),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="Psikoloji",
        codes=("4001", "4131"),
        aliases=("psikoloji",),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="Sosyoloji",
        codes=("4001", "4148"),
        aliases=("sosyoloji",),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="Matematik",
        codes=("4001", "4561"),
        aliases=("matematik", "uygulamali matematik"),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="İstatistik",
        codes=("4001", "4571"),
        aliases=("istatistik",),
    ),
    DepartmentEntry(
        education_level="LISANS",
        name="Diğer Lisans Programları",
        codes=("4001",),
        aliases=("diger lisans", "tum lisans"),
    ),
)


def derive_qualification_codes(
    *,
    education_level: str,
    department_name: str,
    driver_licenses: list[str] | None = None,
    certificates: list[str] | None = None,
    manual_codes: list[str] | None = None,
) -> list[str]:
    """Adayın öğrenim düzeyi, bölümü, ehliyet ve sertifikalarından ÖSYM nitelik kodlarını türetir."""
    codes: set[str] = set()
    general = GENERAL_GRADUATION_CODES.get(education_level)
    if general:
        codes.add(general)

    dept_key = fold_ascii_tr(department_name)
    if dept_key:
        exact_matches = [
            entry
            for entry in DEPARTMENT_CATALOG
            if entry.education_level == education_level and dept_key in entry.aliases
        ]
        if exact_matches:
            for entry in exact_matches:
                codes.update(entry.codes)
        else:
            for entry in DEPARTMENT_CATALOG:
                if entry.education_level != education_level:
                    continue
                if any(alias in dept_key or dept_key in alias for alias in entry.aliases):
                    codes.update(entry.codes)

    for lic in driver_licenses or []:
        lic_norm = lic.strip().upper()
        if lic_norm in LICENSE_TO_CODE:
            codes.add(LICENSE_TO_CODE[lic_norm])

    for cert in certificates or []:
        cert_key = fold_ascii_tr(cert)
        for code, aliases in CERTIFICATE_ALIASES.items():
            if any(alias in cert_key for alias in aliases):
                codes.add(code)

    for code in manual_codes or []:
        cleaned = code.strip()
        if cleaned.isdigit() and len(cleaned) == 4:
            codes.add(cleaned)

    return sorted(codes)


def list_departments_for_level(education_level: str | None = None) -> list[dict[str, object]]:
    result: list[dict[str, object]] = []
    for entry in DEPARTMENT_CATALOG:
        if education_level and entry.education_level != education_level:
            continue
        result.append(
            {
                "education_level": entry.education_level,
                "name": entry.name,
                "qualification_codes": list(entry.codes),
            }
        )
    return result
