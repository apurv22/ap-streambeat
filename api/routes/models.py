from datetime import datetime, timezone

import redis
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select, update
from sqlalchemy.orm import Session

from config.settings import settings
from db.models import ModelVersion
from db.session import get_session

router = APIRouter(prefix="/models", tags=["models"])


@router.get("")
def list_models(session: Session = Depends(get_session)):
    stmt = select(ModelVersion).order_by(desc(ModelVersion.created_at))
    results = session.execute(stmt).scalars().all()
    return [
        {
            "id": m.id,
            "version": m.version,
            "s3_key": m.s3_key,
            "training_start": m.training_start.isoformat(),
            "training_end": m.training_end.isoformat(),
            "precision_score": m.precision_score,
            "recall": m.recall,
            "false_positive_rate": m.false_positive_rate,
            "is_active": m.is_active,
            "promoted_at": m.promoted_at.isoformat() if m.promoted_at else None,
            "created_at": m.created_at.isoformat() if m.created_at else None,
        }
        for m in results
    ]


@router.get("/active")
def get_active_model(session: Session = Depends(get_session)):
    stmt = select(ModelVersion).where(ModelVersion.is_active == True)
    model = session.execute(stmt).scalars().first()
    if not model:
        raise HTTPException(status_code=404, detail="No active model found")
    return {
        "id": model.id,
        "version": model.version,
        "s3_key": model.s3_key,
        "precision_score": model.precision_score,
        "recall": model.recall,
        "false_positive_rate": model.false_positive_rate,
        "promoted_at": model.promoted_at.isoformat() if model.promoted_at else None,
    }


@router.post("/{version}/promote")
def promote_model(
    version: str,
    session: Session = Depends(get_session),
):
    model = session.execute(
        select(ModelVersion).where(ModelVersion.version == version)
    ).scalars().first()
    if not model:
        raise HTTPException(status_code=404, detail="Model version not found")

    # Deactivate current active model
    session.execute(
        update(ModelVersion).where(ModelVersion.is_active == True).values(is_active=False)
    )

    # Activate the target version
    model.is_active = True
    model.promoted_at = datetime.now(timezone.utc)
    session.commit()

    # Notify via Redis pub/sub
    try:
        r = redis.Redis.from_url(settings.redis_url)
        r.publish("streambeat:model_reload", version)
        r.close()
    except Exception:
        pass  # Non-critical

    return {"version": version, "is_active": True, "promoted_at": model.promoted_at.isoformat()}
