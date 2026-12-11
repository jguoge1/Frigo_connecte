"""Carry the request id from the API to Celery tasks (SCRUM-64).

When the API queues a task, the current request id goes into the message headers; the
worker restores it before running the task, so the task's logs and errors carry it.
Tasks started by beat have no request: they use their own task id.
"""

from contextvars import Token
from typing import Any

from celery.signals import before_task_publish, task_postrun, task_prerun

from app.core.logging import request_id_var

_tokens: dict[str, Token[str | None]] = {}


@before_task_publish.connect
def add_request_id_header(headers: dict[str, Any] | None = None, **_: Any) -> None:
    request_id = request_id_var.get()
    if request_id and headers is not None:
        headers.setdefault("request_id", request_id)


@task_prerun.connect
def restore_request_id(task_id: str, task: Any, **_: Any) -> None:
    request_id = getattr(task.request, "request_id", None) or f"task-{task_id}"
    _tokens[task_id] = request_id_var.set(request_id)


@task_postrun.connect
def clear_request_id(task_id: str, **_: Any) -> None:
    token = _tokens.pop(task_id, None)
    if token is not None:
        request_id_var.reset(token)
