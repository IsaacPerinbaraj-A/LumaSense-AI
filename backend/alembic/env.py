"""Alembic environment.

Two things differ from the template.

**The URL comes from settings, not from ``alembic.ini``.** A connection string
containing a password must never sit in a committed file, and migrations use a
*different* connection from the application: session-level, because DDL takes
advisory locks that a transaction pooler does not preserve.

**The schema is created before the tables.** The application does not own
``public`` on a hosted database, and ``CREATE TABLE lumasense.users`` fails
against a schema that does not exist yet.
"""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from alembic import context
from lumasense_api.db.base import Base
from lumasense_api.settings import get_settings

# Importing the models registers every table on Base.metadata. Without this,
# autogenerate compares against an empty schema and cheerfully drops everything.
import lumasense_api.db.models  # noqa: F401  isort:skip

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata
SETTINGS = get_settings()
SCHEMA = SETTINGS.db_schema


def _include_object(
    obj: sa.schema.SchemaItem,
    name: str | None,
    type_: str,
    reflected: bool,
    compare_to: sa.schema.SchemaItem | None,
) -> bool:
    """Keep autogenerate to this application's own schema.

    A hosted database carries the provider's internal schemas. Without this,
    autogenerate proposes dropping tables the application does not own.

    Args:
        obj: the schema object being considered.
        name: its name.
        type_: what kind of object it is.
        reflected: whether it came from the database rather than the metadata.
        compare_to: the object it is being compared against.

    Returns:
        True to include the object in the comparison.
    """
    del name, reflected, compare_to
    if type_ == "table":
        return getattr(obj, "schema", None) == SCHEMA
    return True


def run_migrations_offline() -> None:
    """Emit SQL without connecting, for review or for a DBA to apply."""
    context.configure(
        url=SETTINGS.migration_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_schemas=True,
        include_object=_include_object,
        version_table_schema=SCHEMA,
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def _do_run_migrations(connection: sa.Connection) -> None:
    """Run migrations on an established connection.

    Args:
        connection: a synchronous connection, supplied by ``run_sync``.
    """
    if SCHEMA and connection.dialect.name == "postgresql":
        connection.execute(sa.schema.CreateSchema(SCHEMA, if_not_exists=True))
        connection.commit()

    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        include_schemas=True,
        include_object=_include_object,
        version_table_schema=SCHEMA,
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def _run_async_migrations() -> None:
    """Connect with the migration URL and run the migrations."""
    connect_args: dict[str, object] = {}
    if not SETTINGS.is_sqlite:
        connect_args["statement_cache_size"] = 0
        if not SETTINGS.is_local_database:
            connect_args["ssl"] = SETTINGS.ssl_mode

    engine: AsyncEngine = create_async_engine(
        SETTINGS.migration_url,
        poolclass=sa.pool.NullPool,
        connect_args=connect_args,
    )
    async with engine.connect() as connection:
        await connection.run_sync(_do_run_migrations)
    await engine.dispose()


def run_migrations_online() -> None:
    """Connect to the database and run the migrations."""
    asyncio.run(_run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
