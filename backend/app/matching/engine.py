from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.db.models import Announcement, AnnouncementPosition, CandidateProfile
from app.matching.catalogs import (
    ALLOWED_SCORE_TYPES_BY_LEVEL,
    GENERAL_GRADUATION_CODES,
    SPECIAL_ATTESTATION_CODES,
    derive_qualification_codes,
    fold_ascii_tr,
)

TR_TZ = ZoneInfo("Europe/Istanbul")

EDUCATION_LEVEL_LABELS: dict[str, str] = {
    "ORTAOGRETIM": "Ortaöğretim (Lise)",
    "ONLISANS": "Ön Lisans",
    "LISANS": "Lisans",
}


@dataclass(frozen=True)
class CandidateSnapshot:
    kpss_score: Decimal
    kpss_year: int
    education_level: str
    diploma_type: str
    department_name: str
    score_type: str
    birth_year: int | None = None
    driver_licenses: list[str] = field(default_factory=list)
    certificates: list[str] = field(default_factory=list)
    yds_score: Decimal | None = None
    qualification_codes: list[str] = field(default_factory=list)
    preferred_cities: list[str] = field(default_factory=list)

    @classmethod
    def from_orm_profile(cls, profile: CandidateProfile) -> "CandidateSnapshot":
        derived = derive_qualification_codes(
            education_level=profile.education_level,
            department_name=profile.department_name,
            driver_licenses=list(profile.driver_licenses or []),
            certificates=list(profile.certificates or []),
            manual_codes=list(profile.qualification_codes or []),
        )
        return cls(
            kpss_score=Decimal(str(profile.kpss_score)),
            kpss_year=profile.kpss_year,
            education_level=profile.education_level,
            diploma_type=profile.diploma_type,
            department_name=profile.department_name,
            score_type=profile.score_type,
            birth_year=profile.birth_year,
            driver_licenses=list(profile.driver_licenses or []),
            certificates=list(profile.certificates or []),
            yds_score=Decimal(str(profile.yds_score)) if profile.yds_score is not None else None,
            qualification_codes=derived,
            preferred_cities=list(profile.preferred_cities or []),
        )


@dataclass(frozen=True)
class CriterionCheck:
    key: str
    label: str
    status: str  # PASS | FAIL | WARNING | INFO
    candidate_value: str
    required_value: str
    explanation: str


@dataclass(frozen=True)
class PlacementReference:
    cutoff_score: float
    cutoff_period: str
    score_delta: float
    outlook: str
    disclaimer: str


@dataclass(frozen=True)
class PositionMatchResult:
    announcement_id: str
    position_id: str
    lifecycle_status: str  # ACTIVE | UPCOMING | EXPIRED
    eligibility_status: str  # ELIGIBLE | CONDITIONAL_CHECK | INELIGIBLE
    is_eligible: bool
    match_score: int
    criteria: list[CriterionCheck]
    ineligibility_reasons: list[str]
    warnings: list[str]
    placement_reference: PlacementReference | None


def _to_tr_dt(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc).astimezone(TR_TZ)
    return dt.astimezone(TR_TZ)


def compute_lifecycle_status(
    application_start: datetime,
    application_end: datetime,
    now_utc: datetime | None = None,
) -> str:
    now_tr = _to_tr_dt(now_utc or datetime.now(timezone.utc))
    start_tr = _to_tr_dt(application_start)
    end_tr = _to_tr_dt(application_end)
    if now_tr > end_tr:
        return "EXPIRED"
    if now_tr < start_tr:
        return "UPCOMING"
    return "ACTIVE"


def evaluate_position(
    candidate: CandidateSnapshot,
    announcement: Announcement,
    position: AnnouncementPosition,
    *,
    now_utc: datetime | None = None,
) -> PositionMatchResult:
    """Aday profili ile bir kadroyu 8 bağımsız kriterde deterministik olarak karşılaştırır."""
    effective_codes = set(
        derive_qualification_codes(
            education_level=candidate.education_level,
            department_name=candidate.department_name,
            driver_licenses=candidate.driver_licenses,
            certificates=candidate.certificates,
            manual_codes=candidate.qualification_codes,
        )
    )
    now_tr = _to_tr_dt(now_utc or datetime.now(timezone.utc))
    start_tr = _to_tr_dt(announcement.application_start)
    end_tr = _to_tr_dt(announcement.application_end)
    lifecycle = compute_lifecycle_status(announcement.application_start, announcement.application_end, now_utc)

    criteria: list[CriterionCheck] = []
    reasons: list[str] = []
    warnings: list[str] = []

    # 1. KPSS Puanı
    candidate_score = Decimal(str(candidate.kpss_score))
    if position.min_kpss_score is None:
        criteria.append(
            CriterionCheck(
                key="kpss_score",
                label="KPSS Puanı",
                status="PASS",
                candidate_value=f"{candidate_score:.2f}",
                required_value="Taban puan sınırı yok",
                explanation="Bu kadro için minimum başvuru taban puanı belirtilmemiş; puan sıralaması uygulanır.",
            )
        )
    else:
        min_score = Decimal(str(position.min_kpss_score))
        if candidate_score >= min_score:
            criteria.append(
                CriterionCheck(
                    key="kpss_score",
                    label="KPSS Puanı",
                    status="PASS",
                    candidate_value=f"{candidate_score:.2f}",
                    required_value=f"En az {min_score:.2f}",
                    explanation=f"KPSS puanınız ({candidate_score:.2f}) asgari başvuru puanını ({min_score:.2f}) karşılıyor.",
                )
            )
        else:
            msg = f"KPSS puanınız ({candidate_score:.2f}) aranan taban puanın ({min_score:.2f}) altında."
            reasons.append(msg)
            criteria.append(
                CriterionCheck(
                    key="kpss_score",
                    label="KPSS Puanı",
                    status="FAIL",
                    candidate_value=f"{candidate_score:.2f}",
                    required_value=f"En az {min_score:.2f}",
                    explanation=msg,
                )
            )

    # 2. Öğrenim Düzeyi
    cand_lvl_label = EDUCATION_LEVEL_LABELS.get(candidate.education_level, candidate.education_level)
    pos_lvl_label = EDUCATION_LEVEL_LABELS.get(position.education_level, position.education_level)
    if candidate.education_level == position.education_level:
        criteria.append(
            CriterionCheck(
                key="education_level",
                label="KPSS Sınav Seviyesi",
                status="PASS",
                candidate_value=cand_lvl_label,
                required_value=pos_lvl_label,
                explanation="Öğrenim düzeyiniz ilan kadrosuyla birebir uyumlu.",
            )
        )
    else:
        msg = f"İlan {pos_lvl_label} düzeyindedir; profiliniz {cand_lvl_label} olarak kayıtlı."
        reasons.append(msg)
        criteria.append(
            CriterionCheck(
                key="education_level",
                label="KPSS Sınav Seviyesi",
                status="FAIL",
                candidate_value=cand_lvl_label,
                required_value=pos_lvl_label,
                explanation=msg,
            )
        )

    # 3. KPSS Puan Türü
    cand_score_type = candidate.score_type.strip().upper()
    pos_score_type = position.score_type.strip().upper()
    allowed_for_cand = ALLOWED_SCORE_TYPES_BY_LEVEL.get(candidate.education_level, set())
    if cand_score_type == pos_score_type and cand_score_type in allowed_for_cand:
        criteria.append(
            CriterionCheck(
                key="score_type",
                label="KPSS Puan Türü",
                status="PASS",
                candidate_value=cand_score_type,
                required_value=pos_score_type,
                explanation=f"Aranan {pos_score_type} puan türü sağlanıyor.",
            )
        )
    else:
        msg = f"İlan {pos_score_type} puan türü arıyor; seçili puan türünüz {cand_score_type}."
        reasons.append(msg)
        criteria.append(
            CriterionCheck(
                key="score_type",
                label="KPSS Puan Türü",
                status="FAIL",
                candidate_value=cand_score_type,
                required_value=pos_score_type,
                explanation=msg,
            )
        )

    # 4. Mezuniyet Bölümü
    req_depts = list(position.required_departments or [])
    req_grad_codes = [str(c).strip() for c in (position.required_grad_codes or [])]
    general_code = GENERAL_GRADUATION_CODES.get(position.education_level, "")
    accepts_any_in_level = general_code in req_grad_codes
    cand_dept_fold = fold_ascii_tr(candidate.department_name)
    dept_matches = any(
        cand_dept_fold
        and (
            fold_ascii_tr(d) == cand_dept_fold
            or fold_ascii_tr(d) in cand_dept_fold
            or cand_dept_fold in fold_ascii_tr(d)
        )
        for d in req_depts
    )
    grad_code_matches = bool(set(req_grad_codes) & effective_codes)

    if accepts_any_in_level or dept_matches or grad_code_matches:
        criteria.append(
            CriterionCheck(
                key="department",
                label="Mezuniyet Bölümü",
                status="PASS",
                candidate_value=candidate.department_name,
                required_value=", ".join(req_depts) if req_depts else pos_lvl_label,
                explanation=(
                    "Genel mezuniyet kodu veya bölüm eşleşmesi üzerinden mezuniyet şartı sağlanıyor."
                ),
            )
        )
    else:
        req_text = ", ".join(req_depts) if req_depts else ", ".join(req_grad_codes)
        msg = f"Mezun olduğunuz '{candidate.department_name}' bölümü istenen bölümler ({req_text}) ile eşleşmiyor."
        reasons.append(msg)
        criteria.append(
            CriterionCheck(
                key="department",
                label="Mezuniyet Bölümü",
                status="FAIL",
                candidate_value=candidate.department_name,
                required_value=req_text,
                explanation=msg,
            )
        )

    # 5. ÖSYM Nitelik Kodları (Mezuniyet: VEYA, Ek Kodlar: VE)
    req_extra_codes = [str(c).strip() for c in (position.required_extra_codes or [])]
    blocking_extra = [
        c for c in req_extra_codes if c not in SPECIAL_ATTESTATION_CODES and c not in effective_codes
    ]
    attestation_extra = [c for c in req_extra_codes if c in SPECIAL_ATTESTATION_CODES]
    grad_ok = (not req_grad_codes) or bool(set(req_grad_codes) & effective_codes)

    if grad_ok and not blocking_extra:
        extra_note = (
            f" (Ek kurum teyidi: {', '.join(attestation_extra)})" if attestation_extra else ""
        )
        criteria.append(
            CriterionCheck(
                key="qualification_codes",
                label="ÖSYM Nitelik Kodları",
                status="PASS",
                candidate_value=", ".join(sorted(effective_codes)) or "Yok",
                required_value=f"Mezuniyet ({' veya '.join(req_grad_codes)})"
                + (f" + Ek ({', '.join(req_extra_codes)})" if req_extra_codes else ""),
                explanation=f"Gerekli ÖSYM mezuniyet ve nitelik kodları sağlanıyor.{extra_note}",
            )
        )
    else:
        missing_parts: list[str] = []
        if not grad_ok:
            missing_parts.append(f"Mezuniyet kodlarından ({' / '.join(req_grad_codes)}) en az biri")
        if blocking_extra:
            missing_parts.append(f"Ek zorunlu kod(lar): {', '.join(blocking_extra)}")
        msg = "Eksik ÖSYM nitelik kodu: " + "; ".join(missing_parts) + "."
        reasons.append(msg)
        criteria.append(
            CriterionCheck(
                key="qualification_codes",
                label="ÖSYM Nitelik Kodları",
                status="FAIL",
                candidate_value=", ".join(sorted(effective_codes)) or "Yok",
                required_value=", ".join(req_grad_codes + req_extra_codes),
                explanation=msg,
            )
        )

    # 6. Özel Başvuru Şartları (YDS + İlan Özel Şartları)
    special_conds = list(position.special_conditions or [])
    if position.min_yds_score is not None:
        min_yds = Decimal(str(position.min_yds_score))
        if candidate.yds_score is None:
            msg = f"Bu kadro için en az {min_yds:.0f} YDS/YÖKDİL puanı gerekiyor; profilinizde yabancı dil puanı kayıtlı değil."
            reasons.append(msg)
            criteria.append(
                CriterionCheck(
                    key="special_conditions",
                    label="Özel Şartlar & YDS",
                    status="FAIL",
                    candidate_value="Girilmedi",
                    required_value=f"YDS >= {min_yds:.0f}",
                    explanation=msg,
                )
            )
        elif Decimal(str(candidate.yds_score)) < min_yds:
            msg = f"YDS puanınız ({candidate.yds_score}) aranan {min_yds:.0f} tabanının altında."
            reasons.append(msg)
            criteria.append(
                CriterionCheck(
                    key="special_conditions",
                    label="Özel Şartlar & YDS",
                    status="FAIL",
                    candidate_value=str(candidate.yds_score),
                    required_value=f"YDS >= {min_yds:.0f}",
                    explanation=msg,
                )
            )
        else:
            criteria.append(
                CriterionCheck(
                    key="special_conditions",
                    label="Özel Şartlar & YDS",
                    status="PASS",
                    candidate_value=f"YDS {candidate.yds_score}",
                    required_value=f"YDS >= {min_yds:.0f}",
                    explanation="YDS puan şartı sağlanıyor; varsa diğer özel şartları orijinal ilandan teyit edin.",
                )
            )
    elif special_conds or attestation_extra:
        criteria.append(
            CriterionCheck(
                key="special_conditions",
                label="Özel Şartlar",
                status="INFO",
                candidate_value="Aday beyanı / kontrol",
                required_value="; ".join(special_conds[:2]) if special_conds else ", ".join(attestation_extra),
                explanation="Özel başvuru şartlarını başvuru öncesi resmî ilan metninden teyit etmeniz önerilir.",
            )
        )
    else:
        criteria.append(
            CriterionCheck(
                key="special_conditions",
                label="Özel Şartlar",
                status="PASS",
                candidate_value="Uygun",
                required_value="Ek özel engel yok",
                explanation="Kadro için ek yabancı dil veya özel kısıtlayıcı şart belirtilmemiş.",
            )
        )

    # 7. Yaş, Ehliyet ve Sertifikalar
    req_licenses = [lic.strip().upper() for lic in (position.required_licenses or []) if lic.strip()]
    cand_licenses = {lic.strip().upper() for lic in candidate.driver_licenses}
    missing_licenses = [lic for lic in req_licenses if lic not in cand_licenses]

    req_certs = list(position.required_certificates or [])
    cand_certs_fold = [fold_ascii_tr(c) for c in candidate.certificates]
    missing_certs: list[str] = []
    for cert in req_certs:
        c_fold = fold_ascii_tr(cert)
        if not any(c_fold in cc or cc in c_fold for cc in cand_certs_fold):
            # 6225 sertifika kodu profilde varsa kabul et
            if "bilgisayar" in c_fold and "6225" in effective_codes:
                continue
            missing_certs.append(cert)

    age_fail = False
    age_warning = False
    age_note = "Yaş sınırı yok"
    cand_age_display = f"{now_tr.year - candidate.birth_year} yaş" if candidate.birth_year else "Doğum yılı girilmedi"

    if position.max_age is not None:
        age_note = f"Azami {position.max_age} yaş"
        if candidate.birth_year is None:
            age_warning = True
            warn_msg = f"İlanda {position.max_age} yaş sınırı var; doğum yılınız girilmediği için otomatik yaş kontrolü yapılamadı."
            warnings.append(warn_msg)
        else:
            calc_age = now_tr.year - candidate.birth_year
            if calc_age > position.max_age:
                age_fail = True
                msg = f"İlan en fazla {position.max_age} yaş şartı arıyor (hesaplanan yaş: {calc_age})."
                reasons.append(msg)

    if missing_licenses:
        msg = f"Gerekli sürücü belgesi eksik: {', '.join(missing_licenses)} sınıfı ehliyet."
        reasons.append(msg)
    if missing_certs:
        msg = f"Gerekli sertifika eksik: {', '.join(missing_certs)}."
        reasons.append(msg)

    if age_fail or missing_licenses or missing_certs:
        failed_parts = []
        if age_fail:
            failed_parts.append(age_note)
        if missing_licenses:
            failed_parts.append("Ehliyet: " + ", ".join(missing_licenses))
        if missing_certs:
            failed_parts.append("Sertifika: " + ", ".join(missing_certs))
        criteria.append(
            CriterionCheck(
                key="age_license_certificates",
                label="Yaş, Ehliyet ve Sertifikalar",
                status="FAIL",
                candidate_value=cand_age_display,
                required_value=" | ".join(failed_parts),
                explanation="; ".join(r for r in reasons if any(k in r for k in ("yaş", "sürücü", "sertifika"))) or "Şart karşılanmadı.",
            )
        )
    elif age_warning:
        criteria.append(
            CriterionCheck(
                key="age_license_certificates",
                label="Yaş, Ehliyet ve Sertifikalar",
                status="WARNING",
                candidate_value=cand_age_display,
                required_value=age_note,
                explanation=warnings[-1],
            )
        )
    else:
        criteria.append(
            CriterionCheck(
                key="age_license_certificates",
                label="Yaş, Ehliyet ve Sertifikalar",
                status="PASS",
                candidate_value=cand_age_display,
                required_value=age_note if position.max_age else "Ek yaş/ehliyet/sertifika engeli yok",
                explanation="Yaş, sürücü belgesi ve sertifika koşulları karşılanıyor.",
            )
        )

    # 8. Başvuru Başlangıç ve Bitiş Tarihleri
    date_window = f"{start_tr.strftime('%d.%m.%Y')} – {end_tr.strftime('%d.%m.%Y')}"
    if lifecycle == "EXPIRED":
        msg = f"Başvuru süresi {end_tr.strftime('%d.%m.%Y %H:%M')} tarihinde dolmuştur."
        reasons.append(msg)
        criteria.append(
            CriterionCheck(
                key="application_dates",
                label="Başvuru Tarihleri",
                status="FAIL",
                candidate_value=now_tr.strftime("%d.%m.%Y"),
                required_value=date_window,
                explanation=msg,
            )
        )
    elif lifecycle == "UPCOMING":
        warn = f"Başvuru takvimi henüz başlamadı ({start_tr.strftime('%d.%m.%Y')} tarihinde açılacak)."
        warnings.append(warn)
        criteria.append(
            CriterionCheck(
                key="application_dates",
                label="Başvuru Tarihleri",
                status="WARNING",
                candidate_value=now_tr.strftime("%d.%m.%Y"),
                required_value=date_window,
                explanation=warn,
            )
        )
    else:
        days_left = max(0, (end_tr.date() - now_tr.date()).days)
        criteria.append(
            CriterionCheck(
                key="application_dates",
                label="Başvuru Tarihleri",
                status="PASS",
                candidate_value=now_tr.strftime("%d.%m.%Y"),
                required_value=date_window,
                explanation=f"Başvurular aktif (kapanışa yaklaşık {days_left} gün kaldı).",
            )
        )

    # Genel karar
    if reasons:
        eligibility_status = "INELIGIBLE"
        is_eligible = False
    elif warnings:
        eligibility_status = "CONDITIONAL_CHECK"
        is_eligible = True
    else:
        eligibility_status = "ELIGIBLE"
        is_eligible = True

    # Sıralama skoru (uygunluk önceliği + puan payı + şehir tercihi)
    score = 100
    score -= len(reasons) * 28
    score -= len(warnings) * 8
    if position.min_kpss_score is not None:
        diff = float(candidate_score - Decimal(str(position.min_kpss_score)))
        score += max(-15, min(15, int(diff)))
    if candidate.preferred_cities and any(
        fold_ascii_tr(c) == fold_ascii_tr(position.city) for c in candidate.preferred_cities
    ):
        score += 5
    match_score = max(0, min(100, score))

    # Geçmiş taban puanı referansı (Başvuru uygunluğundan KESİN olarak ayrıdır)
    placement_ref: PlacementReference | None = None
    if position.historical_cutoff_score is not None:
        cutoff = float(position.historical_cutoff_score)
        delta = round(float(candidate_score) - cutoff, 2)
        if delta >= 2.0:
            outlook = "Geçmiş referans puanının üzerinde (rekabetçi görünüm)"
        elif delta >= -3.0:
            outlook = "Geçmiş referans puanına yakın (sınırda rekabet)"
        else:
            outlook = "Geçmiş referans puanının altında (başvuru yapılabilir ancak atanma olasılığı düşük olabilir)"
        placement_ref = PlacementReference(
            cutoff_score=cutoff,
            cutoff_period=position.historical_cutoff_period or "Geçmiş Dönem",
            score_delta=delta,
            outlook=outlook,
            disclaimer=(
                "Geçmiş taban puanları yalnızca referanstır. Başvuruya uygun olmak ile "
                "yerleştirilmek birbirinden farklıdır; kesin sıralama başvuran adayların puanlarına göre oluşur."
            ),
        )

    return PositionMatchResult(
        announcement_id=announcement.id,
        position_id=position.id,
        lifecycle_status=lifecycle,
        eligibility_status=eligibility_status,
        is_eligible=is_eligible,
        match_score=match_score,
        criteria=criteria,
        ineligibility_reasons=reasons,
        warnings=warnings,
        placement_reference=placement_ref,
    )
