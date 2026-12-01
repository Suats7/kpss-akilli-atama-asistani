from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PortableJSON, UTCDateTime, generate_uuid, utc_now


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="CANDIDATE", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utc_now, onupdate=utc_now, nullable=False
    )

    profile: Mapped["CandidateProfile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    tracked_applications: Mapped[list["TrackedApplication"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    channel_preference: Mapped["NotificationChannelPreference | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    delivery_logs: Mapped[list["NotificationDeliveryLog"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    family_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)
    ip_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)

    user: Mapped["User"] = relationship(back_populates="refresh_tokens")


class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    kpss_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    kpss_year: Mapped[int] = mapped_column(Integer, default=2026, nullable=False)
    education_level: Mapped[str] = mapped_column(String(32), nullable=False)
    diploma_type: Mapped[str] = mapped_column(String(80), nullable=False)
    department_name: Mapped[str] = mapped_column(String(160), nullable=False)
    department_normalized: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    score_type: Mapped[str] = mapped_column(String(16), nullable=False)
    birth_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    driver_licenses: Mapped[list[str]] = mapped_column(PortableJSON, default=list, nullable=False)
    certificates: Mapped[list[str]] = mapped_column(PortableJSON, default=list, nullable=False)
    yds_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    qualification_codes: Mapped[list[str]] = mapped_column(PortableJSON, default=list, nullable=False)
    preferred_cities: Mapped[list[str]] = mapped_column(PortableJSON, default=list, nullable=False)
    notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utc_now, onupdate=utc_now, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="profile")


class OfficialSource(Base):
    __tablename__ = "official_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    base_url: Mapped[str] = mapped_column(String(500), nullable=False)
    feed_url: Mapped[str] = mapped_column(String(500), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_checked_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    last_status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    announcements: Mapped[list["Announcement"]] = relationship(back_populates="source")
    collector_runs: Mapped[list["CollectorRun"]] = relationship(
        back_populates="source", cascade="all, delete-orphan"
    )


class QualificationCode(Base):
    __tablename__ = "qualification_codes"

    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    education_level: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    matched_departments: Mapped[list[str]] = mapped_column(PortableJSON, default=list, nullable=False)


class Announcement(Base):
    __tablename__ = "announcements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    source_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("official_sources.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    external_id: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(320), nullable=False)
    institution_name: Mapped[str] = mapped_column(String(240), index=True, nullable=False)
    institution_type: Mapped[str] = mapped_column(String(64), nullable=False)
    recruitment_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_url: Mapped[str] = mapped_column(String(600), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    published_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    application_start: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    application_end: Mapped[datetime] = mapped_column(UTCDateTime(), index=True, nullable=False)
    last_checked_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)
    official_conditions_text: Mapped[str] = mapped_column(Text, nullable=False)
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utc_now, onupdate=utc_now, nullable=False
    )

    source: Mapped["OfficialSource"] = relationship(back_populates="announcements")
    positions: Mapped[list["AnnouncementPosition"]] = relationship(
        back_populates="announcement", cascade="all, delete-orphan"
    )
    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="announcement", cascade="all, delete-orphan"
    )


class AnnouncementPosition(Base):
    __tablename__ = "announcement_positions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    announcement_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("announcements.id", ondelete="CASCADE"), index=True, nullable=False
    )
    position_title: Mapped[str] = mapped_column(String(200), nullable=False)
    city: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    quota: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    education_level: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    score_type: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    min_kpss_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    required_departments: Mapped[list[str]] = mapped_column(PortableJSON, default=list, nullable=False)
    required_grad_codes: Mapped[list[str]] = mapped_column(PortableJSON, default=list, nullable=False)
    required_extra_codes: Mapped[list[str]] = mapped_column(PortableJSON, default=list, nullable=False)
    max_age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    required_licenses: Mapped[list[str]] = mapped_column(PortableJSON, default=list, nullable=False)
    required_certificates: Mapped[list[str]] = mapped_column(PortableJSON, default=list, nullable=False)
    min_yds_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    special_conditions: Mapped[list[str]] = mapped_column(PortableJSON, default=list, nullable=False)
    historical_cutoff_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    historical_cutoff_period: Mapped[str | None] = mapped_column(String(64), nullable=True)

    announcement: Mapped["Announcement"] = relationship(back_populates="positions")


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("user_id", "announcement_id", "position_id", name="uq_user_announcement_position"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    announcement_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("announcements.id", ondelete="CASCADE"), nullable=False
    )
    position_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("announcement_positions.id", ondelete="CASCADE"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship(back_populates="notifications")
    announcement: Mapped["Announcement"] = relationship(back_populates="notifications")


class CollectorRun(Base):
    __tablename__ = "collector_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    source_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("official_sources.id", ondelete="CASCADE"), index=True, nullable=False
    )
    started_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    fetched_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    new_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    source: Mapped["OfficialSource"] = relationship(back_populates="collector_runs")


class SecurityAuditLog(Base):
    __tablename__ = "security_audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    event_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    user_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    ip_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    path: Mapped[str] = mapped_column(String(255), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    detail: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)


class TrackedApplication(Base):
    """Adayın ÖSYM tercih sırası, durum ve belge kontrol listesi kaydı."""

    __tablename__ = "candidate_tracked_applications"
    __table_args__ = (
        UniqueConstraint("user_id", "position_id", name="uq_user_tracked_position"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    announcement_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("announcements.id", ondelete="CASCADE"), index=True, nullable=False
    )
    position_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("announcement_positions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), default="PLANNED", nullable=False)
    priority_rank: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    checklist_state: Mapped[dict[str, bool]] = mapped_column(PortableJSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utc_now, onupdate=utc_now, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="tracked_applications")
    announcement: Mapped["Announcement"] = relationship()
    position: Mapped["AnnouncementPosition"] = relationship()


class NotificationChannelPreference(Base):
    """Kullanıcının çok kanallı (uygulama içi, e-posta, Telegram) bildirim tercihleri."""

    __tablename__ = "notification_channel_prefs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    in_app_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    email_address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    telegram_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    telegram_chat_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    deadline_reminder_days: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    min_match_score_to_notify: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utc_now, onupdate=utc_now, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="channel_preference")


class NotificationDeliveryLog(Base):
    """Dış bildirim teslimatlarının PII maskeli denetim günlüğü."""

    __tablename__ = "notification_delivery_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    channel: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    recipient_masked: Mapped[str] = mapped_column(String(120), nullable=False)
    subject: Mapped[str] = mapped_column(String(240), nullable=False)
    detail: Mapped[str] = mapped_column(String(400), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, index=True, nullable=False)

    user: Mapped["User"] = relationship(back_populates="delivery_logs")
