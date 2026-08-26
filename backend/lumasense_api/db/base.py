"""Declarative base, naming conventions and portable column types.

Two constraints shape everything here.

**Migrations must be reproducible.** Alembic names a constraint after whatever
the database happened to call it, so an unnamed constraint gets an
auto-generated name that differs between servers and makes a later downgrade
undroppable. The naming convention below fixes every name up front.

**The same models must run on PostgreSQL and on SQLite.** PostgreSQL is the
deployment target; SQLite in memory is what the 8 GB laptop can run a unit test
against. Column types are therefore chosen for portability, with a PostgreSQL
variant where it buys something real.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum, StrEnum
from typing import Any, TypeVar

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from lumasense_api.settings import get_settings

#: Deterministic constraint names, so a migration written on one machine applies
#: and reverses identically on another.
NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def resolve_schema() -> str | None:
    """Return the schema the application's tables live in.

    Deliberately not ``public``: a hosted PostgreSQL provider may expose that
    schema through an automatic REST API, which would put clinical tables on the
    open internet by configuration rather than by mistake.

    Returns:
        The schema name, or ``None`` when schema qualification is disabled —
        which is what SQLite needs, since it has no schemas.
    """
    return get_settings().db_schema


metadata = sa.MetaData(naming_convention=NAMING_CONVENTION, schema=resolve_schema())


class Base(DeclarativeBase):
    """Declarative base for every LumaSense table."""

    metadata = metadata


# --- portable column types ---------------------------------------------------

#: JSON payloads. ``JSONB`` on PostgreSQL (indexable, binary, no key reordering
#: surprises); plain JSON on SQLite, which has no ``JSONB``.
JsonB = postgresql.JSONB().with_variant(sa.JSON(), "sqlite")

#: Timezone-aware timestamp. Naive datetimes are rejected project-wide by ruff's
#: DTZ rules; the column type matches that so the database cannot store one
#: either. Clinical timestamps crossing a timezone boundary silently would be a
#: real source of wrong follow-up dates.
Timestamp = sa.DateTime(timezone=True)

_EnumT = TypeVar("_EnumT", bound=Enum)


def enum_column(enum_type: type[StrEnum], *, length: int = 48) -> sa.Enum:
    """Build a column type storing a :class:`~enum.StrEnum` by **value**.

    Two deliberate choices:

    ``native_enum=False`` stores a ``VARCHAR`` with a ``CHECK`` constraint rather
    than a PostgreSQL ``ENUM`` type. The database still rejects an unknown value,
    but adding one later is an ordinary migration instead of ``ALTER TYPE``,
    which cannot run inside a transaction. The clinical vocabularies come from a
    versioned spec and will gain entries.

    ``values_callable`` stores ``"requesting"``, not ``"REQUESTING"``. SQLAlchemy
    defaults to the member *name*; the spec's canonical strings are the *values*,
    and every other language binding in this repo uses them.

    Args:
        enum_type: the ``StrEnum`` to persist.
        length: column width. Fixed rather than inferred so that adding a longer
            member later shows up as an explicit migration.

    Returns:
        A configured :class:`sqlalchemy.Enum`.
    """
    return sa.Enum(
        enum_type,
        native_enum=False,
        # SQLAlchemy has defaulted this to False since 1.4, which turns a
        # non-native Enum into a bare VARCHAR that validates nothing. The point
        # of the column is that the database rejects a value the clinical spec
        # does not define, so it is set explicitly.
        create_constraint=True,
        length=length,
        values_callable=lambda enum: [member.value for member in enum],
        validate_strings=True,
        name=enum_type.__name__.lower(),
    )


def uuid_pk() -> Mapped[uuid.UUID]:
    """Return a client-generated UUID primary key.

    Generated in Python rather than by the database so that a row's identity is
    known before it is flushed. The pipeline builds object graphs — session,
    videos, jobs — and needs to reference them before any of it is written.

    Returns:
        The configured mapped column.
    """
    return mapped_column(sa.Uuid, primary_key=True, default=uuid.uuid4)


def fk(target: str, **kwargs: Any) -> sa.ForeignKey:
    """Build a schema-aware foreign key.

    Args:
        target: ``table.column``, unqualified.
        **kwargs: passed through to :class:`sqlalchemy.ForeignKey`.

    Returns:
        A foreign key qualified with the configured schema, if there is one.
    """
    schema = metadata.schema
    return sa.ForeignKey(f"{schema}.{target}" if schema else target, **kwargs)


# --- mixins ------------------------------------------------------------------


class TimestampMixin:
    """Creation and update timestamps, maintained by the database."""

    created_at: Mapped[datetime] = mapped_column(
        Timestamp,
        nullable=False,
        server_default=sa.func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        Timestamp,
        nullable=False,
        server_default=sa.func.now(),
        onupdate=sa.func.now(),
    )
