from __future__ import annotations

from datetime import timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.routes_matching import _announcement_to_out, _position_to_out
from app.api.schemas import (
    TrackedApplicationCreateRequest,
    TrackedApplicationOut,
    TrackedApplicationUpdateRequest,
)
from app.db.models import Announcement, AnnouncementPosition, CandidateProfile, TrackedApplication, User
from app.db.session import get_db
from app.matching.engine import CandidateSnapshot, evaluate_position
from app.security.csrf import verify_csrf_protection
from app.security.deps import get_current_user
from app.security.sanitizer import validate_safe_external_link

router = APIRouter(tags=["Tercih & Başvuru Takibi"])

MAX_TRACKED_APPLICATIONS = 30

DEFAULT_CHECKLIST_STATE: dict[str, bool] = {
    "kpss_sonuc": False,
    "diploma_mezuniyet": False,
    "nitelik_sertifika": False,
    "kimlik_beyan": False,
    "resmi_portal_onay": False,
}

_STATUS_LABELS_TR: dict[str, str] = {
    "PLANNED": "Planlandı",
    "PREPARING": "Belge Hazırlanıyor",
    "APPLIED": "Başvuruldu",
    "INTERVIEW": "Mülakat / Değerlendirme",
    "RESULTED": "Sonuçlandı",
}


def _normalize_checklist(incoming: dict[str, bool] | None, existing: dict[str, bool] | None = None) -> dict[str, bool]:
    merged = dict(DEFAULT_CHECKLIST_STATE)
    if existing:
        for key in DEFAULT_CHECKLIST_STATE:
            if key in existing:
                merged[key] = bool(existing[key])
    if incoming:
        for key in DEFAULT_CHECKLIST_STATE:
            if key in incoming:
                merged[key] = bool(incoming[key])
    return merged


def _load_tracked_query(db: Session, user_id: str):
    return (
        select(TrackedApplication)
        .options(
            selectinload(TrackedApplication.announcement).selectinload(Announcement.positions),
            selectinload(TrackedApplication.announcement).selectinload(Announcement.source),
            selectinload(TrackedApplication.position),
        )
        .where(TrackedApplication.user_id == user_id)
    )


def _to_tracked_out(row: TrackedApplication, snap: CandidateSnapshot | None) -> TrackedApplicationOut:
    elig_status: str | None = None
    match_score: int | None = None
    if snap is not None:
        m = evaluate_position(snap, row.announcement, row.position)
        elig_status = m.eligibility_status
        match_score = m.match_score

    return TrackedApplicationOut(
        id=row.id,
        position_id=row.position_id,
        announcement_id=row.announcement_id,
        status=row.status,  # type: ignore[arg-type]
        priority_rank=row.priority_rank,
        notes=row.notes,
        checklist_state=_normalize_checklist(None, row.checklist_state),
        created_at=row.created_at,
        updated_at=row.updated_at,
        announcement=_announcement_to_out(row.announcement),
        position=_position_to_out(row.position),
        eligibility_status=elig_status,
        match_score=match_score,
    )


def _get_candidate_snapshot(db: Session, user_id: str) -> CandidateSnapshot | None:
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user_id))
    return CandidateSnapshot.from_orm_profile(profile) if profile is not None else None


@router.get("/applications", response_model=list[TrackedApplicationOut])
def list_tracked_applications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TrackedApplicationOut]:
    rows = list(
        db.scalars(
            _load_tracked_query(db, current_user.id).order_by(
                TrackedApplication.priority_rank.asc(),
                TrackedApplication.created_at.desc(),
            )
        ).all()
    )
    snap = _get_candidate_snapshot(db, current_user.id)
    return [_to_tracked_out(row, snap) for row in rows]


@router.post(
    "/applications",
    response_model=TrackedApplicationOut,
    dependencies=[Depends(verify_csrf_protection)],
)
def upsert_tracked_application(
    payload: TrackedApplicationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TrackedApplicationOut:
    position = db.scalar(
        select(AnnouncementPosition)
        .options(
            selectinload(AnnouncementPosition.announcement).selectinload(Announcement.positions),
            selectinload(AnnouncementPosition.announcement).selectinload(Announcement.source),
        )
        .where(AnnouncementPosition.id == payload.position_id)
    )
    if position is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kadro bulunamadı.")

    existing = db.scalar(
        _load_tracked_query(db, current_user.id).where(
            TrackedApplication.position_id == payload.position_id
        )
    )
    if existing is not None:
        existing.status = payload.status
        if payload.priority_rank is not None:
            existing.priority_rank = payload.priority_rank
        existing.notes = payload.notes
        if payload.checklist_state is not None:
            existing.checklist_state = _normalize_checklist(
                payload.checklist_state, existing.checklist_state
            )
        db.commit()
        db.refresh(existing)
        snap = _get_candidate_snapshot(db, current_user.id)
        return _to_tracked_out(existing, snap)

    current_count = int(
        db.scalar(
            select(func.count(TrackedApplication.id)).where(
                TrackedApplication.user_id == current_user.id
            )
        )
        or 0
    )
    if current_count >= MAX_TRACKED_APPLICATIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="ÖSYM kuralına paralel olarak en fazla 30 tercih takip edebilirsiniz.",
        )

    rank = payload.priority_rank if payload.priority_rank is not None else min(30, current_count + 1)
    row = TrackedApplication(
        user_id=current_user.id,
        announcement_id=position.announcement_id,
        position_id=position.id,
        status=payload.status,
        priority_rank=rank,
        notes=payload.notes,
        checklist_state=_normalize_checklist(payload.checklist_state),
    )
    db.add(row)
    db.commit()

    loaded = db.scalar(
        _load_tracked_query(db, current_user.id).where(TrackedApplication.id == row.id)
    )
    assert loaded is not None
    snap = _get_candidate_snapshot(db, current_user.id)
    return _to_tracked_out(loaded, snap)


@router.patch(
    "/applications/{tracked_id}",
    response_model=TrackedApplicationOut,
    dependencies=[Depends(verify_csrf_protection)],
)
def update_tracked_application(
    tracked_id: str,
    payload: TrackedApplicationUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TrackedApplicationOut:
    # IDOR koruması: yalnızca kullanıcının kendi kaydı
    row = db.scalar(
        _load_tracked_query(db, current_user.id).where(TrackedApplication.id == tracked_id)
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tercih kaydı bulunamadı.")

    if payload.status is not None:
        row.status = payload.status
    if payload.priority_rank is not None:
        row.priority_rank = payload.priority_rank
    if payload.notes is not None:
        row.notes = payload.notes
    if payload.checklist_state is not None:
        row.checklist_state = _normalize_checklist(payload.checklist_state, row.checklist_state)

    db.commit()
    db.refresh(row)
    snap = _get_candidate_snapshot(db, current_user.id)
    return _to_tracked_out(row, snap)


@router.delete(
    "/applications/{tracked_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf_protection)],
)
def delete_tracked_application(
    tracked_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    # IDOR koruması: yalnızca kullanıcının kendi kaydı
    row = db.scalar(
        select(TrackedApplication).where(
            TrackedApplication.id == tracked_id,
            TrackedApplication.user_id == current_user.id,
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tercih kaydı bulunamadı.")
    db.delete(row)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _escape_ics_text(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace(",", "\\,")
        .replace(";", "\\;")
    )


def _fmt_ics_utc(dt) -> str:
    aware = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    return aware.strftime("%Y%m%dT%H%M%SZ")


@router.get("/applications/export.ics")
def export_tracked_applications_ics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    rows = list(
        db.scalars(
            _load_tracked_query(db, current_user.id).order_by(
                TrackedApplication.priority_rank.asc()
            )
        ).all()
    )
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//KPSS Akilli Atama Asistani//TR",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]
    for row in rows:
        ann = row.announcement
        pos = row.position
        end_utc = (
            ann.application_end.replace(tzinfo=timezone.utc)
            if ann.application_end.tzinfo is None
            else ann.application_end.astimezone(timezone.utc)
        )
        start_event = end_utc - timedelta(hours=1)
        safe_url = validate_safe_external_link(ann.source_url)
        status_tr = _STATUS_LABELS_TR.get(row.status, row.status)
        desc = (
            f"Tercih Sırası: #{row.priority_rank} | Durum: {status_tr}\\n"
            f"Kurum: {ann.institution_name}\\n"
            f"KPSS: {pos.score_type} | Resmî Kaynak: {safe_url}"
        )
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:kpss-tercih-{row.id}@kpss-asistan",
                f"DTSTAMP:{_fmt_ics_utc(row.updated_at)}",
                f"DTSTART:{_fmt_ics_utc(start_event)}",
                f"DTEND:{_fmt_ics_utc(end_utc)}",
                f"SUMMARY:{_escape_ics_text(f'[Son Başvuru] #{row.priority_rank} {pos.position_title}')}",
                f"LOCATION:{_escape_ics_text(f'{pos.city} - {ann.institution_name}')}",
                f"DESCRIPTION:{_escape_ics_text(desc)}",
                f"URL:{safe_url}",
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                "TRIGGER:-PT48H",
                f"DESCRIPTION:{_escape_ics_text(f'48 saat kaldı: {pos.position_title}')}",
                "END:VALARM",
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                "TRIGGER:-PT6H",
                f"DESCRIPTION:{_escape_ics_text(f'Son 6 saat: {pos.position_title}')}",
                "END:VALARM",
                "END:VEVENT",
            ]
        )
    lines.append("END:VCALENDAR")
    content = "\r\n".join(lines) + "\r\n"
    return Response(
        content=content,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="kpss-tercih-takvimi.ics"'},
    )
