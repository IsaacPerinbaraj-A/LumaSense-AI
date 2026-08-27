"""The FastAPI application.

Assembled by a factory rather than a module-level singleton, so tests build an
app with their own settings instead of mutating a global one.

**This service is never started on the development laptop** (build spec 1.2).
It runs on the workspace PC, or in the container P12 builds. Importing this
module is cheap and touches no database; the tests exercise it in-process
through an ASGI transport, which starts no server and opens no port.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from lumasense_api.api.errors import register_error_handlers
from lumasense_api.api.routers import (
    auth,
    followups,
    health,
    identity,
    media,
    media_files,
    parent,
    participants,
    ratings,
    results,
    users,
)
from lumasense_api.db.session import dispose_engine
from lumasense_api.schemas.common import ApiErrorBody
from lumasense_api.settings import Settings, get_settings

#: Every route lives under this prefix. The web client's base URL ends here, and
#: a future v2 gets its own tree rather than breaking callers of this one.
API_PREFIX = "/api/v1"

DESCRIPTION = """
LumaSense AI — communication assessment for children with multiple disabilities.

Decision support, not a replacement for clinical assessment.
"""


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage resources for the application's lifetime.

    Args:
        app: the application.

    Yields:
        Control, for the duration of the process.
    """
    del app
    yield
    # A hosted database counts connections against a quota; leaving them open
    # on shutdown eats into what the next process can open.
    await dispose_engine()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application.

    Args:
        settings: configuration to use; defaults to the process settings.

    Returns:
        The configured application.
    """
    resolved = settings or get_settings()

    app = FastAPI(
        title="LumaSense AI API",
        description=DESCRIPTION,
        version="0.3.0",
        lifespan=lifespan,
        # The schema is what generates the web client's types, so it is served
        # in every environment. It describes shapes, not data, and every route
        # it names still enforces its own authorisation.
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
        # Declared on every route so the published schema describes failures as
        # well as successes. Without this the generated client knows the shape
        # of a 200 and nothing about a 401 — and error handling is exactly where
        # a wrong guess reaches a clinician as a blank screen.
        responses={
            400: {"model": ApiErrorBody, "description": "Bad request"},
            401: {"model": ApiErrorBody, "description": "Not authenticated"},
            403: {"model": ApiErrorBody, "description": "Forbidden"},
            404: {"model": ApiErrorBody, "description": "Not found"},
            409: {"model": ApiErrorBody, "description": "Conflict"},
            422: {"model": ApiErrorBody, "description": "Validation error"},
            500: {"model": ApiErrorBody, "description": "Internal error"},
        },
    )

    # Empty by default: nginx serves the web app from the same origin (P12), so
    # no cross-origin request should succeed. A wildcard here would let any page
    # on the internet call this API with a user's browser.
    if resolved.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=resolved.cors_origin_list,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
            allow_headers=["Authorization", "Content-Type"],
            max_age=600,
        )

    register_error_handlers(app)

    for module in (
        health,
        auth,
        users,
        participants,
        identity,
        ratings,
        followups,
        media,
        media_files,
        parent,
        results,
    ):
        app.include_router(module.router, prefix=API_PREFIX)

    return app


def asgi_app() -> FastAPI:
    """Entry point for a process manager.

    Referenced as ``lumasense_api.main:asgi_app`` with uvicorn's ``--factory``,
    so the application is built once configuration is in the environment rather
    than at import time.

    Returns:
        The configured application.
    """
    return create_app()
