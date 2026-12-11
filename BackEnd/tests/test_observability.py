"""SCRUM-64: request id, JSON logs without personal data, error tracking."""

import io
import json
import logging
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest
import sentry_sdk
from httpx import ASGITransport, AsyncClient
from sentry_sdk.envelope import Envelope
from sentry_sdk.transport import Transport

from app.core.errors import init_error_tracking
from app.core.logging import JsonFormatter, RequestIdFilter, request_id_var
from app.main import create_app
from app.worker.context import add_request_id_header, clear_request_id, restore_request_id


@pytest.fixture
def json_logs() -> Iterator[io.StringIO]:
    """Capture root logs through the real filter + formatter."""
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.addFilter(RequestIdFilter())
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    previous_level = root.level
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    yield stream
    root.removeHandler(handler)
    root.setLevel(previous_level)


def _lines(stream: io.StringIO) -> list[dict[str, Any]]:
    return [json.loads(line) for line in stream.getvalue().splitlines()]


# ---------- request id ----------


async def test_request_id_generated_and_returned(client: AsyncClient) -> None:
    r = await client.get("/health")
    request_id = r.headers["x-request-id"]
    assert len(request_id) == 32 and int(request_id, 16) >= 0


async def test_request_id_from_caller_is_kept(client: AsyncClient) -> None:
    r = await client.get("/health", headers={"X-Request-ID": "kit-42.abc"})
    assert r.headers["x-request-id"] == "kit-42.abc"


async def test_invalid_request_id_is_replaced(client: AsyncClient) -> None:
    r = await client.get("/health", headers={"X-Request-ID": "<script>alert(1)</script>"})
    assert r.headers["x-request-id"] != "<script>alert(1)</script>"
    assert len(r.headers["x-request-id"]) == 32


# ---------- access log ----------


async def test_access_log_is_json_with_request_id(client: AsyncClient, json_logs) -> None:
    r = await client.get("/health")
    access = [line for line in _lines(json_logs) if line["logger"] == "app.access"]
    assert access == [
        {
            "ts": access[0]["ts"],
            "level": "INFO",
            "logger": "app.access",
            "msg": "request",
            "request_id": r.headers["x-request-id"],
            "method": "GET",
            "route": "/health",
            "status": 200,
            "duration_ms": access[0]["duration_ms"],
        }
    ]


async def test_access_log_has_no_personal_data(client: AsyncClient, json_logs) -> None:
    rid = "00000000-0000-0000-0000-000000000000"
    await client.get(
        f"/api/v1/households/{rid}/inventory?email=jean.dupont@example.org",
        headers={"Authorization": "Bearer secret-token"},
    )
    output = json_logs.getvalue()
    assert "jean.dupont" not in output
    assert "secret-token" not in output
    assert "127.0.0.1" not in output
    (line,) = [x for x in _lines(json_logs) if x["logger"] == "app.access"]
    assert line["route"] == "/api/v1/households/{household_id}/inventory"


async def test_unknown_url_is_not_logged_verbatim(client: AsyncClient, json_logs) -> None:
    await client.get("/jean.dupont@example.org")
    assert "jean.dupont" not in json_logs.getvalue()
    (line,) = [x for x in _lines(json_logs) if x["logger"] == "app.access"]
    assert line["route"] == "<unmatched>" and line["status"] == 404


# ---------- error tracking ----------


class CaptureTransport(Transport):
    def __init__(self) -> None:
        super().__init__()
        self.envelopes: list[Envelope] = []

    def capture_envelope(self, envelope: Envelope) -> None:
        self.envelopes.append(envelope)

    def events(self) -> list[dict[str, Any]]:
        return [e.get_event() for e in self.envelopes if e.get_event() is not None]


@pytest.fixture
def captured() -> Iterator[CaptureTransport]:
    transport = CaptureTransport()
    init_error_tracking(
        "https://public@errors.example.invalid/1",
        environment="test",
        release="test",
        component="api",
        transport=transport,
    )
    yield transport
    sentry_sdk.get_client().close()
    sentry_sdk.init()  # back to a disabled client


async def _boom_client() -> AsyncClient:
    app = create_app()

    @app.get("/boom")
    async def boom(email: str = "") -> None:
        user_email = email  # noqa: F841 — a local holding personal data
        raise RuntimeError("boom")

    return AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test"
    )


async def test_api_exception_is_reported_with_stack_trace(captured: CaptureTransport) -> None:
    async with await _boom_client() as c:
        r = await c.get(
            "/boom?email=jean.dupont@example.org",
            headers={"X-Request-ID": "req-123", "Cookie": "session=abc"},
        )
    assert r.status_code == 500
    sentry_sdk.flush()

    (event,) = captured.events()
    (exc,) = event["exception"]["values"]
    assert exc["type"] == "RuntimeError" and exc["value"] == "boom"
    assert any(f["function"] == "boom" for f in exc["stacktrace"]["frames"])
    assert event["tags"]["request_id"] == "req-123"
    assert event["tags"]["component"] == "api"

    dumped = json.dumps(event)
    assert "jean.dupont" not in dumped  # query string and local variables stripped
    assert "session=abc" not in dumped  # cookies stripped
    assert "user" not in event


async def test_not_implemented_stub_is_not_reported(captured: CaptureTransport) -> None:
    async with await _boom_client() as c:
        r = await c.get("/api/v1/recipes")
    assert r.status_code == 501
    sentry_sdk.flush()
    assert captured.events() == []


def test_no_dsn_disables_error_tracking() -> None:
    assert init_error_tracking(None, environment="test", release=None, component="api") is False


# ---------- worker ----------


def test_request_id_travels_from_api_to_task() -> None:
    headers: dict[str, Any] = {}
    token = request_id_var.set("req-xyz")
    add_request_id_header(headers=headers)
    request_id_var.reset(token)
    assert headers == {"request_id": "req-xyz"}

    task = SimpleNamespace(request=SimpleNamespace(request_id=headers["request_id"]))
    restore_request_id(task_id="t1", task=task)
    assert request_id_var.get() == "req-xyz"
    clear_request_id(task_id="t1")
    assert request_id_var.get() is None


def test_scheduled_task_uses_its_task_id() -> None:
    restore_request_id(task_id="t2", task=SimpleNamespace(request=SimpleNamespace()))
    assert request_id_var.get() == "task-t2"
    clear_request_id(task_id="t2")
