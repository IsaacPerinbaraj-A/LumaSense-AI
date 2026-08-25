"""Connection-string handling.

Every case here is one that has cost someone an afternoon: a URL pasted from a
hosting dashboard that asyncpg refuses, an ``sslmode`` parameter the driver does
not accept, or a migration URL silently falling back to the pooled one.
"""

from __future__ import annotations

import pytest

from lumasense_api.settings import (
    DEFAULT_SSL_MODE,
    ConfigError,
    Settings,
    normalise_database_url,
)

pytestmark = pytest.mark.laptop_safe

DASHBOARD_URL = (
    "postgresql://postgres.abcdefgh:secret@aws-0-ap-south-1.pooler.supabase.com:6543/postgres"
)


def test_bare_scheme_is_rewritten_for_asyncpg() -> None:
    url, _ = normalise_database_url(DASHBOARD_URL)
    assert url.startswith("postgresql+asyncpg://")


def test_sslmode_is_lifted_out_of_the_query() -> None:
    # asyncpg raises on `sslmode` as a URL parameter; it belongs in connect args.
    url, ssl_mode = normalise_database_url(f"{DASHBOARD_URL}?sslmode=require")
    assert "sslmode" not in url
    assert ssl_mode == "require"


def test_other_query_parameters_survive() -> None:
    url, _ = normalise_database_url(f"{DASHBOARD_URL}?application_name=lumasense")
    assert "application_name=lumasense" in url


def test_credentials_and_port_are_preserved() -> None:
    url, _ = normalise_database_url(DASHBOARD_URL)
    assert "postgres.abcdefgh:secret@" in url
    assert ":6543/postgres" in url


def test_sqlite_passes_through_untouched() -> None:
    url, ssl_mode = normalise_database_url("sqlite+aiosqlite:///demo.db")
    assert url == "sqlite+aiosqlite:///demo.db"
    assert ssl_mode is None


def test_a_non_database_url_is_rejected() -> None:
    with pytest.raises(ConfigError, match="postgresql"):
        normalise_database_url("https://example.com/db")


def test_tls_is_required_by_default() -> None:
    # The hosted database is reached across the public internet. A URL that
    # names no TLS preference must not silently connect in the clear.
    settings = Settings(database_url=DASHBOARD_URL)
    assert settings.ssl_mode == DEFAULT_SSL_MODE == "require"


def test_migration_url_falls_back_to_the_runtime_url() -> None:
    # A self-hosted server genuinely needs only one connection string.
    settings = Settings(database_url=DASHBOARD_URL, database_migration_url="")
    assert settings.migration_url == settings.runtime_url


def test_migration_url_is_used_when_given() -> None:
    direct = DASHBOARD_URL.replace(":6543", ":5432")
    settings = Settings(database_url=DASHBOARD_URL, database_migration_url=direct)
    assert ":5432" in settings.migration_url
    assert ":6543" in settings.runtime_url


def test_missing_database_url_fails_loudly() -> None:
    settings = Settings(database_url="")
    with pytest.raises(ConfigError, match="LUMASENSE_DATABASE_URL"):
        _ = settings.runtime_url


def test_blank_schema_means_no_qualification() -> None:
    assert Settings(db_schema="").db_schema is None
    assert Settings(db_schema="   ").db_schema is None


def test_named_schema_is_kept() -> None:
    # Not `public`: a hosted provider may expose that one over HTTP.
    assert Settings(db_schema="lumasense").db_schema == "lumasense"


def test_localhost_is_recognised_as_local() -> None:
    local = Settings(database_url="postgresql://u:p@localhost:5432/db")
    assert local.is_local_database
    assert not Settings(database_url=DASHBOARD_URL).is_local_database


def test_a_postgresql_engine_actually_builds() -> None:
    # Regression: the SQLite tests never construct a PostgreSQL engine, so a
    # bad keyword argument or a missing import in that branch reached a live
    # database before anything caught it. create_async_engine does not connect,
    # so this stays laptop-safe while covering the branch that deploys.
    from lumasense_api.db.session import build_engine

    engine = build_engine(Settings(database_url=DASHBOARD_URL))
    assert engine.dialect.name == "postgresql"
    assert engine.dialect.driver == "asyncpg"


def test_the_pooler_workarounds_are_actually_passed() -> None:
    # A transaction pooler multiplexes clients onto one backend, so both
    # prepared-statement caches must be off and statement names must be unique.
    # Each of these has its own failure mode, all of them intermittent.
    from lumasense_api.db.session import _connect_args

    args = _connect_args(Settings(database_url=DASHBOARD_URL))
    assert args["statement_cache_size"] == 0
    assert args["prepared_statement_cache_size"] == 0
    assert args["prepared_statement_name_func"]() != args["prepared_statement_name_func"]()
    assert args["ssl"] == "require"
