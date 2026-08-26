"""Liveness and readiness.

Two endpoints, not one, because they answer different questions and a load
balancer that conflates them will pull a healthy instance out of rotation the
moment the database hiccups.
"""

from __future__ import annotations

import sqlalchemy as sa
from fastapi import APIRouter, Response, status

from lumasense_api.api.deps import SessionDep
from lumasense_api.schemas.common import ApiModel
from lumasense_api.settings import get_settings

router = APIRouter(tags=["health"])


class HealthResponse(ApiModel):
    """Service liveness."""

    status: str
    mode: str
    version: str


class ReadyResponse(ApiModel):
    """Service readiness, including its dependencies."""

    status: str
    database: str


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Report that the process is alive.

    Deliberately touches nothing external. A liveness probe that fails when the
    database is briefly unreachable causes a restart loop that makes the outage
    worse.

    Returns:
        The service's own state.
    """
    settings = get_settings()
    return HealthResponse(status="ok", mode=settings.mode, version="0.3.0")


@router.get("/health/ready", response_model=ReadyResponse)
async def ready(session: SessionDep, response: Response) -> ReadyResponse:
    """Report whether the service can serve traffic.

    Args:
        session: database session.
        response: the outgoing response, so the status code can be set.

    Returns:
        Readiness, with the database state named separately so a failure says
        which dependency is at fault.
    """
    try:
        await session.execute(sa.text("SELECT 1"))
    except Exception:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadyResponse(status="degraded", database="unreachable")
    return ReadyResponse(status="ok", database="ok")
