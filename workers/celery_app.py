from celery import Celery
from celery.schedules import crontab

from config.settings import settings

celery_app = Celery(
    "streambeat",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)

celery_app.conf.beat_schedule = {
    "retrain-daily": {
        "task": "streambeat.retrain_model",
        "schedule": crontab(hour=3, minute=0),
    },
    "cleanup-events": {
        "task": "streambeat.cleanup_events",
        "schedule": crontab(hour=2, minute=0),
    },
}

celery_app.autodiscover_tasks(["workers"])
