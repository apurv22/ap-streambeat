import csv
import io
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import desc, select, update
from sqlalchemy.orm import Session

from db.models import Alert
from db.session import get_session

router = APIRouter(prefix="/alerts", tags=["alerts"])


class BulkAcknowledgeRequest(BaseModel):
    alert_ids: list[int]


@router.get("")
def list_alerts(
    region: str | None = None,
    severity: str | None = None,
    resolved: bool | None = None,
    limit: int = Query(50, le=500),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
):
    stmt = select(Alert).order_by(desc(Alert.created_at))

    if region:
        stmt = stmt.where(Alert.cdn_region == region)
    if severity:
        stmt = stmt.where(Alert.severity == severity)
    if resolved is not None:
        if resolved:
            stmt = stmt.where(Alert.resolved_at.is_not(None))
        else:
            stmt = stmt.where(Alert.resolved_at.is_(None))

    stmt = stmt.offset(offset).limit(limit)
    results = session.execute(stmt).scalars().all()

    return [
        {
            "id": a.id,
            "cdn_region": a.cdn_region,
            "severity": a.severity,
            "anomaly_score": a.anomaly_score,
            "contributing_features": a.contributing_features,
            "message": a.message,
            "model_version": a.model_version,
            "created_at": a.created_at.isoformat() if a.created_at else None,
            "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
            "acknowledged": a.acknowledged,
        }
        for a in results
    ]


@router.post("/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: int,
    session: Session = Depends(get_session),
):
    alert = session.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.acknowledged = True
    session.commit()
    return {"id": alert_id, "acknowledged": True}


@router.post("/bulk-acknowledge")
def bulk_acknowledge(
    body: BulkAcknowledgeRequest,
    session: Session = Depends(get_session),
):
    stmt = (
        update(Alert)
        .where(Alert.id.in_(body.alert_ids))
        .values(acknowledged=True)
    )
    result = session.execute(stmt)
    session.commit()
    return {"acknowledged_count": result.rowcount}


@router.post("/{alert_id}/resolve")
def resolve_alert(
    alert_id: int,
    session: Session = Depends(get_session),
):
    alert = session.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.resolved_at = datetime.now(timezone.utc)
    session.commit()
    return {"id": alert_id, "resolved_at": alert.resolved_at.isoformat()}


@router.get("/export")
def export_alerts(
    format: str = Query("csv"),
    start: str | None = None,
    end: str | None = None,
    session: Session = Depends(get_session),
):
    stmt = select(Alert).order_by(Alert.created_at)
    if start:
        stmt = stmt.where(Alert.created_at >= datetime.fromisoformat(start))
    if end:
        stmt = stmt.where(Alert.created_at <= datetime.fromisoformat(end))

    results = session.execute(stmt).scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "id", "cdn_region", "severity", "anomaly_score",
        "message", "created_at", "resolved_at", "acknowledged",
    ])
    for a in results:
        writer.writerow([
            a.id, a.cdn_region, a.severity, a.anomaly_score,
            a.message,
            a.created_at.isoformat() if a.created_at else "",
            a.resolved_at.isoformat() if a.resolved_at else "",
            a.acknowledged,
        ])

    output.seek(0)
    return StreamingResponse(
        output,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=alerts.csv"},
    )
