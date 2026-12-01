from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import hashlib

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.analyzer.osym_guide_importer import parse_osym_tabular_text
from app.api.schemas import (
    CollectorRunOut,
    NotificationChannelPrefInput,
    NotificationChannelPrefOut,
    NotificationChannelSettingsOut,
    NotificationDeliveryLogOut,
    NotificationOut,
    OfficialSourceOut,
    SourceSyncRequest,
    StrictModel,
)
from app.collectors.orchestrator import run_source_sync
from app.config import get_settings
from app.db.base import utc_now
from app.db.models import (
    Announcement,
    AnnouncementPosition,
    CollectorRun,
    Notification,
    NotificationChannelPreference,
    NotificationDeliveryLog,
    OfficialSource,
    User,
)
from app.db.seed import ensure_reference_data
from app.db.session import get_db
from app.notifications.dispatcher import (
    dispatch_external_notification,
    get_or_create_channel_pref,
    mask_chat_id,
)
from app.notifications.service import notify_matching_users_for_announcement
from app.security.csrf import verify_csrf_protection
from app.security.deps import (
    get_current_user,
    get_optional_user,
    record_audit_event,
    require_admin,
)
from app.security.rate_limit import make_rate_limit_dependency
from app.security.sanitizer import sanitize_plain_text
from app.security.ssrf import SSRFBlockedError, validate_official_url

PRIMARY_CENTER_CODES = ["kariyer_kapisi", "resmi_gazete", "osym"]

router = APIRouter(tags=["Bildirimler & Resmî Kaynaklar"])
sync_rate_limit = make_rate_limit_dependency("source_sync", limit=5, window_seconds=300)
primary_sync_rate_limit = make_rate_limit_dependency("primary_sync", limit=3, window_seconds=300)
channel_test_rate_limit = make_rate_limit_dependency("channel_test", limit=5, window_seconds=300)


@router.get("/notifications", response_model=list[NotificationOut])
def list_my_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NotificationOut]:
    rows = list(
        db.scalars(
            select(Notification)
            .where(Notification.user_id == current_user.id)
            .order_by(Notification.created_at.desc())
            .limit(50)
        ).all()
    )
    return [
        NotificationOut(
            id=n.id,
            announcement_id=n.announcement_id,
            position_id=n.position_id,
            title=n.title,
            message=n.message,
            is_read=n.is_read,
            created_at=n.created_at,
        )
        for n in rows
    ]


@router.patch(
    "/notifications/{notification_id}/read",
    response_model=NotificationOut,
    dependencies=[Depends(verify_csrf_protection)],
)
def mark_notification_read(
    notification_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationOut:
    # IDOR koruması: yalnız oturum sahibi kullanıcının bildirimine izin ver
    notif = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == current_user.id,
        )
    )
    if notif is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bildirim bulunamadı.")
    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return NotificationOut(
        id=notif.id,
        announcement_id=notif.announcement_id,
        position_id=notif.position_id,
        title=notif.title,
        message=notif.message,
        is_read=notif.is_read,
        created_at=notif.created_at,
    )


@router.post(
    "/notifications/read-all",
    dependencies=[Depends(verify_csrf_protection)],
)
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    res = db.execute(
        update(Notification)
        .where(Notification.user_id == current_user.id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    db.commit()
    return {"updated": int(res.rowcount or 0)}


def _build_channel_settings_out(
    db: Session,
    pref: NotificationChannelPreference,
    user: User,
) -> NotificationChannelSettingsOut:
    settings = get_settings()
    logs = list(
        db.scalars(
            select(NotificationDeliveryLog)
            .where(NotificationDeliveryLog.user_id == user.id)
            .order_by(NotificationDeliveryLog.created_at.desc())
            .limit(12)
        ).all()
    )
    return NotificationChannelSettingsOut(
        pref=NotificationChannelPrefOut(
            in_app_enabled=pref.in_app_enabled,
            email_enabled=pref.email_enabled,
            email_address=pref.email_address,
            telegram_enabled=pref.telegram_enabled,
            telegram_chat_id_masked=mask_chat_id(pref.telegram_chat_id)
            if pref.telegram_chat_id
            else None,
            deadline_reminder_days=pref.deadline_reminder_days,
            min_match_score_to_notify=pref.min_match_score_to_notify,
            updated_at=pref.updated_at,
        ),
        smtp_configured=bool(settings.smtp_host),
        telegram_configured=bool(settings.telegram_bot_token),
        recent_logs=[
            NotificationDeliveryLogOut(
                id=lg.id,
                channel=lg.channel,
                status=lg.status,
                recipient_masked=lg.recipient_masked,
                subject=lg.subject,
                detail=lg.detail,
                created_at=lg.created_at,
            )
            for lg in logs
        ],
    )


@router.get("/notifications/channels", response_model=NotificationChannelSettingsOut)
def get_my_notification_channels(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationChannelSettingsOut:
    pref = get_or_create_channel_pref(db, current_user)
    db.commit()
    db.refresh(pref)
    return _build_channel_settings_out(db, pref, current_user)


@router.put(
    "/notifications/channels",
    response_model=NotificationChannelSettingsOut,
    dependencies=[Depends(verify_csrf_protection)],
)
def update_my_notification_channels(
    payload: NotificationChannelPrefInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationChannelSettingsOut:
    pref = get_or_create_channel_pref(db, current_user)
    pref.in_app_enabled = payload.in_app_enabled
    pref.email_enabled = payload.email_enabled
    pref.email_address = str(payload.email_address) if payload.email_address else None
    pref.telegram_enabled = payload.telegram_enabled
    if payload.telegram_chat_id is not None:
        pref.telegram_chat_id = payload.telegram_chat_id.strip() or None
    elif not payload.telegram_enabled:
        pref.telegram_chat_id = None
    pref.deadline_reminder_days = payload.deadline_reminder_days
    pref.min_match_score_to_notify = payload.min_match_score_to_notify
    db.commit()
    db.refresh(pref)
    return _build_channel_settings_out(db, pref, current_user)


@router.post(
    "/notifications/channels/test",
    response_model=NotificationChannelSettingsOut,
    dependencies=[Depends(verify_csrf_protection), Depends(channel_test_rate_limit)],
)
def test_my_notification_channels(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationChannelSettingsOut:
    pref = get_or_create_channel_pref(db, current_user)
    if not pref.email_enabled and not pref.telegram_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Test gönderebilmek için en az bir dış kanalı (E-posta veya Telegram) etkinleştirip kaydedin.",
        )
    dispatch_external_notification(
        db,
        user=current_user,
        title="Test Bildirimi — KPSS Akıllı Atama Asistanı",
        message="Bu mesaj seçili dış bildirim kanalınızın teslimat kontrolü için gönderilmiştir.",
    )
    db.commit()
    return _build_channel_settings_out(db, pref, current_user)


@router.get("/sources", response_model=list[OfficialSourceOut])
def list_official_sources(db: Session = Depends(get_db)) -> list[OfficialSourceOut]:
    ensure_reference_data(db)
    db.commit()
    sources = list(db.scalars(select(OfficialSource).order_by(OfficialSource.category.asc(), OfficialSource.name.asc())).all())
    return [
        OfficialSourceOut(
            code=s.code,
            name=s.name,
            category=s.category,
            base_url=s.base_url,
            feed_url=s.feed_url,
            is_enabled=s.is_enabled,
            last_checked_at=s.last_checked_at,
            last_status=s.last_status,
            last_error=s.last_error,
        )
        for s in sources
    ]


@router.post(
    "/sources/sync",
    dependencies=[Depends(verify_csrf_protection), Depends(sync_rate_limit)],
)
def trigger_source_sync(
    payload: SourceSyncRequest,
    request: Request,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    summaries = run_source_sync(db, source_codes=payload.source_codes)
    record_audit_event(
        db,
        event_type="SOURCE_SYNC_TRIGGERED",
        request=request,
        user_id=admin_user.id,
        status_code=status.HTTP_200_OK,
        detail=f"Resmî kaynak senkronizasyonu tetiklendi: {payload.source_codes or 'tümü'}",
    )
    return {"results": summaries}


@router.post(
    "/sources/sync-primary",
    dependencies=[Depends(verify_csrf_protection), Depends(primary_sync_rate_limit)],
)
def trigger_primary_center_sync(
    request: Request,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Sabit 3 ana merkezi (SBB Kamu İlan, Resmî Gazete, ÖSYM) tarar; development dışında admin ister."""
    settings = get_settings()
    if settings.app_env != "development":
        if current_user is None or current_user.role != "ADMIN":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Canlı kaynak senkronizasyonu yalnızca yönetici yetkisiyle tetiklenebilir.",
            )

    summaries = run_source_sync(db, source_codes=PRIMARY_CENTER_CODES)
    record_audit_event(
        db,
        event_type="PRIMARY_SOURCE_SYNC_TRIGGERED",
        request=request,
        user_id=current_user.id if current_user else None,
        status_code=status.HTTP_200_OK,
        detail="3 ana resmî merkez taraması tetiklendi.",
    )
    return {"results": summaries}


@router.get("/sources/runs", response_model=list[CollectorRunOut])
def list_source_runs(db: Session = Depends(get_db)) -> list[CollectorRunOut]:
    ensure_reference_data(db)
    rows = list(
        db.scalars(
            select(CollectorRun)
            .options(selectinload(CollectorRun.source))
            .order_by(CollectorRun.started_at.desc())
            .limit(30)
        ).all()
    )
    out: list[CollectorRunOut] = []
    for run in rows:
        duration_ms: int | None = None
        if run.finished_at is not None and run.started_at is not None:
            diff_ms = int((run.finished_at - run.started_at).total_seconds() * 1000)
            duration_ms = max(0, diff_ms)
        out.append(
            CollectorRunOut(
                id=run.id,
                source_code=run.source.code if run.source else "unknown",
                source_name=run.source.name if run.source else "Bilinmeyen Kaynak",
                started_at=run.started_at,
                finished_at=run.finished_at,
                duration_ms=duration_ms,
                status=run.status,
                fetched_count=run.fetched_count,
                new_count=run.new_count,
                updated_count=run.updated_count,
                error_message=run.error_message,
            )
        )
    return out


class OsymGuideAdminImportRequest(StrictModel):
    guide_title: str = Field(min_length=4, max_length=240)
    guide_period: str = Field(min_length=3, max_length=64)
    official_source_url: str = Field(min_length=12, max_length=500)
    application_start: datetime
    application_end: datetime
    table_text: str = Field(min_length=10, max_length=500_000)


@router.post(
    "/sources/import-osym-guide",
    dependencies=[Depends(verify_csrf_protection), Depends(sync_rate_limit)],
)
def import_osym_guide_official(
    payload: OsymGuideAdminImportRequest,
    request: Request,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Yalnızca ADMIN yetkisiyle ve .gov.tr URL doğrulamasıyla ÖSYM yerleştirme kılavuzu içe aktarır."""
    try:
        safe_url = validate_official_url(payload.official_source_url, resolve_dns=False)
    except SSRFBlockedError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Geçersiz resmî kaynak adresi: {exc}",
        ) from exc

    rows, parse_warnings = parse_osym_tabular_text(
        payload.table_text, default_period=payload.guide_period
    )
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=parse_warnings[0] if parse_warnings else "Kılavuz tablosundan kadro ayrıştırılamadı.",
        )

    ensure_reference_data(db)
    osym_source = db.scalar(select(OfficialSource).where(OfficialSource.code == "osym"))
    if osym_source is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="ÖSYM kaynak kaydı bulunamadı.",
        )

    clean_title = sanitize_plain_text(payload.guide_title, max_len=240)
    content_hash = hashlib.sha256(
        f"{clean_title}|{safe_url}|{payload.table_text[:4000]}".encode("utf-8")
    ).hexdigest()
    existing = db.scalar(select(Announcement).where(Announcement.content_hash == content_hash))
    if existing is not None:
        return {
            "announcement_id": existing.id,
            "imported_positions": len(existing.positions),
            "already_exists": True,
            "parse_warnings": parse_warnings,
        }

    now = utc_now()
    ann = Announcement(
        source_id=osym_source.id,
        external_id=f"OSYM-GUIDE-{content_hash[:12]}",
        title=clean_title,
        institution_name="ÖSYM Merkezî Yerleştirme",
        institution_type="MERKEZI_SINAV",
        recruitment_type="MERKEZI_ATAMA",
        source_url=safe_url,
        content_hash=content_hash,
        verification_status="VERIFIED_OFFICIAL",
        is_demo=False,
        published_at=now,
        application_start=payload.application_start,
        application_end=payload.application_end,
        last_checked_at=now,
        official_conditions_text=(
            f"{clean_title} ({payload.guide_period}) kapsamında {len(rows)} kadro satırı "
            "resmî kılavuz tablosundan içe aktarıldı."
        ),
        ai_summary=f"{payload.guide_period} kapsamında {len(rows)} merkezi yerleştirme kadrosu.",
    )
    for row in rows:
        ann.positions.append(
            AnnouncementPosition(
                position_title=f"[{row.kadro_kodu}] {row.institution_name} — {row.position_title}"[:195],
                city=row.city,
                quota=row.quota,
                education_level=row.education_level,
                score_type=row.score_type,
                min_kpss_score=(
                    Decimal(str(row.min_kpss_score)) if row.min_kpss_score is not None else None
                ),
                required_departments=row.required_departments,
                required_grad_codes=row.required_grad_codes,
                required_extra_codes=row.required_extra_codes,
                max_age=None,
                required_licenses=[],
                required_certificates=[],
                min_yds_score=None,
                special_conditions=row.special_conditions,
                historical_cutoff_score=(
                    Decimal(str(row.historical_cutoff_score))
                    if row.historical_cutoff_score is not None
                    else None
                ),
                historical_cutoff_period=row.historical_cutoff_period,
            )
        )

    db.add(ann)
    db.flush()
    notify_matching_users_for_announcement(db, ann)
    record_audit_event(
        db,
        event_type="OSYM_GUIDE_IMPORTED",
        request=request,
        user_id=admin_user.id,
        status_code=status.HTTP_200_OK,
        detail=f"ÖSYM kılavuzu içe aktarıldı: {clean_title} ({len(rows)} kadro)",
    )
    db.commit()
    return {
        "announcement_id": ann.id,
        "imported_positions": len(ann.positions),
        "already_exists": False,
        "parse_warnings": parse_warnings,
    }

