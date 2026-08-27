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
# No dotenv, ever. Settings otherwise reads backend/.env for anything the
# process environment leaves unset, so a developer with LUMASENSE_QUEUE_MODE or
# LUMASENSE_STORAGE_MODE configured locally ran a different suite from CI — and
# the tests that exist to prove an unconfigured process reaches for nothing were
# the ones it broke.
os.environ["LUMASENSE_ENV_FILE"] = ""
os.environ.setdefault("LUMASENSE_MODE", "mock")
os.environ.setdefault("LUMASENSE_DATABASE_URL", "sqlite+aiosqlite://")
# SQLite has no schemas. Empty means "do not qualify", which is exactly what the
# production configuration disables by naming a schema.
os.environ["LUMASENSE_DB_SCHEMA"] = ""

import secrets
from collections.abc import AsyncIterator
from typing import Any

import pytest
import pytest_asyncio
from cryptography.fernet import Fernet
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

os.environ.setdefault("LUMASENSE_IDENTITY_VAULT_KEY", Fernet.generate_key().decode("ascii"))
# The routes resolve their provider from the process-global settings, not from
# the Settings handed to create_app below — so a secret passed there reaches the
# application and not the dependency that mints and verifies tokens. Until the
# dotenv leak was closed this went unnoticed: the suite was quietly signing with
# whatever LUMASENSE_JWT_SECRET a developer had in backend/.env, and on a machine
# without one every authenticated route answered 500 auth_not_configured.
os.environ.setdefault("LUMASENSE_JWT_SECRET", secrets.token_urlsafe(48))

import lumasense_api.db.models  # noqa: F401  registers every table
from lumasense_api.api.deps import get_db
from lumasense_api.db.base import Base
from lumasense_api.db.crypto import _cipher
from lumasense_api.main import API_PREFIX, create_app
from lumasense_api.settings import Settings
from scripts.seed_demo_data import DEMO_PASSWORD, seed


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
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db_session:
        yield db_session

    await engine.dispose()


# --- HTTP layer ---------------------------------------------------------------
@pytest_asyncio.fixture
async def api_session_factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """Build a seeded in-memory database and hand back its session factory.

    A single connection is held for the fixture's lifetime: an in-memory SQLite
    database exists only as long as its connection does, so a pooled engine
    would hand the app a second, empty database.

    Yields:
        A session factory bound to the seeded database.
    """
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        await seed(session)
        await session.commit()

    yield factory
    await engine.dispose()


@pytest_asyncio.fixture
async def client(
    api_session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncClient]:
    """Yield a client bound to the application, with the test database injected.

    Args:
        api_session_factory: the seeded database's session factory.

    Yields:
        A client whose base URL already includes the API prefix, so tests read
        as the paths they exercise rather than as string concatenation.
    """
    app = create_app(
        Settings(
            database_url="sqlite+aiosqlite://",
            db_schema="",
            jwt_secret=SecretStr(secrets.token_urlsafe(48)),
            identity_vault_key=None,
        )
    )

    async def override_db() -> AsyncIterator[AsyncSession]:
        """Yield a session on the test database, committing on success."""
        async with api_session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url=f"http://testserver{API_PREFIX}") as ac:
        yield ac


async def _token(client: AsyncClient, email: str) -> str:
    """Sign in and return an access token.

    Args:
        client: the test client.
        email: the account to sign in as.

    Returns:
        The access token.
    """
    response = await client.post("/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert response.status_code == 200, response.text
    return str(response.json()["access_token"])


@pytest_asyncio.fixture
async def slp_token(client: AsyncClient) -> str:
    """An access token for a speech-language pathologist."""
    return await _token(client, "slp1@niepmd.example")


@pytest_asyncio.fixture
async def admin_token(client: AsyncClient) -> str:
    """An access token for an administrator."""
    return await _token(client, "admin@niepmd.example")


@pytest_asyncio.fixture
async def researcher_token(client: AsyncClient) -> str:
    """An access token for a researcher."""
    return await _token(client, "researcher@niepmd.example")


@pytest_asyncio.fixture
async def parent_token(client: AsyncClient) -> str:
    """An access token for a parent."""
    return await _token(client, "parent1@example.com")


@pytest_asyncio.fixture
async def deactivated_email(client: AsyncClient, admin_token: str) -> str:
    """Create an account and deactivate it.

    Args:
        client: the test client.
        admin_token: an administrator's token.

    Returns:
        The address of the now-inactive account.
    """
    email = "former.staff@niepmd.example"
    created = await client.post(
        "/admin/users",
        json={
            "email": email,
            "name": "Former Staff",
            "role": "slp",
            "password": DEMO_PASSWORD,
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert created.status_code == 201, created.text
    await client.patch(
        f"/admin/users/{created.json()['id']}",
        json={"active": False},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    return email


@pytest_asyncio.fixture
def enrolment_payload() -> dict[str, Any]:
    """A complete, valid enrolment body.

    Returns:
        The payload, fresh each time so a test may mutate it.
    """
    return {
        "participant_code": "MUL-0500",
        "group": "g2",
        "dob_month_year": "2021-03",
        "identity": {
            "child_name": "Test Child",
            "guardian_name": "Test Guardian",
            "guardian_phone": "+91 9990000500",
        },
        "consent": {
            "consent_version": "niepmd-2026.1",
            "given_by": "Test Guardian",
        },
        "baseline": {
            "age_months": 52,
            "developmental_level": "moderate",
            "motor_status": "independent",
            "upper_limb_functional_status": "functional_both_hands",
            "hearing_status": "adequate",
            "vision_status": "adequate",
            "current_communication_mode": ["gestures", "vocalization"],
            "aac_use_access": "none",
            "capability_flags": {
                "pointing_possible": True,
                "reaching_possible": True,
                "upper_limb_restricted": False,
                "vision_adequate": True,
                "hearing_adequate": True,
                "uses_aac": False,
            },
        },
    }
