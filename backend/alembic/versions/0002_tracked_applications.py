"""Add candidate_tracked_applications table for preference & application workflow.

Revision ID: 0002_tracked_applications
Revises: 0001_initial_schema
Create Date: 2026-12-01 16:40:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002_tracked_applications"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def _portable_json() -> sa.JSON:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    json_type = _portable_json()

    op.create_table(
        "candidate_tracked_applications",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("announcement_id", sa.String(length=36), nullable=False),
        sa.Column("position_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("priority_rank", sa.Integer(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("checklist_state", json_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["announcement_id"], ["announcements.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["position_id"], ["announcement_positions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "position_id", name="uq_user_tracked_position"),
    )
    op.create_index(
        "ix_candidate_tracked_applications_user_id",
        "candidate_tracked_applications",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_candidate_tracked_applications_announcement_id",
        "candidate_tracked_applications",
        ["announcement_id"],
        unique=False,
    )
    op.create_index(
        "ix_candidate_tracked_applications_position_id",
        "candidate_tracked_applications",
        ["position_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_candidate_tracked_applications_position_id",
        table_name="candidate_tracked_applications",
    )
    op.drop_index(
        "ix_candidate_tracked_applications_announcement_id",
        table_name="candidate_tracked_applications",
    )
    op.drop_index(
        "ix_candidate_tracked_applications_user_id",
        table_name="candidate_tracked_applications",
    )
    op.drop_table("candidate_tracked_applications")
