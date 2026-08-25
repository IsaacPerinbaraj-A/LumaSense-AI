"""Synchronous database access for tasks.

Celery's prefork pool runs each task in an ordinary synchronous process. The
API's async engine could be driven from one with ``asyncio.run`` per task, but
that builds and tears down an event loop and a connection pool for every
message — all cost, no benefit. A synchronous engine is the straightforward fit.

The ORM models are the API's, **imported rather than restated**. Two definitions
of one table drift, and the drift surfaces as a task writing a column the API no
longer reads. Importing ``lumasense_api.db.models`` also picks up the configured
schema, so worker and API cannot disagree about where the tables live.

The same transaction-pooler caveat applies as in the API: server-side prepared
statements do not survive a pooler that hands the next statement to a different
backend. psycopg is told not to create them.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from lumasense_api.settings import DEFAULT_SSL_MODE, normalise_database_url
from lumasense_worker.settings import WorkerSettings, get_settings


def _is_local(url: str) -> bool:
    """Whether the database is on this machine.

    Args:
        url: the configured database URL.

    Returns:
        True for SQLite or a loopback host, the one case where TLS is not
        required.
    """
    if url.startswith("sqlite"):
        return True
    return (urlsplit(url).hostname or "") in {"localhost", "127.0.0.1", "::1"}


def _connect_args(settings: WorkerSettings) -> dict[str, Any]:
    """Build driver-level connection arguments.

    Args:
        settings: the resolved configuration.

    Returns:
        Keyword arguments for psycopg.
    """
    args: dict[str, Any] = {
        # A transaction pooler does not keep the backend that prepared a
        # statement, so preparing one is at best wasted and at worst an
        # intermittent DuplicatePreparedStatement under load. None disables it.
        "prepare_threshold": None,
        "connect_timeout": 15,
        # Named so a DBA looking at pg_stat_activity can tell the worker's
        # connections from the API's.
        "application_name": "lumasense-worker",
    }
    if not _is_local(settings.database_url):
        args["sslmode"] = normalise_database_url(settings.database_url)[1] or DEFAULT_SSL_MODE
    return args


def build_engine(settings: WorkerSettings | None = None) -> Engine:
    """Create a synchronous engine from configuration.

    Args:
        settings: configuration to use; defaults to the process settings.

    Returns:
        A configured :class:`~sqlalchemy.Engine`.
    """
    resolved = settings or get_settings()
    if resolved.is_sqlite:
        return create_engine(resolved.sync_url, echo=resolved.db_echo)
    return create_engine(
        resolved.sync_url,
        echo=resolved.db_echo,
        pool_pre_ping=True,
        # One connection per task process, plus headroom. A GPU worker runs at
        # concurrency 1 or 2; a large pool would hold connections against the
        # hosted database's limit while doing nothing with them.
        pool_size=2,
        max_overflow=3,
        pool_recycle=1800,
        connect_args=_connect_args(resolved),
    )


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the process-wide engine, built on first use.

    Returns:
        The cached engine.
    """
    return build_engine()


@lru_cache(maxsize=1)
def get_sessionmaker() -> sessionmaker[Session]:
    """Return the process-wide session factory.

    Returns:
        The cached session factory.
    """
    return sessionmaker(get_engine(), expire_on_commit=False, autoflush=False)


@contextmanager
def task_session() -> Iterator[Session]:
    """Run one unit of work in a transaction.

    Yields:
        A :class:`~sqlalchemy.orm.Session` bound to a transaction, committed on
        clean exit and rolled back on any exception.
    """
    with get_sessionmaker()() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise


def dispose_engine() -> None:
    """Close every pooled connection.

    Called when a worker process shuts down, so the hosted database does not
    hold connections open against its own limit.
    """
    if get_engine.cache_info().currsize:
        get_engine().dispose()
