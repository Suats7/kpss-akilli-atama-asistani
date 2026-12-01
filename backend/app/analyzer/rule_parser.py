from __future__ import annotations

import re

from app.analyzer.schemas import ParsedAnnouncementRequirements
from app.matching.catalogs import DEFAULT_SCORE_TYPE_BY_LEVEL, fold_ascii_tr

# Bilinen ÖSYM mezuniyet ve özel nitelik kodları (kanun numarası / yıl karışmasını önler)
KNOWN_GRAD_CODES: frozenset[str] = frozenset(
    {
        "2001", "2023", "2047", "2061", "2065", "2077", "2111",
        "3001", "3003", "3005", "3047", "3095", "3179", "3249", "3290", "3293", "3319", "3361", "3366",
        "4001", "4131", "4148", "4419", "4421", "4429", "4431", "4531", "4561", "4571",
        "4605", "4611", "4619", "4639", "4669", "4689", "4703", "4747", "4825",
    }
)
KNOWN_EXTRA_CODES: frozenset[str] = frozenset(
    {"6225", "6514", "6551", "7225", "7257", "7300", "7322", "7361"}
)

_SCORE_TYPE_RE = re.compile(r"\bKPSS[-\s]*(P(?:93|94|[1-9]|[1-3]\d|4[0-8]))\b", re.IGNORECASE)
_SHORT_SCORE_RE = re.compile(r"\b(P(?:93|94|10|11|12|[1-9]))\b", re.IGNORECASE)
_MIN_SCORE_RE = re.compile(
    r"(?:en\s+az|taban\s+puan[ıi]?|asgari)\s*(\d{2}(?:[.,]\d{1,2})?)\s*(?:puan|ve\s*üzeri)?",
    re.IGNORECASE,
)
_QUAL_CODE_RE = re.compile(r"\b([23467]\d{3})\b")
_AGE_RE = re.compile(
    r"(?:azami\s*)?(\d{2})\s*yaş(?:ını\s*doldurmamış|ından\s*gün\s*almamış|sınırı)",
    re.IGNORECASE,
)
_LICENSE_RE = re.compile(r"\b([BCDE])\s*sınıfı\s*sürücü", re.IGNORECASE)
_YDS_RE = re.compile(
    r"\b(?:YDS|YÖKDİL|KPDS)(?:/YÖKDİL)?(?:'den|'dan|\s*puanı)?\s*(?:en\s*az)?\s*(\d{2})\b",
    re.IGNORECASE,
)
_QUOTA_RE = re.compile(
    r"\b(\d{1,4})\s*(?:adet|kişi|personel|mühendis|memur|teknisyen|tekniker|avukat|uzman|müfettiş|işçi|hemşire|görevli|şoför|mimar|programcı|psikolog|sosyolog)\b",
    re.IGNORECASE,
)

_DEPARTMENT_KEYWORDS: list[tuple[str, str, str, str]] = [
    ("elektrik elektronik muhendisligi", "LISANS", "Elektrik-Elektronik Mühendisliği", "4611"),
    ("elektrik elektronik muhendisi", "LISANS", "Elektrik-Elektronik Mühendisliği", "4611"),
    ("elektrik muhendisligi", "LISANS", "Elektrik-Elektronik Mühendisliği", "4611"),
    ("elektronik haberlesme muhendisligi", "LISANS", "Elektronik ve Haberleşme Mühendisliği", "4619"),
    ("bilgisayar muhendisligi", "LISANS", "Bilgisayar Mühendisliği", "4531"),
    ("bilgisayar muhendisi", "LISANS", "Bilgisayar Mühendisliği", "4531"),
    ("yazilim muhendisligi", "LISANS", "Bilgisayar Mühendisliği", "4531"),
    ("makine muhendisligi", "LISANS", "Makine Mühendisliği", "4639"),
    ("makine muhendisi", "LISANS", "Makine Mühendisliği", "4639"),
    ("insaat muhendisligi", "LISANS", "İnşaat Mühendisliği", "4669"),
    ("insaat muhendisi", "LISANS", "İnşaat Mühendisliği", "4669"),
    ("cevre muhendisligi", "LISANS", "Çevre Mühendisliği", "4689"),
    ("endustri muhendisligi", "LISANS", "Endüstri Mühendisliği", "4703"),
    ("ziraat muhendisligi", "LISANS", "Ziraat Mühendisliği", "4825"),
    ("mimarlik", "LISANS", "Mimarlık", "4747"),
    ("hukuk fakulte", "LISANS", "Hukuk", "4419"),
    ("avukat", "LISANS", "Hukuk", "4419"),
    ("maliye bolumu", "LISANS", "Maliye", "4429"),
    ("iktisat", "LISANS", "İktisat / Ekonomi", "4421"),
    ("isletme bolumu", "LISANS", "İşletme / Kamu Yönetimi", "4431"),
    ("kamu yonetimi", "LISANS", "İşletme / Kamu Yönetimi", "4431"),
    ("hemsirelik", "LISANS", "Hemşirelik", "4605"),
    ("hemsire", "LISANS", "Hemşirelik", "4605"),
    ("psikoloji", "LISANS", "Psikoloji", "4131"),
    ("sosyoloji", "LISANS", "Sosyoloji", "4148"),
    ("istatistik", "LISANS", "İstatistik", "4571"),
    ("matematik", "LISANS", "Matematik", "4561"),
    ("bilgisayar programciligi", "ONLISANS", "Bilgisayar Programcılığı", "3249"),
    ("tibbi dokumantasyon", "ONLISANS", "Tıbbi Dokümantasyon ve Sekreterlik", "3047"),
    ("ilk acil yardim", "ONLISANS", "İlk ve Acil Yardım (Paramedik)", "3005"),
    ("ozel guvenlik koruma", "ONLISANS", "Özel Güvenlik ve Koruma", "3095"),
    ("insaat teknolojisi", "ONLISANS", "İnşaat Teknolojisi", "3361"),
    ("harita kadastro", "ONLISANS", "Harita ve Kadastro", "3366"),
    ("adalet", "ONLISANS", "Adalet", "3003"),
    ("buro yonetimi", "ONLISANS", "Büro Yönetimi ve Yönetici Asistanlığı", "3179"),
    ("muhasebe vergi", "ONLISANS", "Muhasebe ve Vergi Uygulamaları", "3319"),
    ("bilisim teknolojileri", "ORTAOGRETIM", "Bilgisayar", "2023"),
    ("bilgisayar", "ORTAOGRETIM", "Bilgisayar", "2023"),
]

_PROVINCES_TR = (
    "Adana", "Adıyaman", "Afyonkarahisar", "Ağrı", "Aksaray", "Amasya", "Ankara", "Antalya",
    "Ardahan", "Artvin", "Aydın", "Balıkesir", "Bartın", "Batman", "Bayburt", "Bilecik",
    "Bingöl", "Bitlis", "Bolu", "Burdur", "Bursa", "Çanakkale", "Çankırı", "Çorum",
    "Denizli", "Diyarbakır", "Düzce", "Edirne", "Elazığ", "Erzincan", "Erzurum", "Eskişehir",
    "Gaziantep", "Giresun", "Gümüşhane", "Hakkari", "Hatay", "Iğdır", "Isparta", "İstanbul",
    "İzmir", "Kahramanmaraş", "Karabük", "Karaman", "Kars", "Kastamonu", "Kayseri", "Kırıkkale",
    "Kırklareli", "Kırşehir", "Kilis", "Kocaeli", "Konya", "Kütahya", "Malatya", "Manisa",
    "Mardin", "Mersin", "Muğla", "Muş", "Nevşehir", "Niğde", "Ordu", "Osmaniye",
    "Rize", "Sakarya", "Samsun", "Siirt", "Sinop", "Sivas", "Şanlıurfa", "Şırnak",
    "Tekirdağ", "Tokat", "Trabzon", "Tunceli", "Uşak", "Van", "Yalova", "Yozgat", "Zonguldak",
)

_POSITION_ROLE_KEYWORDS: tuple[str, ...] = (
    "muhendis",
    "tekniker",
    "teknisyen",
    "buro personeli",
    "koruma guvenlik",
    "destek personeli",
    "hemsire",
    "avukat",
    "programci",
    "cozumleyici",
    "uzman yardimcisi",
    "mufettis yardimcisi",
    "mali hizmetler",
    "memur",
    "sofor",
    "mimar",
    "psikolog",
    "sosyolog",
    "istatistikci",
    "veri hazirlama",
    "sekreter",
)

_INLINE_BULLET_SPLIT_RE = re.compile(
    r"(?=(?:\b\d{1,2}[.)]|[-•▪])\s+[A-ZÇĞİÖŞÜ])"
)
_LEADING_BULLET_RE = re.compile(r"^\s*(?:\d{1,2}[.)]|[-•▪]+)\s*")


def parse_announcement_rules(title: str, body_text: str) -> ParsedAnnouncementRequirements:
    """Ham ilan/PDF metninden deterministik kural/regex ile KPSS başvuru kriterlerini çıkarır."""
    combined = f"{title}\n{body_text}".strip()
    folded = fold_ascii_tr(combined)

    confidence = 30
    notes: list[str] = []

    # 1. Öğrenim düzeyi tespiti
    if "ortaogretim" in folded or "lise" in folded or "p94" in folded or "teknisyen" in folded:
        education_level = "ORTAOGRETIM"
    elif "on lisans" in folded or "onlisans" in folded or "p93" in folded or "tekniker" in folded:
        education_level = "ONLISANS"
    else:
        education_level = "LISANS"

    # 2. Puan türü tespiti
    score_match = _SCORE_TYPE_RE.search(combined) or _SHORT_SCORE_RE.search(combined)
    if score_match:
        score_type = score_match.group(1).upper()
        if score_type == "P94":
            education_level = "ORTAOGRETIM"
        elif score_type == "P93":
            education_level = "ONLISANS"
        elif score_type.startswith("P"):
            education_level = "LISANS"
        confidence += 20
        notes.append(f"KPSS {score_type} puan türü metinden doğrulandı.")
    else:
        score_type = DEFAULT_SCORE_TYPE_BY_LEVEL[education_level]
        notes.append(f"Açık puan türü yazmadığı için öğrenim düzeyine göre {score_type} varsayıldı.")

    # 3. Minimum KPSS taban puanı
    min_score: float | None = None
    min_score_match = _MIN_SCORE_RE.search(combined)
    if min_score_match:
        raw_val = min_score_match.group(1).replace(",", ".")
        parsed_val = float(raw_val)
        if 40.0 <= parsed_val <= 100.0:
            min_score = parsed_val
            confidence += 15
            notes.append(f"En az {min_score:.2f} KPSS taban puanı şartı metinden çıkarıldı.")

    # 4. ÖSYM nitelik kodları (bilinen beyaz listeden, kanun/yıl numaralarını dışlar)
    all_codes = sorted(set(_QUAL_CODE_RE.findall(combined)))
    explicit_grad_codes = [c for c in all_codes if c in KNOWN_GRAD_CODES]
    extra_codes = [c for c in all_codes if c in KNOWN_EXTRA_CODES]
    grad_codes = list(explicit_grad_codes)

    required_departments: list[str] = []
    inferred_grad_codes: list[str] = []
    for kw, lvl, canonical, code in _DEPARTMENT_KEYWORDS:
        if kw in folded and lvl == education_level:
            if canonical not in required_departments:
                required_departments.append(canonical)
            if code not in inferred_grad_codes:
                inferred_grad_codes.append(code)

    if explicit_grad_codes or extra_codes:
        confidence += 20
        joined = ", ".join(explicit_grad_codes + extra_codes)
        notes.append(f"ÖSYM nitelik kodları metinden çıkarıldı: {joined}.")

    if not grad_codes:
        if inferred_grad_codes:
            grad_codes = inferred_grad_codes
            notes.append(
                f"Bölüm anahtar kelimelerinden mezuniyet kodu çıkarıldı: {', '.join(grad_codes)}."
            )
        elif education_level == "ORTAOGRETIM":
            grad_codes = ["2001"]
            notes.append("Açık nitelik kodu bulunmadığından genel ortaöğretim kodu (2001) varsayıldı.")
        elif education_level == "ONLISANS":
            grad_codes = ["3001"]
            notes.append("Açık nitelik kodu bulunmadığından genel ön lisans kodu (3001) varsayıldı.")
        else:
            grad_codes = ["4001"]
            notes.append("Açık nitelik kodu bulunmadığından genel lisans kodu (4001) varsayıldı.")

    if required_departments:
        confidence += 15
        notes.append(f"Hedef mezuniyet bölümleri tespit edildi: {', '.join(required_departments)}.")

    # 5. Yaş, ehliyet, sertifika, YDS, kontenjan ve şehir
    age_match = _AGE_RE.search(combined)
    max_age = int(age_match.group(1)) if age_match else None

    licenses = sorted({m.group(1).upper() for m in _LICENSE_RE.finditer(combined)})
    if "B" in licenses and "6551" not in extra_codes:
        extra_codes.append("6551")
    if any(lic in {"C", "D", "E"} for lic in licenses) and "7322" not in extra_codes:
        extra_codes.append("7322")

    certificates: list[str] = []
    if "bilgisayar isletmen" in folded or "6225" in extra_codes:
        certificates.append("MEB Bilgisayar İşletmenliği")
        if "6225" not in extra_codes:
            extra_codes.append("6225")
    if "5188" in combined or "ozel guvenlik kimlik" in folded or "7361" in extra_codes:
        certificates.append("Özel Güvenlik Kimlik Kartı (5188)")
        if "7361" not in extra_codes:
            extra_codes.append("7361")

    yds_match = _YDS_RE.search(combined)
    min_yds = float(yds_match.group(1)) if yds_match else None

    quota_match = _QUOTA_RE.search(combined)
    quota = int(quota_match.group(1)) if quota_match else 1

    city = "Türkiye Geneli"
    explicit_city = False
    padded_folded = f" {folded} "
    for province in _PROVINCES_TR:
        p_fold = fold_ascii_tr(province)
        if f" {p_fold} " in padded_folded:
            city = province
            explicit_city = True
            break

    if quota_match is not None or explicit_city:
        confidence += 10
        loc_part = f"Şehir: {city}" if explicit_city else "Şehir: Türkiye Geneli"
        notes.append(f"Kontenjan ({quota}) ve yerleşim bilgisi ({loc_part}) belirlendi.")

    special_conditions: list[str] = []
    if max_age:
        special_conditions.append(f"En fazla {max_age} yaş şartı bulunmaktadır.")
    if licenses:
        special_conditions.append(f"Sürücü belgesi şartı: {', '.join(licenses)} sınıfı.")
    if min_yds:
        special_conditions.append(f"YDS/YÖKDİL en az {min_yds:.0f} puan şartı.")
    if certificates:
        special_conditions.append(f"Sertifika şartı: {', '.join(certificates)}.")

    position_title = title.strip()[:180] if len(title.strip()) <= 180 else title.strip()[:177] + "..."
    summary = (
        f"{education_level} düzeyi ({score_type}) için "
        f"{'en az ' + str(min_score) + ' puan' if min_score else 'puan sıralaması'} ile "
        f"nitelik kodları {', '.join(grad_codes)} kapsamında alım."
    )

    return ParsedAnnouncementRequirements(
        position_title=position_title or "Kamu Personeli",
        city=city,
        quota=max(1, quota),
        education_level=education_level,
        score_type=score_type,
        min_kpss_score=min_score,
        required_departments=required_departments,
        required_grad_codes=sorted(set(grad_codes)),
        required_extra_codes=sorted(set(extra_codes)),
        max_age=max_age,
        required_licenses=licenses,
        required_certificates=certificates,
        min_yds_score=min_yds,
        special_conditions=special_conditions,
        summary=summary,
        parser_confidence=max(0, min(100, confidence)),
        extraction_notes=notes,
    )


def _derive_segment_title(segment: str, fallback_title: str) -> str:
    cleaned = _LEADING_BULLET_RE.sub("", segment).strip()
    # İlk cümle/etiket başlığını al, çok uzunsa ilk makul ayırıcıdan kes
    for sep in (" — ", ": ", " - ", " KPSS", " nitelik", " puan", " en az"):
        idx = cleaned.find(sep)
        if 4 <= idx <= 90:
            candidate = cleaned[:idx].strip(" -–:,.;")
            if candidate:
                return candidate[:140]
    first_clause = cleaned.split(".")[0].strip(" -–:,;")
    if 4 <= len(first_clause) <= 120:
        return first_clause
    return (cleaned[:117] + "...") if len(cleaned) > 120 else (cleaned or fallback_title)


def extract_positions_from_announcement(
    title: str,
    body_text: str,
    *,
    max_positions: int = 12,
) -> list[ParsedAnnouncementRequirements]:
    """Çoklu kadro içeren ilan/PDF metinlerini ayrıştırır; tekil ilanlarda parse_announcement_rules döner."""
    raw_lines = [line.strip() for line in re.split(r"\r?\n+", body_text or "") if line.strip()]
    candidate_segments: list[str] = []
    for line in raw_lines:
        sub_parts = [p.strip() for p in _INLINE_BULLET_SPLIT_RE.split(line) if p.strip()]
        candidate_segments.extend(sub_parts if len(sub_parts) > 1 else [line])

    role_segments: list[str] = []
    for seg in candidate_segments:
        if len(seg) < 15:
            continue
        seg_fold = fold_ascii_tr(seg)
        has_role = any(role_kw in seg_fold for role_kw in _POSITION_ROLE_KEYWORDS)
        if not has_role:
            continue
        has_signal = bool(
            _SCORE_TYPE_RE.search(seg)
            or _SHORT_SCORE_RE.search(seg)
            or _QUAL_CODE_RE.search(seg)
            or _QUOTA_RE.search(seg)
            or _MIN_SCORE_RE.search(seg)
            or any(lvl in seg_fold for lvl in ("lisans", "onlisans", "on lisans", "ortaogretim", "lise"))
        )
        if has_signal:
            role_segments.append(seg)

    if len(role_segments) < 2:
        return [parse_announcement_rules(title=title, body_text=body_text)]

    global_parsed = parse_announcement_rules(title=title, body_text=body_text)
    extracted: list[ParsedAnnouncementRequirements] = []
    seen_keys: set[tuple[str, str, str, tuple[str, ...]]] = set()

    for seg in role_segments:
        seg_title = _derive_segment_title(seg, title)
        seg_parsed = parse_announcement_rules(title=seg_title, body_text=seg)

        # İlan geneli yaş sınırı / şehir bilgisi segmentte yoksa miras al
        notes = list(seg_parsed.extraction_notes)
        specials = list(seg_parsed.special_conditions)
        max_age = seg_parsed.max_age
        if max_age is None and global_parsed.max_age is not None:
            max_age = global_parsed.max_age
            age_cond = f"En fazla {max_age} yaş şartı bulunmaktadır."
            if age_cond not in specials:
                specials.insert(0, age_cond)
            notes.append(f"Genel ilan yaş sınırı (en fazla {max_age} yaş) miras alındı.")

        city = seg_parsed.city
        if city == "Türkiye Geneli" and global_parsed.city != "Türkiye Geneli":
            city = global_parsed.city

        updated = seg_parsed.model_copy(
            update={
                "city": city,
                "max_age": max_age,
                "special_conditions": specials,
                "extraction_notes": notes,
            }
        )
        dedup_key = (
            fold_ascii_tr(updated.position_title),
            updated.education_level,
            updated.score_type,
            tuple(updated.required_grad_codes),
        )
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)
        extracted.append(updated)
        if len(extracted) >= max_positions:
            break

    if len(extracted) < 2:
        return [global_parsed]
    return extracted
