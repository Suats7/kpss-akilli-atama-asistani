from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.db.models import Announcement, AnnouncementPosition
from app.matching.catalogs import derive_qualification_codes
from app.matching.engine import CandidateSnapshot, PositionMatchResult, _to_tr_dt, evaluate_position
from app.matching.service import evaluate_all_announcements

_INSTITUTION_TYPE_LABELS: dict[str, str] = {
    "BAKANLIK": "Bakanlıklar",
    "UNIVERSITE": "Üniversiteler",
    "BELEDIYE": "Belediyeler",
    "MERKEZI_PORTAL": "Merkezî Portal (SBB / Kariyer Kapısı)",
    "RESMI_GAZETE": "Resmî Gazete",
    "MERKEZI_SINAV": "ÖSYM / Merkezî Yerleştirme",
    "KAMU_KURUMU": "Diğer Kamu Kurumları",
}

_SCORE_CURVE_POINTS: tuple[float, ...] = (
    50.0,
    55.0,
    60.0,
    65.0,
    70.0,
    75.0,
    80.0,
    85.0,
    90.0,
    95.0,
)


def _evaluate_pairs(
    candidate: CandidateSnapshot,
    pairs: list[tuple[Announcement, AnnouncementPosition]],
    now_utc: datetime,
) -> list[PositionMatchResult]:
    return [evaluate_position(candidate, ann, pos, now_utc=now_utc) for ann, pos in pairs]


def compute_career_insights(
    db: Session,
    candidate: CandidateSnapshot,
    *,
    include_demo: bool = True,
    include_expired: bool = False,
    city: str | None = None,
    source_code: str | None = None,
    query_text: str | None = None,
    now_utc: datetime | None = None,
) -> dict[str, object]:
    """Aday profili için KPSS puan hassasiyet eğrisi, tek adımlık fırsat kilidi ve dağılım analizi üretir."""
    now = now_utc or datetime.now(timezone.utc)
    evaluated = evaluate_all_announcements(
        db,
        candidate,
        include_demo=include_demo,
        include_expired=include_expired,
        city=city,
        source_code=source_code,
        query_text=query_text,
        now_utc=now,
    )
    items: list[dict[str, object]] = list(evaluated["items"])  # type: ignore[arg-type]

    pairs: list[tuple[Announcement, AnnouncementPosition]] = []
    baseline_accessible_ids: set[str] = set()
    baseline_eligible = 0
    baseline_conditional = 0
    baseline_ineligible = 0
    score_sum = 0

    inst_buckets: dict[str, dict[str, int]] = {}
    city_buckets: dict[str, dict[str, int]] = {}
    deadline_counts = {
        "0_3_days": 0,
        "4_7_days": 0,
        "8_14_days": 0,
        "15_plus_days": 0,
        "upcoming": 0,
    }
    cutoff_counts = {
        "competitive": 0,
        "borderline": 0,
        "low_chance": 0,
        "no_reference": 0,
    }

    now_tr_date = _to_tr_dt(now).date()

    for entry in items:
        ann: Announcement = entry["announcement"]  # type: ignore[assignment]
        pos: AnnouncementPosition = entry["position"]  # type: ignore[assignment]
        match: PositionMatchResult = entry["match"]  # type: ignore[assignment]

        pairs.append((ann, pos))
        score_sum += match.match_score

        if match.eligibility_status == "ELIGIBLE":
            baseline_eligible += 1
            baseline_accessible_ids.add(pos.id)
        elif match.eligibility_status == "CONDITIONAL_CHECK":
            baseline_conditional += 1
            baseline_accessible_ids.add(pos.id)
        else:
            baseline_ineligible += 1

        inst_key = ann.institution_type or "KAMU_KURUMU"
        ib = inst_buckets.setdefault(
            inst_key,
            {"total": 0, "eligible": 0, "conditional": 0, "ineligible": 0},
        )
        ib["total"] += 1
        if match.eligibility_status == "ELIGIBLE":
            ib["eligible"] += 1
        elif match.eligibility_status == "CONDITIONAL_CHECK":
            ib["conditional"] += 1
        else:
            ib["ineligible"] += 1

        cb = city_buckets.setdefault(
            pos.city,
            {"total": 0, "eligible": 0, "quota_sum": 0},
        )
        cb["total"] += 1
        cb["quota_sum"] += int(pos.quota or 0)
        if match.is_eligible:
            cb["eligible"] += 1

        if match.lifecycle_status == "UPCOMING":
            deadline_counts["upcoming"] += 1
        elif match.lifecycle_status == "ACTIVE":
            days_left = max(0, (_to_tr_dt(ann.application_end).date() - now_tr_date).days)
            if days_left <= 3:
                deadline_counts["0_3_days"] += 1
            elif days_left <= 7:
                deadline_counts["4_7_days"] += 1
            elif days_left <= 14:
                deadline_counts["8_14_days"] += 1
            else:
                deadline_counts["15_plus_days"] += 1

        if match.placement_reference is None:
            cutoff_counts["no_reference"] += 1
        elif match.placement_reference.score_delta >= 2.0:
            cutoff_counts["competitive"] += 1
        elif match.placement_reference.score_delta >= -3.0:
            cutoff_counts["borderline"] += 1
        else:
            cutoff_counts["low_chance"] += 1

    total_positions = len(items)
    baseline_accessible_total = baseline_eligible + baseline_conditional
    avg_match_score = round(score_sum / total_positions, 1) if total_positions else 0.0

    # 1. KPSS Puan Hassasiyet Eğrisi
    current_score_float = round(float(candidate.kpss_score), 2)
    raw_points = sorted({*_SCORE_CURVE_POINTS, current_score_float})
    score_curve: list[dict[str, object]] = []
    for pt in raw_points:
        sim_cand = replace(candidate, kpss_score=Decimal(f"{pt:.2f}"))
        pt_matches = _evaluate_pairs(sim_cand, pairs, now)
        pt_elig = sum(1 for m in pt_matches if m.eligibility_status == "ELIGIBLE")
        pt_cond = sum(1 for m in pt_matches if m.eligibility_status == "CONDITIONAL_CHECK")
        pt_acc = pt_elig + pt_cond
        score_curve.append(
            {
                "score": pt,
                "eligible_count": pt_elig,
                "conditional_count": pt_cond,
                "accessible_count": pt_acc,
                "delta_from_current": pt_acc - baseline_accessible_total,
                "is_current": abs(pt - current_score_float) < 1e-6,
            }
        )

    # 2. Tek Adımla Açılacak Fırsatlar (What-If)
    effective_codes = set(
        derive_qualification_codes(
            education_level=candidate.education_level,
            department_name=candidate.department_name,
            driver_licenses=candidate.driver_licenses,
            certificates=candidate.certificates,
            manual_codes=candidate.qualification_codes,
        )
    )
    cand_licenses = {lic.strip().upper() for lic in candidate.driver_licenses}
    scenarios: list[tuple[str, str, str, str | None, CandidateSnapshot]] = []

    if Decimal(str(candidate.kpss_score)) < Decimal("100.00"):
        for bump in (2, 5, 10):
            target = min(Decimal("100.00"), Decimal(str(candidate.kpss_score)) + Decimal(str(bump)))
            scenarios.append(
                (
                    f"score_plus_{bump}",
                    f"+{bump} KPSS Puanı ({target:.2f})",
                    f"Puanınız {target:.2f} seviyesine çıkarsa ek kadrolara başvuru hakkı kazanırsınız.",
                    "SCORE",
                    replace(candidate, kpss_score=target),
                )
            )

    if "6225" not in effective_codes:
        scenarios.append(
            (
                "cert_6225",
                "MEB Bilgisayar İşletmenliği (6225)",
                "6225 nitelik kodu / bilgisayar sertifikası eklenirse açılan kadrolar.",
                "CERTIFICATE",
                replace(
                    candidate,
                    certificates=[*candidate.certificates, "MEB Bilgisayar İşletmenliği"],
                    qualification_codes=[*candidate.qualification_codes, "6225"],
                ),
            )
        )

    if "B" not in cand_licenses and "6551" not in effective_codes:
        scenarios.append(
            (
                "license_b",
                "B Sınıfı Sürücü Belgesi (6551)",
                "B sınıfı ehliyet (6551) şartı arayan kadroların kilidi açılır.",
                "LICENSE",
                replace(
                    candidate,
                    driver_licenses=[*candidate.driver_licenses, "B"],
                    qualification_codes=[*candidate.qualification_codes, "6551"],
                ),
            )
        )

    if candidate.yds_score is None or Decimal(str(candidate.yds_score)) < Decimal("70"):
        scenarios.append(
            (
                "yds_70",
                "YDS / YÖKDİL 70 Puanı",
                "En az 70 yabancı dil puanı isteyen kadrolar başvurulabilir hale gelir.",
                "YDS",
                replace(candidate, yds_score=Decimal("70.00")),
            )
        )

    if "7361" not in effective_codes:
        scenarios.append(
            (
                "cert_7361",
                "Özel Güvenlik Kimlik Kartı (7361)",
                "5188 sayılı kanun kapsamındaki koruma/güvenlik kadrolarını açar.",
                "CERTIFICATE",
                replace(
                    candidate,
                    certificates=[*candidate.certificates, "Özel Güvenlik Kimlik Kartı (5188)"],
                    qualification_codes=[*candidate.qualification_codes, "7361"],
                ),
            )
        )

    unlock_opportunities: list[dict[str, object]] = []
    for key, label, description, action_type, sim_cand in scenarios:
        sim_results = _evaluate_pairs(sim_cand, pairs, now)
        unlocked_samples: list[str] = []
        unlocked_count = 0
        for (ann, pos), res in zip(pairs, sim_results):
            if res.is_eligible and pos.id not in baseline_accessible_ids:
                unlocked_count += 1
                if len(unlocked_samples) < 3:
                    unlocked_samples.append(f"{ann.institution_name} — {pos.position_title}")
        if unlocked_count > 0:
            unlock_opportunities.append(
                {
                    "key": key,
                    "label": label,
                    "description": description,
                    "action_type": action_type,
                    "unlocked_count": unlocked_count,
                    "sample_positions": unlocked_samples,
                }
            )

    unlock_opportunities.sort(key=lambda x: (-int(x["unlocked_count"]), str(x["label"])))  # type: ignore[arg-type]

    by_institution_type = [
        {
            "key": k,
            "label": _INSTITUTION_TYPE_LABELS.get(k, k),
            "total": v["total"],
            "eligible": v["eligible"],
            "conditional": v["conditional"],
            "ineligible": v["ineligible"],
        }
        for k, v in sorted(inst_buckets.items(), key=lambda item: (-item[1]["total"], item[0]))
    ]

    by_city = [
        {
            "city": k,
            "total": v["total"],
            "eligible": v["eligible"],
            "quota_sum": v["quota_sum"],
        }
        for k, v in sorted(city_buckets.items(), key=lambda item: (-item[1]["total"], -item[1]["eligible"], item[0]))[:10]
    ]

    return {
        "baseline": {
            "eligible_count": baseline_eligible,
            "conditional_count": baseline_conditional,
            "ineligible_count": baseline_ineligible,
            "total_positions": total_positions,
            "avg_match_score": avg_match_score,
        },
        "score_curve": score_curve,
        "unlock_opportunities": unlock_opportunities,
        "by_institution_type": by_institution_type,
        "by_city": by_city,
        "deadline_buckets": deadline_counts,
        "cutoff_comparison": cutoff_counts,
    }
