from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.analyzer.schemas import AnnouncementExplanationResponse
from app.analyzer.service import explain_match_for_candidate
from app.api.schemas import (
    AnnouncementOut,
    CandidateProfileInput,
    CandidateProfileOut,
    CareerInsightsOut,
    CriterionCheckOut,
    DashboardSummaryOut,
    ExplainRequest,
    MatchedPositionCardOut,
    MatchingFeedOut,
    PlacementReferenceOut,
    PositionOut,
    SimulateMatchRequest,
)
from app.db.models import Announcement, AnnouncementPosition, CandidateProfile, User
from app.db.session import get_db
from app.matching.analytics import compute_career_insights
from app.matching.catalogs import derive_qualification_codes
from app.matching.engine import (
    CandidateSnapshot,
    PositionMatchResult,
    compute_lifecycle_status,
    evaluate_position,
)
from app.matching.service import evaluate_all_announcements
from app.security.deps import get_current_user, get_optional_user
from app.security.rate_limit import make_rate_limit_dependency
from app.security.sanitizer import validate_safe_external_link

router = APIRouter(tags=["İlanlar & Akıllı Eşleştirme"])
explain_rate_limit = make_rate_limit_dependency("ai_explain", limit=15, window_seconds=60)
insights_rate_limit = make_rate_limit_dependency("matching_insights", limit=30, window_seconds=60)


def _position_to_out(pos: AnnouncementPosition) -> PositionOut:
    return PositionOut(
        id=pos.id,
        position_title=pos.position_title,
        city=pos.city,
        quota=pos.quota,
        education_level=pos.education_level,
        score_type=pos.score_type,
        min_kpss_score=float(pos.min_kpss_score) if pos.min_kpss_score is not None else None,
        required_departments=list(pos.required_departments or []),
        required_grad_codes=list(pos.required_grad_codes or []),
        required_extra_codes=list(pos.required_extra_codes or []),
        max_age=pos.max_age,
        required_licenses=list(pos.required_licenses or []),
        required_certificates=list(pos.required_certificates or []),
        min_yds_score=float(pos.min_yds_score) if pos.min_yds_score is not None else None,
        special_conditions=list(pos.special_conditions or []),
        historical_cutoff_score=(
            float(pos.historical_cutoff_score) if pos.historical_cutoff_score is not None else None
        ),
        historical_cutoff_period=pos.historical_cutoff_period,
    )


def _announcement_to_out(ann: Announcement) -> AnnouncementOut:
    return AnnouncementOut(
        id=ann.id,
        external_id=ann.external_id,
        title=ann.title,
        institution_name=ann.institution_name,
        institution_type=ann.institution_type,
        recruitment_type=ann.recruitment_type,
        source_code=ann.source.code,
        source_name=ann.source.name,
        source_url=validate_safe_external_link(ann.source_url),
        verification_status=ann.verification_status,
        is_demo=ann.is_demo,
        lifecycle_status=compute_lifecycle_status(ann.application_start, ann.application_end),
        published_at=ann.published_at,
        application_start=ann.application_start,
        application_end=ann.application_end,
        last_checked_at=ann.last_checked_at,
        official_conditions_text=ann.official_conditions_text,
        positions=[_position_to_out(p) for p in ann.positions],
    )


def _snapshot_from_input(inp: CandidateProfileInput) -> tuple[CandidateSnapshot, CandidateProfileOut]:
    derived = derive_qualification_codes(
        education_level=inp.education_level,
        department_name=inp.department_name,
        driver_licenses=inp.driver_licenses,
        certificates=inp.certificates,
        manual_codes=inp.qualification_codes,
    )
    snap = CandidateSnapshot(
        kpss_score=Decimal(f"{inp.kpss_score:.2f}"),
        kpss_year=inp.kpss_year,
        education_level=inp.education_level,
        diploma_type=inp.diploma_type,
        department_name=inp.department_name,
        score_type=inp.score_type.upper(),
        birth_year=inp.birth_year,
        driver_licenses=inp.driver_licenses,
        certificates=inp.certificates,
        yds_score=Decimal(f"{inp.yds_score:.2f}") if inp.yds_score is not None else None,
        qualification_codes=derived,
        preferred_cities=inp.preferred_cities,
    )
    out = CandidateProfileOut(
        kpss_score=inp.kpss_score,
        kpss_year=inp.kpss_year,
        education_level=inp.education_level,
        diploma_type=inp.diploma_type,
        department_name=inp.department_name,
        score_type=inp.score_type.upper(),
        birth_year=inp.birth_year,
        driver_licenses=inp.driver_licenses,
        certificates=inp.certificates,
        yds_score=inp.yds_score,
        qualification_codes=derived,
        preferred_cities=inp.preferred_cities,
        notifications_enabled=inp.notifications_enabled,
        updated_at=None,
    )
    return snap, out


def _build_matching_feed(
    db: Session,
    candidate: CandidateSnapshot,
    candidate_out: CandidateProfileOut,
    *,
    include_demo: bool,
    include_expired: bool,
    city: str | None,
    source_code: str | None,
    q: str | None,
) -> MatchingFeedOut:
    evaluated = evaluate_all_announcements(
        db,
        candidate,
        include_demo=include_demo,
        include_expired=include_expired,
        city=city,
        source_code=source_code,
        query_text=q,
    )
    cards: list[MatchedPositionCardOut] = []
    for entry in evaluated["items"]:  # type: ignore[attr-defined]
        ann: Announcement = entry["announcement"]
        pos: AnnouncementPosition = entry["position"]
        match: PositionMatchResult = entry["match"]
        cards.append(
            MatchedPositionCardOut(
                announcement=_announcement_to_out(ann),
                position=_position_to_out(pos),
                lifecycle_status=match.lifecycle_status,
                eligibility_status=match.eligibility_status,
                is_eligible=match.is_eligible,
                match_score=match.match_score,
                criteria=[
                    CriterionCheckOut(
                        key=c.key,
                        label=c.label,
                        status=c.status,
                        candidate_value=c.candidate_value,
                        required_value=c.required_value,
                        explanation=c.explanation,
                    )
                    for c in match.criteria
                ],
                ineligibility_reasons=match.ineligibility_reasons,
                warnings=match.warnings,
                placement_reference=(
                    PlacementReferenceOut(
                        cutoff_score=match.placement_reference.cutoff_score,
                        cutoff_period=match.placement_reference.cutoff_period,
                        score_delta=match.placement_reference.score_delta,
                        outlook=match.placement_reference.outlook,
                        disclaimer=match.placement_reference.disclaimer,
                    )
                    if match.placement_reference is not None
                    else None
                ),
            )
        )

    summary = DashboardSummaryOut(**evaluated["summary"])  # type: ignore[arg-type]
    return MatchingFeedOut(candidate=candidate_out, summary=summary, items=cards)


@router.get("/announcements", response_model=list[AnnouncementOut])
def list_announcements(
    q: str | None = Query(default=None, max_length=120),
    education_level: str | None = Query(default=None),
    city: str | None = Query(default=None, max_length=80),
    source_code: str | None = Query(default=None, max_length=64),
    include_demo: bool = Query(default=True),
    include_expired: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[AnnouncementOut]:
    anns = list(
        db.scalars(
            select(Announcement)
            .options(selectinload(Announcement.positions), selectinload(Announcement.source))
            .order_by(Announcement.application_end.asc())
        ).all()
    )
    out: list[AnnouncementOut] = []
    for ann in anns:
        if not include_demo and ann.is_demo:
            continue
        if source_code and ann.source.code != source_code:
            continue
        lifecycle = compute_lifecycle_status(ann.application_start, ann.application_end)
        if not include_expired and lifecycle == "EXPIRED":
            continue
        if education_level and not any(p.education_level == education_level for p in ann.positions):
            continue
        if city and not any(p.city.lower() == city.strip().lower() for p in ann.positions):
            continue
        if q:
            ql = q.strip().lower()
            text_blob = f"{ann.title} {ann.institution_name} {ann.official_conditions_text}".lower()
            if ql not in text_blob and not any(ql in p.position_title.lower() for p in ann.positions):
                continue
        out.append(_announcement_to_out(ann))
    return out


@router.get("/announcements/{announcement_id}", response_model=AnnouncementOut)
def get_announcement_detail(
    announcement_id: str,
    db: Session = Depends(get_db),
) -> AnnouncementOut:
    ann = db.scalar(
        select(Announcement)
        .options(selectinload(Announcement.positions), selectinload(Announcement.source))
        .where(Announcement.id == announcement_id)
    )
    if ann is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="İlan bulunamadı.")
    return _announcement_to_out(ann)


@router.get("/matching/me", response_model=MatchingFeedOut)
def get_my_matches(
    include_demo: bool = Query(default=True),
    include_expired: bool = Query(default=False),
    city: str | None = Query(default=None, max_length=80),
    source_code: str | None = Query(default=None, max_length=64),
    q: str | None = Query(default=None, max_length=120),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MatchingFeedOut:
    profile = db.scalar(
        select(CandidateProfile).where(CandidateProfile.user_id == current_user.id)
    )
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Eşleştirme yapabilmek için önce aday profilinizi kaydetmelisiniz.",
        )
    snap = CandidateSnapshot.from_orm_profile(profile)
    cand_out = CandidateProfileOut(
        kpss_score=float(profile.kpss_score),
        kpss_year=profile.kpss_year,
        education_level=profile.education_level,
        diploma_type=profile.diploma_type,
        department_name=profile.department_name,
        score_type=profile.score_type,
        birth_year=profile.birth_year,
        driver_licenses=list(profile.driver_licenses or []),
        certificates=list(profile.certificates or []),
        yds_score=float(profile.yds_score) if profile.yds_score is not None else None,
        qualification_codes=snap.qualification_codes,
        preferred_cities=list(profile.preferred_cities or []),
        notifications_enabled=profile.notifications_enabled,
        updated_at=profile.updated_at,
    )
    return _build_matching_feed(
        db,
        snap,
        cand_out,
        include_demo=include_demo,
        include_expired=include_expired,
        city=city,
        source_code=source_code,
        q=q,
    )


@router.post("/matching/simulate", response_model=MatchingFeedOut)
def simulate_matches(
    payload: SimulateMatchRequest,
    db: Session = Depends(get_db),
) -> MatchingFeedOut:
    snap, cand_out = _snapshot_from_input(payload.profile)
    return _build_matching_feed(
        db,
        snap,
        cand_out,
        include_demo=payload.include_demo,
        include_expired=payload.include_expired,
        city=payload.city,
        source_code=payload.source_code,
        q=payload.q,
    )


@router.post(
    "/matching/insights",
    response_model=CareerInsightsOut,
    dependencies=[Depends(insights_rate_limit)],
)
def get_career_insights(
    payload: SimulateMatchRequest,
    db: Session = Depends(get_db),
) -> CareerInsightsOut:
    snap, _ = _snapshot_from_input(payload.profile)
    insights = compute_career_insights(
        db,
        snap,
        include_demo=payload.include_demo,
        include_expired=payload.include_expired,
        city=payload.city,
        source_code=payload.source_code,
        query_text=payload.q,
    )
    return CareerInsightsOut(**insights)  # type: ignore[arg-type]


@router.post(
    "/announcements/{announcement_id}/explain",
    response_model=AnnouncementExplanationResponse,
    dependencies=[Depends(explain_rate_limit)],
)
def explain_announcement_for_candidate(
    announcement_id: str,
    payload: ExplainRequest,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> AnnouncementExplanationResponse:
    ann = db.scalar(
        select(Announcement)
        .options(selectinload(Announcement.positions), selectinload(Announcement.source))
        .where(Announcement.id == announcement_id)
    )
    if ann is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="İlan bulunamadı.")

    position = next((p for p in ann.positions if p.id == payload.position_id), None)
    if position is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kadro bulunamadı.")

    if payload.profile is not None:
        snap, _ = _snapshot_from_input(payload.profile)
    elif current_user is not None:
        profile = db.scalar(
            select(CandidateProfile).where(CandidateProfile.user_id == current_user.id)
        )
        if profile is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Açıklama için profil bilgisi gönderin veya profilinizi kaydedin.",
            )
        snap = CandidateSnapshot.from_orm_profile(profile)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Açıklama için aday profili bilgisi gereklidir.",
        )

    match_result = evaluate_position(snap, ann, position)
    return explain_match_for_candidate(
        announcement=ann,
        position=position,
        match_result=match_result,
        use_ai=payload.use_ai,
    )
