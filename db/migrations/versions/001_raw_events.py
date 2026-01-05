"""Create raw_events table

Revision ID: 001
Revises:
Create Date: 2026-03-25
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "raw_events",
        sa.Column("event_id", sa.String(36), primary_key=True),
        sa.Column("session_id", sa.String(36), nullable=False, index=True),
        sa.Column("user_id", sa.String(36), nullable=False),
        sa.Column("cdn_region", sa.String(20), nullable=False),
        sa.Column("cdn_node", sa.String(50), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("bitrate_kbps", sa.Integer, nullable=False),
        sa.Column("buffer_ratio", sa.Float, nullable=False),
        sa.Column("startup_time_ms", sa.Integer, nullable=False),
        sa.Column("rebuffer_count", sa.Integer, nullable=False),
        sa.Column("bitrate_switches", sa.Integer, nullable=False),
        sa.Column("dropped_frames", sa.Integer, nullable=False),
        sa.Column("error_code", sa.String(30), nullable=True),
        sa.Column("error_count", sa.Integer, nullable=False),
        sa.Column("content_type", sa.String(10), nullable=False),
        sa.Column("resolution", sa.String(10), nullable=False),
        sa.Column("player_type", sa.String(20), nullable=False),
        sa.Column("is_session_start", sa.Boolean, nullable=False),
        sa.Column("is_session_end", sa.Boolean, nullable=False),
    )
    op.create_index(
        "ix_raw_events_region_timestamp", "raw_events", ["cdn_region", "timestamp"]
    )


def downgrade() -> None:
    op.drop_index("ix_raw_events_region_timestamp", table_name="raw_events")
    op.drop_table("raw_events")
