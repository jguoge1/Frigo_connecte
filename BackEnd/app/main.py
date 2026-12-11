import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import health
from app.api.middleware import RequestContextMiddleware
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.errors import init_error_tracking
from app.core.logging import configure_logging
from app.db.session import engine
from app.fake.router import control_router as fake_control_router
from app.fake.router import fake_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await engine.dispose()


def create_app() -> FastAPI:
    configure_logging(settings.log_level, settings.log_format)
    init_error_tracking(
        settings.sentry_dsn,
        environment=settings.environment,
        release=settings.release,
        component="api",
    )

    app = FastAPI(
        title=f"{settings.project_name} (fake data)"
        if settings.fake_data
        else settings.project_name,
        version="0.1.0",
        debug=settings.debug,
        lifespan=lifespan,
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    # Outermost middleware: the request id exists before anything else runs.
    app.add_middleware(RequestContextMiddleware)

    app.include_router(health.router)
    if settings.fake_data:
        logger.warning("FAKE_DATA=true: serving in-memory fake data, the database is not used")
        app.include_router(fake_router, prefix=settings.api_v1_prefix)
        app.include_router(fake_control_router)
    else:
        app.include_router(api_router, prefix=settings.api_v1_prefix)
    # TODO(SCRUM-62): mount SQLAdmin here.
    return app


app = create_app()
