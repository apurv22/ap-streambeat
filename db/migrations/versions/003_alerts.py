"""Create alerts and model_versions tables

Revision ID: 003
Revises: 002
Create Date: 2026-03-25
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSON

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "model_versions",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("version", sa.String(30), unique=True, nullable=False),
        sa.Column("s3_key", sa.String(200), nullable=False),
        sa.Column("training_start", sa.Date, nullable=False),
        sa.Column("training_end", sa.Date, nullable=False),
        sa.Column("precision_score", sa.Float, nullable=False),
        sa.Column("recall", sa.Float, nullable=False),
        sa.Column("false_positive_rate", sa.Float, nullable=False),
        sa.Column("is_active", sa.Boolean, default=False, nullable=False),
        sa.Column("promoted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

    op.create_table(
        "alerts",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("cdn_region", sa.String(20), nullable=False),
        sa.Column("severity", sa.String(10), nullable=False),
        sa.Column("anomaly_score", sa.Float, nullable=False),
        sa.Column("contributing_features", JSON, nullable=False),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column(
            "window_metrics_id",
            sa.Integer,
            sa.ForeignKey("window_metrics.id"),
            nullable=True,
        ),
        sa.Column("model_version", sa.String(20), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged", sa.Boolean, default=False, nullable=False),
    )
    op.create_index(
        "ix_alerts_region_created", "alerts", ["cdn_region", "created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_alerts_region_created", table_name="alerts")
    op.drop_table("alerts")
    op.drop_table("model_versions")
