from __future__ import annotations

from datetime import datetime, timezone
import math

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
    Announcement,
    CandidateProfile,
    Notification,
    NotificationChannelPreference,
    TrackedApplication,
    User,
)
from app.matching.engine import CandidateSnapshot, evaluate_position
from app.notifications.dispatcher import (
    dispatch_external_notification,
    get_or_create_channel_pref,
)


def _create_notification_if_absent(
    db: Session,
    *,
    user_id: str,
    announcement: Announcement,
    position_id: str | None,
    title: str,
    message: str,
) -> bool:
    if position_id is None:
        existing = db.scalar(
            select(Notification).where(
                Notification.user_id == user_id,
                Notification.announcement_id == announcement.id,
                Notification.position_id.is_(None),
                Notification.title == title[:240],
            )
        )
    else:
        existing = db.scalar(
            select(Notification).where(
                Notification.user_id == user_id,
                Notification.announcement_id == announcement.id,
                Notification.position_id == position_id,
            )
        )
    if existing is not None:
        return False
    db.add(
        Notification(
            user_id=user_id,
            announcement_id=announcement.id,
            position_id=position_id,
            title=title[:240],
            message=message,
            is_read=False,
        )
    )
    return True


def notify_matching_users_for_announcement(db: Session, announcement: Announcement) -> int:
    """Yeni bir ilan kaydedildiğinde uygun profillere uygulama içi ve dış kanal bildirimleri üretir."""
    profiles = list(
        db.scalars(
            select(CandidateProfile)
            .options(selectinload(CandidateProfile.user))
            .where(CandidateProfile.notifications_enabled.is_(True))
        ).all()
    )
    created = 0
    for profile in profiles:
        user = profile.user or db.get(User, profile.user_id)
        pref: NotificationChannelPreference | None = None
        if user is not None:
            pref = db.scalar(
                select(NotificationChannelPreference).where(
                    NotificationChannelPreference.user_id == user.id
                )
            )
        in_app_allowed = True if pref is None else pref.in_app_enabled

        candidate = CandidateSnapshot.from_orm_profile(profile)
        for pos in announcement.positions:
            match = evaluate_position(candidate, announcement, pos)
            if match.lifecycle_status == "EXPIRED" or not match.is_eligible:
                continue
            title = f"Yeni Uygun Alım: {announcement.institution_name}"
            demo_prefix = "[Örnek İlan] " if announcement.is_demo else ""
            message = (
                f"{demo_prefix}Yeni bir personel alımı bulundu. {profile.department_name} mezunları "
                f"({pos.position_title} - {pos.city}) başvurabiliyor. İlanın başvuru şartlarını inceleyin."
            )
            added = False
            if in_app_allowed:
                added = _create_notification_if_absent(
                    db,
                    user_id=profile.user_id,
                    announcement=announcement,
                    position_id=pos.id,
                    title=title,
                    message=message,
                )
                if added:
                    created += 1

            # Canlı resmî ilanlarda dış kanal (SMTP/Telegram) dağıtımı yap
            if added and not announcement.is_demo and user is not None:
                dispatch_external_notification(
                    db,
                    user=user,
                    title=title,
                    message=message,
                    source_url=announcement.source_url,
                    match_score=match.match_score,
                )
    db.flush()
    return created


def sync_initial_notifications_for_profile(
    db: Session,
    profile: CandidateProfile,
    *,
    max_items: int = 3,
) -> int:
    """Profil kaydedildiğinde mevcut aktif uygun ilanlardan ilk bildirimleri idempotent olarak üretir."""
    if not profile.notifications_enabled:
        return 0
    candidate = CandidateSnapshot.from_orm_profile(profile)
    announcements = list(
        db.scalars(
            select(Announcement)
            .options(selectinload(Announcement.positions))
            .order_by(Announcement.published_at.desc())
        ).all()
    )

    created = 0
    for ann in announcements:
        for pos in ann.positions:
            match = evaluate_position(candidate, ann, pos)
            if match.lifecycle_status == "EXPIRED" or not match.is_eligible:
                continue
            demo_prefix = "[Örnek İlan] " if ann.is_demo else ""
            title = f"Profilinize Uygun İlan: {ann.institution_name}"
            message = (
                f"{demo_prefix}Yeni bir personel alımı bulundu. {profile.department_name} mezunları "
                f"({pos.position_title} - {pos.city}) başvurabiliyor. İlanın başvuru şartlarını inceleyin."
            )
            if _create_notification_if_absent(
                db,
                user_id=profile.user_id,
                announcement=ann,
                position_id=pos.id,
                title=title,
                message=message,
            ):
                created += 1
                if created >= max_items:
                    db.flush()
                    return created
    db.flush()
    return created


def dispatch_tracked_deadline_reminders(
    db: Session,
    *,
    now_utc: datetime | None = None,
) -> int:
    """Tercih listesindeki yaklaşan son başvuru tarihleri için idempotent hatırlatma gönderir."""
    now = now_utc or datetime.now(timezone.utc)
    tracked_rows = list(
        db.scalars(
            select(TrackedApplication)
            .options(
                selectinload(TrackedApplication.user),
                selectinload(TrackedApplication.announcement),
                selectinload(TrackedApplication.position),
            )
            .where(TrackedApplication.status.in_(["PLANNED", "PREPARING"]))
        ).all()
    )

    sent_count = 0
    for row in tracked_rows:
        user = row.user
        ann = row.announcement
        pos = row.position
        if user is None or ann is None or pos is None or not user.is_active:
            continue

        end_dt = (
            ann.application_end.replace(tzinfo=timezone.utc)
            if ann.application_end.tzinfo is None
            else ann.application_end.astimezone(timezone.utc)
        )
        remaining_seconds = (end_dt - now).total_seconds()
        if remaining_seconds <= 0:
            continue

        pref = get_or_create_channel_pref(db, user)
        if remaining_seconds > pref.deadline_reminder_days * 86400:
            continue

        days_left = max(1, math.ceil(remaining_seconds / 86400))
        title = f"Son Başvuru Hatırlatması (#{row.priority_rank}): {pos.position_title}"
        message = (
            f"Tercih listenizdeki #{row.priority_rank} sıradaki '{pos.position_title}' "
            f"({ann.institution_name}) kadrosunun son başvuru tarihine yaklaşık {days_left} gün kaldı."
        )

        # position_id=None: eşleştirme bildirimiyle (uq_user_announcement_position) çakışmaz
        added = _create_notification_if_absent(
            db,
            user_id=user.id,
            announcement=ann,
            position_id=None,
            title=title,
            message=message,
        )
        if added:
            sent_count += 1
            dispatch_external_notification(
                db,
                user=user,
                title=title,
                message=message,
                source_url=ann.source_url,
            )

    if sent_count > 0:
        db.commit()
    return sent_count
