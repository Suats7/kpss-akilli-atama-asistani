from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import Announcement
from app.matching.engine import (
    CandidateSnapshot,
    PositionMatchResult,
    compute_lifecycle_status,
    evaluate_position,
)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def evaluate_all_announcements(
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
    """Veritabanındaki ilanları aday profiliyle eşleştirir ve özet dashboard metriklerini döner."""
    now = now_utc or datetime.now(timezone.utc)
    stmt = (
        select(Announcement)
        .options(selectinload(Announcement.positions), selectinload(Announcement.source))
        .order_by(Announcement.application_end.asc())
    )
    announcements = list(db.scalars(stmt).all())

    results: list[dict[str, object]] = []
    eligible_count = 0
    conditional_count = 0
    ineligible_count = 0
    new_last_7_days = 0
    closing_soon_count = 0
    active_total = 0
    demo_count = 0
    verified_count = 0

    for ann in announcements:
        if not include_demo and ann.is_demo:
            continue
        if source_code and ann.source.code != source_code:
            continue

        lifecycle = compute_lifecycle_status(ann.application_start, ann.application_end, now)
        if not include_expired and lifecycle == "EXPIRED":
            continue

        if query_text:
            q = query_text.strip().lower()
            haystack = " ".join(
                [
                    ann.title,
                    ann.institution_name,
                    ann.official_conditions_text,
                    *(p.position_title for p in ann.positions),
                    *(p.city for p in ann.positions),
                ]
            ).lower()
            if q not in haystack:
                continue

        if lifecycle in {"ACTIVE", "UPCOMING"}:
            active_total += 1
            if ann.is_demo:
                demo_count += 1
            if ann.verification_status == "VERIFIED_OFFICIAL":
                verified_count += 1
            if _ensure_utc(ann.published_at) >= now - timedelta(days=7):
                new_last_7_days += 1
            if lifecycle == "ACTIVE" and _ensure_utc(ann.application_end) <= now + timedelta(days=7):
                closing_soon_count += 1

        for pos in ann.positions:
            if city and pos.city.lower() != city.strip().lower():
                continue

            match: PositionMatchResult = evaluate_position(candidate, ann, pos, now_utc=now)
            if lifecycle != "EXPIRED":
                if match.eligibility_status == "ELIGIBLE":
                    eligible_count += 1
                elif match.eligibility_status == "CONDITIONAL_CHECK":
                    conditional_count += 1
                else:
                    ineligible_count += 1

            results.append(
                {
                    "announcement": ann,
                    "position": pos,
                    "match": match,
                }
            )

    # Sıralama: Aktif & Uygun > Teyit Gerekli > Uygun Değil, ardından match_score desc
    priority = {"ELIGIBLE": 0, "CONDITIONAL_CHECK": 1, "INELIGIBLE": 2}
    lifecycle_priority = {"ACTIVE": 0, "UPCOMING": 1, "EXPIRED": 2}
    results.sort(
        key=lambda item: (
            lifecycle_priority.get(item["match"].lifecycle_status, 9),  # type: ignore[union-attr]
            priority.get(item["match"].eligibility_status, 9),  # type: ignore[union-attr]
            -item["match"].match_score,  # type: ignore[union-attr]
        )
    )

    return {
        "items": results,
        "summary": {
            "eligible_count": eligible_count,
            "conditional_count": conditional_count,
            "ineligible_count": ineligible_count,
            "new_last_7_days": new_last_7_days,
            "closing_soon_count": closing_soon_count,
            "active_total": active_total,
            "demo_count": demo_count,
            "verified_count": verified_count,
        },
    }
