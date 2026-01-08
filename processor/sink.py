import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from db.models import Alert, RawEvent, WindowMetrics
from db.session import SessionLocal

logger = logging.getLogger(__name__)


class PostgresSink:
    def __init__(self, session_factory=None):
        self._session_factory = session_factory or SessionLocal

    def batch_insert_events(self, events: list[dict], batch_size: int = 1000) -> int:
        """Bulk insert raw events to Postgres."""
        session: Session = self._session_factory()
        try:
            inserted = 0
            for i in range(0, len(events), batch_size):
                batch = events[i : i + batch_size]
                rows = []
                for e in batch:
                    ts = e.get("timestamp", 0)
                    if isinstance(ts, int):
                        ts = datetime.fromtimestamp(ts / 1000, tz=timezone.utc)
                    rows.append(
                        RawEvent(
                            event_id=e["event_id"],
                            session_id=e["session_id"],
                            user_id=e["user_id"],
                            cdn_region=e["cdn_region"],
                            cdn_node=e["cdn_node"],
                            timestamp=ts,
                            bitrate_kbps=e["bitrate_kbps"],
                            buffer_ratio=e["buffer_ratio"],
                            startup_time_ms=e["startup_time_ms"],
                            rebuffer_count=e["rebuffer_count"],
                            bitrate_switches=e["bitrate_switches"],
                            dropped_frames=e["dropped_frames"],
                            error_code=e.get("error_code"),
                            error_count=e.get("error_count", 0),
                            content_type=e["content_type"],
                            resolution=e["resolution"],
                            player_type=e["player_type"],
                            is_session_start=e.get("is_session_start", False),
                            is_session_end=e.get("is_session_end", False),
                        )
                    )
                session.add_all(rows)
                session.commit()
                inserted += len(rows)
            return inserted
        except Exception:
            session.rollback()
            logger.exception("Failed to insert events batch")
            raise
        finally:
            session.close()

    def insert_window_metrics(self, metrics: dict) -> WindowMetrics:
        """Insert a single window metrics row."""
        session: Session = self._session_factory()
        try:
            row = WindowMetrics(
                cdn_region=metrics["cdn_region"],
                window_seconds=metrics["window_seconds"],
                computed_at=datetime.now(timezone.utc),
                buffer_ratio_mean=metrics["buffer_ratio_mean"],
                buffer_ratio_p95=metrics["buffer_ratio_p95"],
                error_rate=metrics["error_rate"],
                startup_ms_p50=metrics.get("startup_ms_p50", 0.0),
                startup_ms_p95=metrics.get("startup_ms_p95", 0.0),
                bitrate_switches_mean=metrics["bitrate_switches_mean"],
                rebuffer_rate=metrics["rebuffer_rate"],
                active_sessions=metrics["active_sessions"],
                dropped_frames_rate=metrics["dropped_frames_rate"],
            )
            session.add(row)
            session.commit()
            session.refresh(row)
            return row
        except Exception:
            session.rollback()
            logger.exception("Failed to insert window metrics")
            raise
        finally:
            session.close()

    def insert_alert(self, alert_data: dict) -> Alert:
        """Insert a single alert row."""
        session: Session = self._session_factory()
        try:
            row = Alert(
                cdn_region=alert_data["cdn_region"],
                severity=alert_data["severity"],
                anomaly_score=alert_data["anomaly_score"],
                contributing_features=alert_data["contributing_features"],
                message=alert_data["message"],
                window_metrics_id=alert_data.get("window_metrics_id"),
                model_version=alert_data.get("model_version"),
            )
            session.add(row)
            session.commit()
            session.refresh(row)
            return row
        except Exception:
            session.rollback()
            logger.exception("Failed to insert alert")
            raise
        finally:
            session.close()
