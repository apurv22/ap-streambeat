import logging
from datetime import date, datetime, timedelta, timezone

import redis
from sqlalchemy import delete, update

from config.settings import settings
from db.models import ModelVersion, RawEvent, WindowMetrics
from db.session import SessionLocal
from models.registry import ModelRegistry
from models.trainer import QoEModelTrainer
from workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="streambeat.retrain_model")
def retrain_model():
    """Periodic retraining task: train, evaluate, optionally promote."""
    trainer = QoEModelTrainer()
    today = date.today()
    start = today - timedelta(days=30)

    logger.info("Starting model training: %s to %s", start, today)
    result = trainer.train(start_date=start, end_date=today)

    session = SessionLocal()
    try:
        # Always record the training result
        model_version = ModelVersion(
            version=result.version,
            s3_key="",
            training_start=result.training_start,
            training_end=result.training_end,
            precision_score=result.precision_score,
            recall=result.recall,
            false_positive_rate=result.fpr,
            is_active=False,
        )

        # Check if model meets promotion criteria
        if result.recall > settings.model_eval_min_recall and result.fpr < settings.model_eval_max_fpr:
            logger.info(
                "Model %s meets criteria (recall=%.3f, fpr=%.3f). Promoting.",
                result.version, result.recall, result.fpr,
            )
            try:
                registry = ModelRegistry()
                s3_key = registry.upload(result.model, result.scaler, result.version)
                model_version.s3_key = s3_key
            except Exception:
                logger.exception("Failed to upload model to S3, storing locally")
                model_version.s3_key = f"local/{result.version}"

            # Deactivate current active model
            session.execute(
                update(ModelVersion)
                .where(ModelVersion.is_active == True)
                .values(is_active=False)
            )
            model_version.is_active = True
            model_version.promoted_at = datetime.now(timezone.utc)

            session.add(model_version)
            session.commit()

            # Notify via Redis
            try:
                r = redis.Redis.from_url(settings.redis_url)
                r.publish("streambeat:model_reload", result.version)
                r.close()
            except Exception:
                logger.exception("Failed to publish model reload signal")
        else:
            logger.info(
                "Model %s does NOT meet criteria (recall=%.3f, fpr=%.3f). Not promoting.",
                result.version, result.recall, result.fpr,
            )
            session.add(model_version)
            session.commit()

    except Exception:
        session.rollback()
        logger.exception("Failed to save model version")
        raise
    finally:
        session.close()

    return {
        "version": result.version,
        "recall": result.recall,
        "fpr": result.fpr,
        "precision": result.precision_score,
        "promoted": model_version.is_active,
    }


@celery_app.task(name="streambeat.cleanup_events")
def cleanup_events():
    """Delete old raw events and window metrics."""
    session = SessionLocal()
    try:
        cutoff_events = datetime.now(timezone.utc) - timedelta(days=7)
        result_events = session.execute(
            delete(RawEvent).where(RawEvent.timestamp < cutoff_events)
        )
        logger.info("Deleted %d raw events older than 7 days", result_events.rowcount)

        cutoff_metrics = datetime.now(timezone.utc) - timedelta(days=30)
        result_metrics = session.execute(
            delete(WindowMetrics).where(WindowMetrics.computed_at < cutoff_metrics)
        )
        logger.info("Deleted %d window metrics older than 30 days", result_metrics.rowcount)

        session.commit()
    except Exception:
        session.rollback()
        logger.exception("Cleanup failed")
        raise
    finally:
        session.close()
