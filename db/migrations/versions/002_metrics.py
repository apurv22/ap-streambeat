"""Create window_metrics table

Revision ID: 002
Revises: 001
Create Date: 2026-03-25
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "window_metrics",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("cdn_region", sa.String(20), nullable=False),
        sa.Column("window_seconds", sa.Integer, nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("buffer_ratio_mean", sa.Float, nullable=False),
        sa.Column("buffer_ratio_p95", sa.Float, nullable=False),
        sa.Column("error_rate", sa.Float, nullable=False),
        sa.Column("startup_ms_p50", sa.Float, nullable=False),
        sa.Column("startup_ms_p95", sa.Float, nullable=False),
        sa.Column("bitrate_switches_mean", sa.Float, nullable=False),
        sa.Column("rebuffer_rate", sa.Float, nullable=False),
        sa.Column("active_sessions", sa.Integer, nullable=False),
        sa.Column("dropped_frames_rate", sa.Float, nullable=False),
    )
    op.create_index(
        "ix_window_metrics_region_computed",
        "window_metrics",
        ["cdn_region", "computed_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_window_metrics_region_computed", table_name="window_metrics")
    op.drop_table("window_metrics")
