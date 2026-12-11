from typing import Any

from celery import Celery
from celery.schedules import crontab
from celery.signals import setup_logging

from app.core.config import settings
from app.core.errors import init_error_tracking
from app.core.logging import configure_logging

# Importing it connects the signals that carry the request id into tasks.
from app.worker import context  # noqa: F401


@setup_logging.connect
def _use_app_logging(**_: Any) -> None:
    """Replace Celery's log setup with the app's JSON logs."""
    configure_logging(settings.log_level, settings.log_format)


init_error_tracking(
    settings.sentry_dsn,
    environment=settings.environment,
    release=settings.release,
    component="worker",
)

celery_app = Celery(
    "frig0",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.worker.tasks"],
)

celery_app.conf.update(
    timezone="Europe/Paris",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "check-expiring-items": {
            "task": "app.worker.tasks.check_expiring_items",
            "schedule": crontab(hour=8, minute=0),
        },
    },
)
