"""Engine and session management.

The runtime connection goes through a **transaction pooler**, which is what
makes many short-lived connections survivable but breaks anything that assumes
session-level state. Server-side prepared statements are exactly that: the
pooler hands the next statement to a different backend, and the prepared name is
not there. The failure is intermittent and load-dependent — the worst kind — so
both prepared-statement caches are disabled here, once, centrally.

The engine is built lazily. Importing this module must never require a
configured database, or a unit test that touches nothing would need one.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache
from typing import Any
from uuid import uuid4

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from lumasense_api.settings import Settings, get_settings


def _connect_args(settings: Settings) -> dict[str, Any]:
    """Build driver-level connection arguments.

    Args:
        settings: the resolved configuration.

    Returns:
        Keyword arguments for asyncpg.
    """
    args: dict[str, Any] = {
        # asyncpg's own cache. Zero because a transaction pooler does not keep
        # the backend that prepared the statement.
        "statement_cache_size": 0,
        # SQLAlchemy's separate cache, consumed by the asyncpg dialect from the
        # DBAPI arguments rather than from create_async_engine().
        "prepared_statement_cache_size": 0,
        # Even uncached, asyncpg names its prepared statements __asyncpg_stmt_1__,
        # __asyncpg_stmt_2__ and so on, counting per connection. A transaction
        # pooler multiplexes several clients onto one backend, so two of them
        # reach for the same name and the second gets
        # DuplicatePreparedStatementError. Unique names remove the collision.
        "prepared_statement_name_func": lambda: f"__lumasense_{uuid4()}__",
        # Long enough to absorb a cold start on a hosted database that has
        # scaled down, short enough that a genuine outage still surfaces.
        "timeout": 15.0,
        "server_settings": {"application_name": "lumasense-api"},
    }
    # TLS everywhere except a database on this machine: the hosted connection
    # crosses the public internet.
    if not settings.is_local_database:
        args["ssl"] = settings.ssl_mode
    return args


def build_engine(settings: Settings | None = None) -> AsyncEngine:
    """Create an async engine from configuration.

    Args:
        settings: configuration to use; defaults to the process settings.

    Returns:
        A configured :class:`~sqlalchemy.ext.asyncio.AsyncEngine`.
    """
    resolved = settings or get_settings()
    if resolved.is_sqlite:
        # No pooler, no TLS, no prepared-statement cache to worry about. Used by
        # the laptop-safe unit tests, never by a deployment.
        return create_async_engine(resolved.runtime_url, echo=resolved.db_echo)
    return create_async_engine(
        resolved.runtime_url,
        echo=resolved.db_echo,
        # A pooled connection can be closed at the far end without this end
        # noticing. Pre-ping trades one round trip for not surfacing a dead
        # connection as a request failure.
        pool_pre_ping=True,
        # Deliberately small. The external pooler does the real multiplexing;
        # a large local pool would just hold its connections hostage.
        pool_size=5,
        max_overflow=5,
        pool_recycle=1800,
        connect_args=_connect_args(resolved),
    )


@lru_cache(maxsize=1)
def get_engine() -> AsyncEngine:
    """Return the process-wide engine, built on first use.

    Returns:
        The cached engine.
    """
    return build_engine()


@lru_cache(maxsize=1)
def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    """Return the process-wide session factory.

    ``expire_on_commit`` is off so that an object stays readable after the
    transaction that wrote it commits — otherwise every attribute access after a
    commit triggers a lazy reload, which under asyncio raises rather than
    silently issuing a query.

    Returns:
        The cached session factory.
    """
    return async_sessionmaker(get_engine(), expire_on_commit=False, autoflush=False)


@asynccontextmanager
async def session_scope() -> AsyncIterator[AsyncSession]:
    """Run a unit of work in a transaction, committing or rolling back.

    Yields:
        An :class:`~sqlalchemy.ext.asyncio.AsyncSession` bound to a transaction.
    """
    async with get_sessionmaker()() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_session() -> AsyncIterator[AsyncSession]:
    """Yield a session for the duration of one request.

    The FastAPI dependency (P3). Kept here so that request handling and scripts
    share one definition of what a unit of work is.

    Yields:
        An :class:`~sqlalchemy.ext.asyncio.AsyncSession`.
    """
    async with session_scope() as session:
        yield session


async def dispose_engine() -> None:
    """Close every pooled connection.

    Called on application shutdown, and by scripts before the loop closes, so a
    hosted database does not hold connections open against its own limit.
    """
    if get_engine.cache_info().currsize:
        await get_engine().dispose()
