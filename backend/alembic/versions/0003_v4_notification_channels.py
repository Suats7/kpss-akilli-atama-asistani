"""Add multi-channel notification preferences and delivery logs tables.

Revision ID: 0003_v4_notification_channels
Revises: 0002_tracked_applications
Create Date: 2026-12-01 17:35:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0003_v4_notification_channels"
down_revision = "0002_tracked_applications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "notification_channel_prefs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("in_app_enabled", sa.Boolean(), nullable=False),
        sa.Column("email_enabled", sa.Boolean(), nullable=False),
        sa.Column("email_address", sa.String(length=255), nullable=True),
        sa.Column("telegram_enabled", sa.Boolean(), nullable=False),
        sa.Column("telegram_chat_id", sa.String(length=32), nullable=True),
        sa.Column("deadline_reminder_days", sa.Integer(), nullable=False),
        sa.Column("min_match_score_to_notify", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index(
        "ix_notification_channel_prefs_user_id",
        "notification_channel_prefs",
        ["user_id"],
        unique=True,
    )

    op.create_table(
        "notification_delivery_logs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("channel", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("recipient_masked", sa.String(length=120), nullable=False),
        sa.Column("subject", sa.String(length=240), nullable=False),
        sa.Column("detail", sa.String(length=400), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_notification_delivery_logs_user_id",
        "notification_delivery_logs",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_notification_delivery_logs_created_at",
        "notification_delivery_logs",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_notification_delivery_logs_created_at", table_name="notification_delivery_logs")
    op.drop_index("ix_notification_delivery_logs_user_id", table_name="notification_delivery_logs")
    op.drop_table("notification_delivery_logs")
    op.drop_index("ix_notification_channel_prefs_user_id", table_name="notification_channel_prefs")
    op.drop_table("notification_channel_prefs")
