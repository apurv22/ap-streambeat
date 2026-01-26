from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from config.settings import settings
from db.models import WindowMetrics
from db.session import get_session

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/{region}")
def get_region_metrics(
    region: str,
    window: int = Query(300, description="Window size in seconds"),
    limit: int = Query(100, le=1000),
    session: Session = Depends(get_session),
):
    stmt = (
        select(WindowMetrics)
        .where(WindowMetrics.cdn_region == region)
        .where(WindowMetrics.window_seconds == window)
        .order_by(desc(WindowMetrics.computed_at))
        .limit(limit)
    )
    results = session.execute(stmt).scalars().all()
    return [
        {
            "id": r.id,
            "cdn_region": r.cdn_region,
            "window_seconds": r.window_seconds,
            "computed_at": r.computed_at.isoformat() if r.computed_at else None,
            "buffer_ratio_mean": r.buffer_ratio_mean,
            "buffer_ratio_p95": r.buffer_ratio_p95,
            "error_rate": r.error_rate,
            "startup_ms_p50": r.startup_ms_p50,
            "startup_ms_p95": r.startup_ms_p95,
            "bitrate_switches_mean": r.bitrate_switches_mean,
            "rebuffer_rate": r.rebuffer_rate,
            "active_sessions": r.active_sessions,
            "dropped_frames_rate": r.dropped_frames_rate,
        }
        for r in results
    ]


@router.get("/summary/all")
def get_metrics_summary(session: Session = Depends(get_session)):
    """Return the latest 300s window metrics for all regions."""
    summary = {}
    for region in settings.simulator_regions_list:
        stmt = (
            select(WindowMetrics)
            .where(WindowMetrics.cdn_region == region)
            .where(WindowMetrics.window_seconds == 300)
            .order_by(desc(WindowMetrics.computed_at))
            .limit(1)
        )
        result = session.execute(stmt).scalars().first()
        if result:
            summary[region] = {
                "buffer_ratio_mean": result.buffer_ratio_mean,
                "buffer_ratio_p95": result.buffer_ratio_p95,
                "error_rate": result.error_rate,
                "startup_ms_p50": result.startup_ms_p50,
                "startup_ms_p95": result.startup_ms_p95,
                "bitrate_switches_mean": result.bitrate_switches_mean,
                "rebuffer_rate": result.rebuffer_rate,
                "active_sessions": result.active_sessions,
                "dropped_frames_rate": result.dropped_frames_rate,
                "computed_at": result.computed_at.isoformat() if result.computed_at else None,
            }
        else:
            summary[region] = None
    return summary
