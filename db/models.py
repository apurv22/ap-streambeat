from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
    ForeignKey,
    func,
)
from sqlalchemy.dialects.postgresql import JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class RawEvent(Base):
    __tablename__ = "raw_events"
    __table_args__ = (
        Index("ix_raw_events_region_timestamp", "cdn_region", "timestamp"),
    )

    event_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    user_id: Mapped[str] = mapped_column(String(36))
    cdn_region: Mapped[str] = mapped_column(String(20))
    cdn_node: Mapped[str] = mapped_column(String(50))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    # Playback quality
    bitrate_kbps: Mapped[int] = mapped_column(Integer)
    buffer_ratio: Mapped[float] = mapped_column(Float)
    startup_time_ms: Mapped[int] = mapped_column(Integer)
    rebuffer_count: Mapped[int] = mapped_column(Integer)
    bitrate_switches: Mapped[int] = mapped_column(Integer)
    dropped_frames: Mapped[int] = mapped_column(Integer)

    # Errors
    error_code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    error_count: Mapped[int] = mapped_column(Integer)

    # Context
    content_type: Mapped[str] = mapped_column(String(10))
    resolution: Mapped[str] = mapped_column(String(10))
    player_type: Mapped[str] = mapped_column(String(20))
    is_session_start: Mapped[bool] = mapped_column(Boolean)
    is_session_end: Mapped[bool] = mapped_column(Boolean)


class WindowMetrics(Base):
    __tablename__ = "window_metrics"
    __table_args__ = (
        Index("ix_window_metrics_region_computed", "cdn_region", "computed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cdn_region: Mapped[str] = mapped_column(String(20))
    window_seconds: Mapped[int] = mapped_column(Integer)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    buffer_ratio_mean: Mapped[float] = mapped_column(Float)
    buffer_ratio_p95: Mapped[float] = mapped_column(Float)
    error_rate: Mapped[float] = mapped_column(Float)
    startup_ms_p50: Mapped[float] = mapped_column(Float)
    startup_ms_p95: Mapped[float] = mapped_column(Float)
    bitrate_switches_mean: Mapped[float] = mapped_column(Float)
    rebuffer_rate: Mapped[float] = mapped_column(Float)
    active_sessions: Mapped[int] = mapped_column(Integer)
    dropped_frames_rate: Mapped[float] = mapped_column(Float)


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        Index("ix_alerts_region_created", "cdn_region", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cdn_region: Mapped[str] = mapped_column(String(20))
    severity: Mapped[str] = mapped_column(String(10))
    anomaly_score: Mapped[float] = mapped_column(Float)
    contributing_features: Mapped[list] = mapped_column(JSON, default=list)
    message: Mapped[str] = mapped_column(Text)
    window_metrics_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("window_metrics.id"), nullable=True
    )
    model_version: Mapped[str | None] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version: Mapped[str] = mapped_column(String(30), unique=True)
    s3_key: Mapped[str] = mapped_column(String(200))
    training_start: Mapped[date] = mapped_column(Date)
    training_end: Mapped[date] = mapped_column(Date)
    precision_score: Mapped[float] = mapped_column(Float)
    recall: Mapped[float] = mapped_column(Float)
    false_positive_rate: Mapped[float] = mapped_column(Float)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    promoted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
