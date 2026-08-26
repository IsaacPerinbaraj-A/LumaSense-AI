"""Staff and guardian accounts.

Roles come from the shared spec, so a role the clinical model does not define
cannot be stored. Passwords are stored only as a hash; the column is named for
what it holds so that nothing reads as though a password were kept.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lumasense_api.db.base import Base, TimestampMixin, enum_column, fk, uuid_pk
from lumasense_shared import Role

if TYPE_CHECKING:
    from lumasense_api.db.models.participant import Participant


class User(TimestampMixin, Base):
    """A person who signs in: SLP, researcher, administrator, or parent."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = uuid_pk()

    #: Stored lowercase. Case-insensitive uniqueness is enforced by a functional
    #: index rather than by CITEXT, which is a PostgreSQL extension the hosted
    #: database may not have enabled.
    email: Mapped[str] = mapped_column(sa.String(320), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    role: Mapped[Role] = mapped_column(enum_column(Role), nullable=False)

    #: Argon2id (P3). Never a password, never reversible.
    password_hash: Mapped[str] = mapped_column(sa.String(255), nullable=False)

    #: Deactivation is a flag, not a delete: the audit log references this row
    #: and must stay readable after someone leaves the study team.
    active: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    guardian_links: Mapped[list[ParticipantGuardian]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        sa.Index("ix_users_email_lower", sa.text("lower(email)"), unique=True),
        sa.Index("ix_users_role_active", "role", "active"),
    )

    def __repr__(self) -> str:
        """Return a debug representation that never includes the hash."""
        return f"<User {self.email} role={self.role}>"


class ParticipantGuardian(TimestampMixin, Base):
    """Links a parent account to a child.

    A separate table rather than a column on either side: a guardian may have
    more than one child in the study, and a child may have more than one
    consenting guardian.
    """

    __tablename__ = "participant_guardians"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(fk("users.id", ondelete="CASCADE"), nullable=False)
    participant_id: Mapped[uuid.UUID] = mapped_column(
        fk("participants.id", ondelete="CASCADE"),
        nullable=False,
    )

    #: Free text rather than an enum: family structures vary, and the clinical
    #: spec deliberately does not enumerate them.
    relationship_to_child: Mapped[str | None] = mapped_column(sa.String(80))

    user: Mapped[User] = relationship(back_populates="guardian_links")
    participant: Mapped[Participant] = relationship(back_populates="guardian_links")

    __table_args__ = (sa.UniqueConstraint("user_id", "participant_id", name="uq_guardian_link"),)
