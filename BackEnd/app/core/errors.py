"""Error tracking with the Sentry SDK (SCRUM-64).

Works with Sentry (EU region) or a self-hosted GlitchTip: only SENTRY_DSN changes.
No DSN, no reporting (dev, tests).
"""

from typing import Any

import sentry_sdk
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.logging import ignore_logger
from sentry_sdk.integrations.starlette import StarletteIntegration

from app.core.logging import request_id_var

# 5xx are reported, except 501: stub routes answer 501 until their ticket is done.
REPORTED_STATUS_CODES = {500, *range(502, 600)}

# Request headers safe to keep in an event; everything else is dropped.
_SAFE_HEADERS = {"content-type", "content-length", "user-agent", "x-request-id"}


def scrub_event(event: dict[str, Any], _hint: dict[str, Any]) -> dict[str, Any]:
    """Strip personal data from an event before it leaves the server, tag the request id."""
    request = event.get("request")
    if request:
        for key in ("query_string", "data", "cookies", "env"):
            request.pop(key, None)
        headers = request.get("headers") or {}
        request["headers"] = {k: v for k, v in headers.items() if k.lower() in _SAFE_HEADERS}
    event.pop("user", None)

    request_id = request_id_var.get()
    if request_id:
        event.setdefault("tags", {})["request_id"] = request_id
    return event


def init_error_tracking(
    dsn: str | None,
    *,
    environment: str,
    release: str | None,
    component: str,
    **options: Any,
) -> bool:
    """Start reporting errors. Returns False when no DSN is configured."""
    if not dsn:
        return False
    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        release=release,
        send_default_pii=False,
        include_local_variables=False,  # local variables can hold personal data
        max_request_body_size="never",
        traces_sample_rate=0.0,  # errors only, no performance tracing
        before_send=scrub_event,
        integrations=[
            StarletteIntegration(failed_request_status_codes=REPORTED_STATUS_CODES),
            FastApiIntegration(failed_request_status_codes=REPORTED_STATUS_CODES),
        ],
        **options,
    )
    sentry_sdk.set_tag("component", component)
    # The access logger also logs unhandled errors; the framework integration already
    # reports them, so don't send them twice.
    ignore_logger("app.access")
    return True
