from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.schemas import CandidateProfileInput, CandidateProfileOut
from app.db.models import Announcement, CandidateProfile, QualificationCode, User
from app.db.seed import ensure_reference_data
from app.db.session import get_db
from app.matching.catalogs import (
    derive_qualification_codes,
    fold_ascii_tr,
    list_departments_for_level,
    normalize_tr,
)
from app.matching.engine import compute_lifecycle_status
from app.notifications.service import sync_initial_notifications_for_profile
from app.security.csrf import verify_csrf_protection
from app.security.deps import get_current_user

router = APIRouter(tags=["Aday Profili & Kataloglar"])


def _profile_to_out(profile: CandidateProfile) -> CandidateProfileOut:
    return CandidateProfileOut(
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
        qualification_codes=list(profile.qualification_codes or []),
        preferred_cities=list(profile.preferred_cities or []),
        notifications_enabled=profile.notifications_enabled,
        updated_at=profile.updated_at,
    )


@router.get("/profile", response_model=CandidateProfileOut)
def get_my_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CandidateProfileOut:
    profile = db.scalar(
        select(CandidateProfile).where(CandidateProfile.user_id == current_user.id)
    )
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Henüz kayıtlı aday profiliniz bulunmuyor.",
        )
    return _profile_to_out(profile)


@router.put(
    "/profile",
    response_model=CandidateProfileOut,
    dependencies=[Depends(verify_csrf_protection)],
)
def upsert_my_profile(
    payload: CandidateProfileInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CandidateProfileOut:
    derived_codes = derive_qualification_codes(
        education_level=payload.education_level,
        department_name=payload.department_name,
        driver_licenses=payload.driver_licenses,
        certificates=payload.certificates,
        manual_codes=payload.qualification_codes,
    )
    profile = db.scalar(
        select(CandidateProfile).where(CandidateProfile.user_id == current_user.id)
    )
    if profile is None:
        profile = CandidateProfile(
            user_id=current_user.id,
            kpss_score=Decimal(f"{payload.kpss_score:.2f}"),
            kpss_year=payload.kpss_year,
            education_level=payload.education_level,
            diploma_type=payload.diploma_type,
            department_name=payload.department_name,
            department_normalized=normalize_tr(payload.department_name),
            score_type=payload.score_type.upper(),
            birth_year=payload.birth_year,
            driver_licenses=payload.driver_licenses,
            certificates=payload.certificates,
            yds_score=Decimal(f"{payload.yds_score:.2f}") if payload.yds_score is not None else None,
            qualification_codes=derived_codes,
            preferred_cities=payload.preferred_cities,
            notifications_enabled=payload.notifications_enabled,
        )
        db.add(profile)
        db.flush()
    else:
        profile.kpss_score = Decimal(f"{payload.kpss_score:.2f}")
        profile.kpss_year = payload.kpss_year
        profile.education_level = payload.education_level
        profile.diploma_type = payload.diploma_type
        profile.department_name = payload.department_name
        profile.department_normalized = normalize_tr(payload.department_name)
        profile.score_type = payload.score_type.upper()
        profile.birth_year = payload.birth_year
        profile.driver_licenses = payload.driver_licenses
        profile.certificates = payload.certificates
        profile.yds_score = (
            Decimal(f"{payload.yds_score:.2f}") if payload.yds_score is not None else None
        )
        profile.qualification_codes = derived_codes
        profile.preferred_cities = payload.preferred_cities
        profile.notifications_enabled = payload.notifications_enabled
        db.flush()

    sync_initial_notifications_for_profile(db, profile, max_items=3)
    db.commit()
    db.refresh(profile)
    return _profile_to_out(profile)


@router.get("/catalogs/departments")
def get_department_catalog(
    education_level: str | None = Query(default=None),
) -> dict[str, object]:
    return {"items": list_departments_for_level(education_level)}


@router.get("/catalogs/qualification-codes")
def get_qualification_codes(
    education_level: str | None = Query(default=None),
    category: str | None = Query(default=None, max_length=32),
    q: str | None = Query(default=None, max_length=80),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    ensure_reference_data(db)

    # Aktif / başlayacak kadrolardaki kod kullanım sıklığını hesapla
    code_usage: dict[str, int] = {}
    anns = list(
        db.scalars(select(Announcement).options(selectinload(Announcement.positions))).all()
    )
    for ann in anns:
        if compute_lifecycle_status(ann.application_start, ann.application_end) == "EXPIRED":
            continue
        for pos in ann.positions:
            used_codes = set(pos.required_grad_codes or []) | set(pos.required_extra_codes or [])
            for used in used_codes:
                code_usage[used] = code_usage.get(used, 0) + 1

    stmt = select(QualificationCode).order_by(QualificationCode.code.asc())
    if education_level:
        stmt = stmt.where(QualificationCode.education_level.in_([education_level, "TUMU"]))
    if category:
        stmt = stmt.where(QualificationCode.category == category.strip().upper())

    codes = list(db.scalars(stmt).all())
    q_fold = fold_ascii_tr(q) if q else ""

    items: list[dict[str, object]] = []
    for c in codes:
        if q_fold:
            haystack = fold_ascii_tr(
                f"{c.code} {c.title} {c.description} {' '.join(c.matched_departments or [])}"
            )
            if q_fold not in haystack:
                continue
        items.append(
            {
                "code": c.code,
                "education_level": c.education_level,
                "category": c.category,
                "title": c.title,
                "description": c.description,
                "matched_departments": c.matched_departments,
                "active_position_count": code_usage.get(c.code, 0),
            }
        )

    return {"items": items}
