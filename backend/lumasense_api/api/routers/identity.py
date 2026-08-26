"""The identity vault.

The most sensitive endpoint in the system, and the one with the narrowest
surface. Three protections, all of which must hold:

* **Administrator only.** Not SLPs, not researchers. A clinician works from the
  participant code; the vault exists for the small number of moments when
  someone must contact a family or reconcile a paper record.
* **Every read is audited**, in the same transaction as the read itself.
* **The audit entry records the access, never the data.** Logging a name into
  the audit table would create a second copy with none of the vault's
  protections.

There is no list endpoint, and no search. Fernet randomises its IV, so the
ciphertext is unsearchable by construction — but even if it were not, "show me
every child's name" is not an operation this system should be able to perform.
"""

from __future__ import annotations

import sqlalchemy as sa
from fastapi import APIRouter, Request

from lumasense_api.api.deps import AdminDep, SessionDep, client_ip
from lumasense_api.api.errors import ApiError
from lumasense_api.db.models import IdentityVault, Participant
from lumasense_api.schemas.participants import IdentityIn, IdentityRecord
from lumasense_api.services import audit
from lumasense_shared.generated.constants import AuditAction

router = APIRouter(prefix="/participants", tags=["identity"])


@router.get("/{code}/identity", response_model=IdentityRecord)
async def read_identity(
    code: str,
    actor: AdminDep,
    request: Request,
    session: SessionDep,
    reason: str | None = None,
) -> IdentityRecord:
    """Read a participant's identifiers.

    Args:
        code: the participant code.
        actor: the authenticated administrator.
        request: the incoming request.
        session: database session.
        reason: why the record is being opened. Recorded in the audit entry —
            an access log that cannot say *why* answers half the question an
            investigator has.

    Returns:
        The decrypted identifiers.

    Raises:
        ApiError: 404 if the participant or their vault row does not exist.
    """
    row = (
        await session.execute(
            sa.select(IdentityVault, Participant)
            .join(Participant, Participant.id == IdentityVault.participant_id)
            .where(Participant.participant_code == code.upper())
        )
    ).one_or_none()

    if row is None:
        raise ApiError(status_code=404, detail="participant_not_found")

    vault, participant = row

    await audit.record(
        session,
        action=AuditAction.IDENTITY_READ,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="participant",
        entity_id=participant.participant_code,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        # The reason for the access. Never the identifiers it returned.
        detail={"reason": (reason or "unspecified")[:200]},
    )

    return IdentityRecord(
        participant_code=participant.participant_code,
        child_name=vault.child_name,
        guardian_name=vault.guardian_name,
        guardian_phone=vault.guardian_phone,
        guardian_email=vault.guardian_email,
        date_of_birth=vault.date_of_birth,
        address=vault.address,
    )


@router.put("/{code}/identity", response_model=IdentityRecord)
async def update_identity(
    code: str,
    payload: IdentityIn,
    actor: AdminDep,
    request: Request,
    session: SessionDep,
) -> IdentityRecord:
    """Correct a participant's identifiers.

    A full replacement rather than a patch: a partially-updated identity record
    is worse than a wrong one, because nothing on screen shows which half is
    current.

    Args:
        code: the participant code.
        payload: the corrected identifiers.
        actor: the authenticated administrator.
        request: the incoming request.
        session: database session.

    Returns:
        The updated record.

    Raises:
        ApiError: 404 if the participant does not exist.
    """
    participant = (
        await session.execute(
            sa.select(Participant).where(Participant.participant_code == code.upper())
        )
    ).scalar_one_or_none()
    if participant is None:
        raise ApiError(status_code=404, detail="participant_not_found")

    vault = (
        await session.execute(
            sa.select(IdentityVault).where(IdentityVault.participant_id == participant.id)
        )
    ).scalar_one_or_none()
    if vault is None:
        vault = IdentityVault(participant_id=participant.id, child_name="", guardian_name="")
        session.add(vault)

    vault.child_name = payload.child_name
    vault.guardian_name = payload.guardian_name
    vault.guardian_phone = payload.guardian_phone
    vault.guardian_email = payload.guardian_email
    vault.date_of_birth = payload.date_of_birth.isoformat() if payload.date_of_birth else None
    vault.address = payload.address

    await audit.record(
        session,
        action=AuditAction.IDENTITY_WRITE,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="participant",
        entity_id=participant.participant_code,
        ip=client_ip(request),
        # Which fields changed, not what they changed to.
        detail={"fields": sorted(payload.model_dump(exclude_none=True))},
    )
    await session.flush()

    return IdentityRecord(
        participant_code=participant.participant_code,
        child_name=vault.child_name,
        guardian_name=vault.guardian_name,
        guardian_phone=vault.guardian_phone,
        guardian_email=vault.guardian_email,
        date_of_birth=vault.date_of_birth,
        address=vault.address,
    )
