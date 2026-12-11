import logging
import re
import time
import uuid

import sentry_sdk
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import request_id_var

logger = logging.getLogger("app.access")

# Accept the caller's X-Request-ID (app, kit) only if it is a short plain token.
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def route_template(scope: Scope) -> str:
    """Matched route as a template, e.g. /api/v1/households/{household_id}/inventory.

    FastAPI keeps nested routers, so the matched route only knows its own part of the path;
    the leading segments it lacks are the static router prefixes (/api/v1), taken from the URL.
    """
    template = getattr(scope.get("route"), "path", None)
    if not template:
        return "<unmatched>"
    path = scope.get("path", "")
    prefix_segments = path.count("/") - template.count("/")
    prefix = "/".join(path.split("/")[: prefix_segments + 1]) if prefix_segments > 0 else ""
    return prefix + template


class RequestContextMiddleware:
    """Gives every request an id, returns it as X-Request-ID, writes one access log line.

    The access line holds the route template (e.g. /api/v1/recipes/{recipe_id}), never the
    raw URL: no query string, no client IP.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = dict(scope["headers"]).get(b"x-request-id", b"").decode("latin-1")
        request_id = incoming if _VALID_REQUEST_ID.match(incoming) else uuid.uuid4().hex
        token = request_id_var.set(request_id)
        # Sentry records unhandled errors outside this middleware: tag its request scope too.
        sentry_sdk.set_tag("request_id", request_id)
        start = time.perf_counter()
        status = 500

        async def send_with_request_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message["headers"] = [
                    *message.get("headers", []),
                    (b"x-request-id", request_id.encode()),
                ]
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception:
            logger.exception("unhandled error")
            raise
        finally:
            logger.info(
                "request",
                extra={
                    "method": scope["method"],
                    "route": route_template(scope),
                    "status": status,
                    "duration_ms": round((time.perf_counter() - start) * 1000, 1),
                },
            )
            request_id_var.reset(token)
