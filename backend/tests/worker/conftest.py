"""Test configuration for the worker.

The environment is set **before** ``lumasense_api`` is imported anywhere: the
declarative metadata resolves its schema at import time and settings are cached
for the process, so configuring afterwards would be too late.

Every test here is laptop-safe. SQLite in memory, no broker, no bucket, no GPU,
no Celery — the stage logic under ``lumasense_worker/steps`` is plain Python over
a session, which is exactly why it was separated from the task wrappers.

Only the environment bootstrap and the shared fixtures live here. The builders
are in ``factories.py``: this file resolves to the same module name as the API's
conftest and so cannot be type-checked, and untyped fixtures are one thing,
untyped clinical builders quite another.
"""

from __future__ import annotations

import os
import pathlib
import tempfile

# Must precede any lumasense_api import. Assignments, not imports, so ruff's
# E402 is satisfied — but the ordering is load-bearing regardless.
os.environ.setdefault("LUMASENSE_MODE", "mock")
os.environ.setdefault("LUMASENSE_DATABASE_URL", "sqlite+aiosqlite://")
os.environ["LUMASENSE_DB_SCHEMA"] = ""
# Scratch space for the fetched-video context manager. Kept off the default
# container path so a test run never writes outside the temp directory.
os.environ.setdefault(
    "LUMASENSE_WORK_DIR",
    str(pathlib.Path(tempfile.gettempdir()) / "lumasense-worker-tests"),
)

from collections.abc import Iterator

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("LUMASENSE_IDENTITY_VAULT_KEY", Fernet.generate_key().decode("ascii"))

import lumasense_api.db.models  # noqa: F401  registers every table
from lumasense_api.db.base import Base
from lumasense_api.storage import get_storage


@pytest.fixture
def db() -> Iterator[Session]:
    """Yield a synchronous session against a fresh in-memory database.

    One connection is held for the fixture's lifetime: an in-memory SQLite
    database exists only as long as its connection does, so a pooled engine
    would hand out a second, empty database halfway through a test.

    Yields:
        A session bound to a database containing the full schema.
    """
    engine = create_engine(
        "sqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as session:
        yield session
    engine.dispose()


@pytest.fixture(autouse=True)
def _clean_storage() -> Iterator[None]:
    """Give each test an empty mock object store.

    The provider is cached for the process, so without this a key uploaded by
    one test would still be present in the next — and a download that should
    have failed would quietly succeed.
    """
    get_storage.cache_clear()
    yield
    get_storage.cache_clear()
