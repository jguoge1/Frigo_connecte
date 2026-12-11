"""Celery tasks. Tasks are sync; wrap async DB code with asyncio.run() when needed."""

from app.worker.celery_app import celery_app


@celery_app.task
def ping() -> str:
    return "pong"


@celery_app.task
def check_expiring_items() -> int:
    """Daily scan for items close to expiry, then push notifications (SCRUM-90, 89)."""
    # TODO(SCRUM-90)
    return 0
