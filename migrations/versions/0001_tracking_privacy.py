"""tracking privacy tables (#2644)

Revision ID: 0001_tracking_privacy
Revises:
Create Date: 2026-12-01
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001_tracking_privacy"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "track_identity_link",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), nullable=False),
        sa.Column("site_id", sa.String(36), nullable=False),
        sa.Column("contact_id", sa.String(64), nullable=False),
        sa.Column("anon_id", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("org_id", "contact_id", name="uq_track_identity_org_contact"),
    )
    op.create_index("ix_track_identity_anon", "track_identity_link", ["org_id", "anon_id"])

    op.create_table(
        "track_event",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), nullable=False),
        sa.Column("site_id", sa.String(36), nullable=False),
        sa.Column("event_key", sa.String(64), nullable=False),
        sa.Column("anon_id", sa.String(64), nullable=False),
        sa.Column("contact_id", sa.String(64), nullable=True),
        sa.Column("props", sa.JSON(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_track_event_org_contact", "track_event", ["org_id", "contact_id"])
    op.create_index("ix_track_event_org_occurred", "track_event", ["org_id", "occurred_at"])

    op.create_table(
        "track_daily_aggregate",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), nullable=False),
        sa.Column("site_id", sa.String(36), nullable=False),
        sa.Column("stat_date", sa.String(10), nullable=False),
        sa.Column("event_key", sa.String(64), nullable=False),
        sa.Column("anon_id", sa.String(64), nullable=False),
        sa.Column("contact_id", sa.String(64), nullable=True),
        sa.Column("event_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint(
            "org_id", "stat_date", "event_key", "anon_id", name="uq_track_agg_key"
        ),
    )
    op.create_index("ix_track_agg_contact", "track_daily_aggregate", ["org_id", "contact_id"])

    op.create_table(
        "deletion_request",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), nullable=False),
        sa.Column("site_id", sa.String(36), nullable=False),
        sa.Column("contact_id", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("requested_at", sa.DateTime(), nullable=False),
        sa.Column("requested_by", sa.String(64), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("last_error", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_deletion_status", "deletion_request", ["status", "requested_at"])
    op.create_index("ix_deletion_org_contact", "deletion_request", ["org_id", "contact_id"])

    op.create_table(
        "audit_log",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), nullable=False),
        sa.Column("site_id", sa.String(36), nullable=False),
        sa.Column("actor_id", sa.String(64), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("target_type", sa.String(48), nullable=False),
        sa.Column("target_id", sa.String(80), nullable=False),
        sa.Column("detail", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_audit_org_action", "audit_log", ["org_id", "action", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_audit_org_action", table_name="audit_log")
    op.drop_table("audit_log")
    op.drop_index("ix_deletion_org_contact", table_name="deletion_request")
    op.drop_index("ix_deletion_status", table_name="deletion_request")
    op.drop_table("deletion_request")
    op.drop_index("ix_track_agg_contact", table_name="track_daily_aggregate")
    op.drop_table("track_daily_aggregate")
    op.drop_index("ix_track_event_org_occurred", table_name="track_event")
    op.drop_index("ix_track_event_org_contact", table_name="track_event")
    op.drop_table("track_event")
    op.drop_index("ix_track_identity_anon", table_name="track_identity_link")
    op.drop_table("track_identity_link")
