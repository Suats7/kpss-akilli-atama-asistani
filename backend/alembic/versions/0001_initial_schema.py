"""Initial normalized schema for KPSS Akıllı Atama Asistanı.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-30 15:25:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def _portable_json() -> sa.JSON:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    json_type = _portable_json()

    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "official_sources",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("base_url", sa.String(length=500), nullable=False),
        sa.Column("feed_url", sa.String(length=500), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_status", sa.String(length=32), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_official_sources_code", "official_sources", ["code"], unique=True)

    op.create_table(
        "qualification_codes",
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("education_level", sa.String(length=32), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("matched_departments", json_type, nullable=False),
        sa.PrimaryKeyConstraint("code"),
    )
    op.create_index(
        "ix_qualification_codes_education_level",
        "qualification_codes",
        ["education_level"],
        unique=False,
    )

    op.create_table(
        "security_audit_logs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=True),
        sa.Column("ip_hash", sa.String(length=64), nullable=True),
        sa.Column("path", sa.String(length=255), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("detail", sa.String(length=500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_security_audit_logs_event_type", "security_audit_logs", ["event_type"], unique=False)
    op.create_index("ix_security_audit_logs_user_id", "security_audit_logs", ["user_id"], unique=False)

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("family_id", sa.String(length=36), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ip_hash", sa.String(length=64), nullable=True),
        sa.Column("user_agent_hash", sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"], unique=False)
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"], unique=False)

    op.create_table(
        "candidate_profiles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("kpss_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("kpss_year", sa.Integer(), nullable=False),
        sa.Column("education_level", sa.String(length=32), nullable=False),
        sa.Column("diploma_type", sa.String(length=80), nullable=False),
        sa.Column("department_name", sa.String(length=160), nullable=False),
        sa.Column("department_normalized", sa.String(length=160), nullable=False),
        sa.Column("score_type", sa.String(length=16), nullable=False),
        sa.Column("birth_year", sa.Integer(), nullable=True),
        sa.Column("driver_licenses", json_type, nullable=False),
        sa.Column("certificates", json_type, nullable=False),
        sa.Column("yds_score", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("qualification_codes", json_type, nullable=False),
        sa.Column("preferred_cities", json_type, nullable=False),
        sa.Column("notifications_enabled", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index(
        "ix_candidate_profiles_department_normalized",
        "candidate_profiles",
        ["department_normalized"],
        unique=False,
    )

    op.create_table(
        "announcements",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("source_id", sa.String(length=36), nullable=False),
        sa.Column("external_id", sa.String(length=160), nullable=False),
        sa.Column("title", sa.String(length=320), nullable=False),
        sa.Column("institution_name", sa.String(length=240), nullable=False),
        sa.Column("institution_type", sa.String(length=64), nullable=False),
        sa.Column("recruitment_type", sa.String(length=64), nullable=False),
        sa.Column("source_url", sa.String(length=600), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("application_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("application_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("official_conditions_text", sa.Text(), nullable=False),
        sa.Column("ai_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["source_id"], ["official_sources.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("content_hash"),
    )
    op.create_index("ix_announcements_application_end", "announcements", ["application_end"], unique=False)
    op.create_index("ix_announcements_external_id", "announcements", ["external_id"], unique=False)
    op.create_index("ix_announcements_institution_name", "announcements", ["institution_name"], unique=False)
    op.create_index("ix_announcements_is_demo", "announcements", ["is_demo"], unique=False)
    op.create_index("ix_announcements_source_id", "announcements", ["source_id"], unique=False)
    op.create_index(
        "ix_announcements_verification_status",
        "announcements",
        ["verification_status"],
        unique=False,
    )

    op.create_table(
        "collector_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("source_id", sa.String(length=36), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("fetched_count", sa.Integer(), nullable=False),
        sa.Column("new_count", sa.Integer(), nullable=False),
        sa.Column("updated_count", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["source_id"], ["official_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_collector_runs_source_id", "collector_runs", ["source_id"], unique=False)

    op.create_table(
        "announcement_positions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("announcement_id", sa.String(length=36), nullable=False),
        sa.Column("position_title", sa.String(length=200), nullable=False),
        sa.Column("city", sa.String(length=80), nullable=False),
        sa.Column("quota", sa.Integer(), nullable=False),
        sa.Column("education_level", sa.String(length=32), nullable=False),
        sa.Column("score_type", sa.String(length=16), nullable=False),
        sa.Column("min_kpss_score", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("required_departments", json_type, nullable=False),
        sa.Column("required_grad_codes", json_type, nullable=False),
        sa.Column("required_extra_codes", json_type, nullable=False),
        sa.Column("max_age", sa.Integer(), nullable=True),
        sa.Column("required_licenses", json_type, nullable=False),
        sa.Column("required_certificates", json_type, nullable=False),
        sa.Column("min_yds_score", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("special_conditions", json_type, nullable=False),
        sa.Column("historical_cutoff_score", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("historical_cutoff_period", sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(["announcement_id"], ["announcements.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_announcement_positions_announcement_id",
        "announcement_positions",
        ["announcement_id"],
        unique=False,
    )
    op.create_index("ix_announcement_positions_city", "announcement_positions", ["city"], unique=False)
    op.create_index(
        "ix_announcement_positions_education_level",
        "announcement_positions",
        ["education_level"],
        unique=False,
    )
    op.create_index(
        "ix_announcement_positions_score_type",
        "announcement_positions",
        ["score_type"],
        unique=False,
    )

    op.create_table(
        "notifications",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("announcement_id", sa.String(length=36), nullable=False),
        sa.Column("position_id", sa.String(length=36), nullable=True),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["announcement_id"], ["announcements.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["position_id"], ["announcement_positions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "announcement_id", "position_id", name="uq_user_announcement_position"),
    )
    op.create_index("ix_notifications_is_read", "notifications", ["is_read"], unique=False)
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_notifications_user_id", table_name="notifications")
    op.drop_index("ix_notifications_is_read", table_name="notifications")
    op.drop_table("notifications")

    op.drop_index("ix_announcement_positions_score_type", table_name="announcement_positions")
    op.drop_index("ix_announcement_positions_education_level", table_name="announcement_positions")
    op.drop_index("ix_announcement_positions_city", table_name="announcement_positions")
    op.drop_index("ix_announcement_positions_announcement_id", table_name="announcement_positions")
    op.drop_table("announcement_positions")

    op.drop_index("ix_collector_runs_source_id", table_name="collector_runs")
    op.drop_table("collector_runs")

    op.drop_index("ix_announcements_verification_status", table_name="announcements")
    op.drop_index("ix_announcements_source_id", table_name="announcements")
    op.drop_index("ix_announcements_is_demo", table_name="announcements")
    op.drop_index("ix_announcements_institution_name", table_name="announcements")
    op.drop_index("ix_announcements_external_id", table_name="announcements")
    op.drop_index("ix_announcements_application_end", table_name="announcements")
    op.drop_table("announcements")

    op.drop_index("ix_candidate_profiles_department_normalized", table_name="candidate_profiles")
    op.drop_table("candidate_profiles")

    op.drop_index("ix_refresh_tokens_user_id", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_family_id", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")

    op.drop_index("ix_security_audit_logs_user_id", table_name="security_audit_logs")
    op.drop_index("ix_security_audit_logs_event_type", table_name="security_audit_logs")
    op.drop_table("security_audit_logs")

    op.drop_index("ix_qualification_codes_education_level", table_name="qualification_codes")
    op.drop_table("qualification_codes")

    op.drop_index("ix_official_sources_code", table_name="official_sources")
    op.drop_table("official_sources")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
