"""Notifications, the audit log, and scheduled data retention.

The audit log is append-only by intent. No model here offers an update path, and
P12 revokes ``UPDATE`` and ``DELETE`` on the table at the database role level —
an audit trail an application can rewrite is not an audit trail.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lumasense_api.db.base import Base, JsonB, TimestampMixin, enum_column, fk, uuid_pk
from lumasense_shared import NotificationType
from lumasense_shared.generated.constants import AuditAction

if TYPE_CHECKING:
    from lumasense_api.db.models.participant import Participant
    from lumasense_api.db.models.user import User


class Notification(Base):
    """An in-app notification for one user."""

    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        fk("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    type: Mapped[NotificationType] = mapped_column(
        enum_column(NotificationType, length=32),
        nullable=False,
    )

    #: Message parameters, not a rendered sentence. The text is assembled from
    #: the translation catalogue at display time, so a notification created in
    #: English still reads in Tamil for a Tamil-speaking user.
    payload: Mapped[dict[str, str]] = mapped_column(JsonB, nullable=False, default=dict)

    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    )
    read_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    user: Mapped[User] = relationship()

    __table_args__ = (
        # Drives the unread count in the header, which is read on every page.
        sa.Index("ix_notifications_user_unread", "user_id", "read_at"),
    )


class AuditLogEntry(Base):
    """One recorded action. Append-only.

    ``user_email`` is denormalised on purpose: the log must stay readable after
    an account is deleted, and a foreign key alone would leave a dangling UUID
    where an investigator needs a name.
    """

    __tablename__ = "audit_log"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID | None] = mapped_column(fk("users.id", ondelete="SET NULL"))
    user_email: Mapped[str] = mapped_column(sa.String(320), nullable=False)

    action: Mapped[AuditAction] = mapped_column(enum_column(AuditAction, length=32), nullable=False)
    entity_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(sa.String(64))

    ip: Mapped[str | None] = mapped_column(sa.String(45))
    user_agent: Mapped[str | None] = mapped_column(sa.String(400))
    #: Context — never the data that was read. An audit entry recording a vault
    #: read must not itself contain the identifiers it is recording access to.
    detail: Mapped[dict[str, object]] = mapped_column(JsonB, nullable=False, default=dict)

    at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    )

    user: Mapped[User | None] = relationship()

    __table_args__ = (
        sa.Index("ix_audit_log_at", "at"),
        sa.Index("ix_audit_log_action_at", "action", "at"),
        sa.Index("ix_audit_log_entity", "entity_type", "entity_id"),
    )


class RetentionJob(TimestampMixin, Base):
    """A scheduled purge following consent withdrawal.

    A row created at withdrawal, executed later, and kept afterwards. The
    evidence that data was destroyed on time is itself something the ethics
    committee will ask to see, so the record outlives what it deleted.
    """

    __tablename__ = "retention_jobs"

    id: Mapped[uuid.UUID] = uuid_pk()
    participant_id: Mapped[uuid.UUID] = mapped_column(
        fk("participants.id", ondelete="CASCADE"),
        nullable=False,
    )

    scheduled_purge_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
    )
    executed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    executed_by_id: Mapped[uuid.UUID | None] = mapped_column(fk("users.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(sa.Text)

    participant: Mapped[Participant] = relationship()

    __table_args__ = (sa.Index("ix_retention_jobs_due", "scheduled_purge_at", "executed_at"),)
