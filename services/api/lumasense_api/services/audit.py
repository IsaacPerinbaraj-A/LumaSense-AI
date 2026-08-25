"""Audit logging.

Two rules shape this file.

**An audit entry never contains the data it records access to.** Logging a
vault read must not itself write the child's name into a second table that has
none of the vault's protections. ``detail`` carries context — why, which
timepoint, how many rows — and never the payload.

**Writing the entry is part of the action, not a side effect of it.** The entry
is written in the same transaction as the change it describes, so a commit that
succeeds cannot leave the log missing an entry, and a rollback cannot leave the
log claiming something happened that did not.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from lumasense_api.db.models import AuditLogEntry
from lumasense_shared.generated.constants import AuditAction

#: Keys never allowed in an audit detail payload, whatever the caller passes.
#: The audit log is read by administrators investigating access; it must not
#: become a second, weaker copy of the identity vault.
FORBIDDEN_DETAIL_KEYS = frozenset(
    {
        "child_name",
        "guardian_name",
        "guardian_phone",
        "guardian_email",
        "address",
        "date_of_birth",
        "password",
        "new_password",
        "current_password",
        "access_token",
        "refresh_token",
        "token",
        "password_hash",
    }
)


def scrub(detail: dict[str, Any] | None) -> dict[str, Any]:
    """Strip anything that must never reach the audit log.

    Defence in depth: callers are expected to pass context only, and this makes
    a mistake there harmless rather than permanent.

    Args:
        detail: caller-supplied context.

    Returns:
        The payload with forbidden keys replaced by a redaction marker.
    """
    if not detail:
        return {}
    return {
        key: ("[redacted]" if key in FORBIDDEN_DETAIL_KEYS else value)
        for key, value in detail.items()
    }


async def record(
    session: AsyncSession,
    *,
    action: AuditAction,
    user_id: uuid.UUID | None,
    user_email: str,
    entity_type: str,
    entity_id: str | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
    detail: dict[str, Any] | None = None,
) -> AuditLogEntry:
    """Write one audit entry into the caller's transaction.

    Args:
        session: the session running the action being audited.
        action: what happened.
        user_id: who did it, or ``None`` for a failed sign-in with no known user.
        user_email: their address, denormalised so the log survives account
            deletion.
        entity_type: what kind of thing was acted on.
        entity_id: which one — a participant code, not a UUID, so the log is
            readable by a person.
        ip: caller address.
        user_agent: caller user agent.
        detail: context. Never the data itself; see :data:`FORBIDDEN_DETAIL_KEYS`.

    Returns:
        The entry, added to the session but not yet committed.
    """
    entry = AuditLogEntry(
        user_id=user_id,
        user_email=user_email,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        ip=ip,
        user_agent=(user_agent or None) and user_agent[:400],
        detail=scrub(detail),
    )
    session.add(entry)
    return entry
