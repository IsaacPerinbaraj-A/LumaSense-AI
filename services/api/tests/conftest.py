"""Test configuration for the API service.

The environment is set **before** ``lumasense_api`` is imported anywhere. The
declarative metadata resolves its schema at import time, and settings are cached
for the process, so configuring afterwards would be too late.

Every test here is laptop-safe: SQLite in memory, no network, no Docker, no GPU.
"""

from __future__ import annotations

import os

# Must precede any lumasense_api import. Ruff's E402 is satisfied because these
# are assignments, not imports, but the ordering is load-bearing regardless.
os.environ.setdefault("LUMASENSE_MODE", "mock")
os.environ.setdefault("LUMASENSE_DATABASE_URL", "sqlite+aiosqlite://")
# SQLite has no schemas. Empty means "do not qualify", which is exactly what the
# production configuration disables by naming a schema.
os.environ["LUMASENSE_DB_SCHEMA"] = ""

from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from cryptography.fernet import Fernet
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

os.environ.setdefault("LUMASENSE_IDENTITY_VAULT_KEY", Fernet.generate_key().decode("ascii"))

import lumasense_api.db.models  # noqa: F401  registers every table
from lumasense_api.db.base import Base
from lumasense_api.db.crypto import _cipher


@pytest.fixture(scope="session", autouse=True)
def _reset_cipher_cache() -> None:
    """Drop any cipher cached before the test key was set."""
    _cipher.cache_clear()


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    """Yield a session against a fresh in-memory database.

    A single connection is held for the fixture's lifetime — an in-memory SQLite
    database exists only as long as its connection does, so a pooled engine
    would hand out a second, empty database halfway through a test.

    Yields:
        A session bound to a database containing the full schema.
    """
    engine = create_async_engine("sqlite+aiosqlite://", poolclass=None)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db_session:
        yield db_session

    await engine.dispose()
