"""Participants: list, detail, enrol, withdraw, consent.

Participants are addressed by their **code**, not their UUID. The code is what
appears on paper records and what a clinician says out loud; a URL carrying a
UUID would be unusable in the room where this system is actually used.

Nothing here returns an identifier. Names live in the identity vault, behind an
administrator role and an audit entry — see ``identity.py``.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from lumasense_api.api.deps import ClinicalDep, ClinicianDep, SessionDep, client_ip
from lumasense_api.api.errors import ApiError
from lumasense_api.db.models import (
    ClinicalBaseline,
    Consent,
    FollowUp,
    IdentityVault,
    Participant,
    RecordingSession,
    RetentionJob,
    Video,
)
from lumasense_api.schemas.common import PageParams, Paginated
from lumasense_api.schemas.participants import (
    CapabilityFlags,
    ConsentIn,
    ConsentRecord,
    ConsentWithdrawal,
    ParticipantCreate,
    ParticipantDetail,
    ParticipantSummary,
    WithdrawalRequest,
)
from lumasense_api.schemas.participants import (
    ClinicalBaseline as BaselineSchema,
)
from lumasense_api.services import audit
from lumasense_api.settings import get_settings
from lumasense_shared import ParticipantGroup, ParticipantStatus, Timepoint
from lumasense_shared.generated.constants import AuditAction, CurrentCommunicationMode

router = APIRouter(prefix="/participants", tags=["participants"])

#: Video statuses that mean "waiting for a human or a machine to look at it".
_AWAITING_QC = ("uploaded", "qc_pending")


async def _load(session: AsyncSession, code: str) -> Participant:
    """Load a participant by code, with the relationships the responses need.

    Args:
        session: database session.
        code: the participant code.

    Returns:
        The participant.

    Raises:
        ApiError: 404 if no participant has that code.
    """
    participant = (
        await session.execute(
            sa.select(Participant)
            .where(Participant.participant_code == code.upper())
            .options(
                selectinload(Participant.baseline).selectinload(ClinicalBaseline.assessed_by),
                selectinload(Participant.consents),
                selectinload(Participant.follow_ups),
            )
        )
    ).scalar_one_or_none()
    if participant is None:
        raise ApiError(status_code=404, detail="participant_not_found")
    return participant


def _latest_consent(participant: Participant) -> Consent | None:
    """Return the most recent consent record.

    Args:
        participant: the participant.

    Returns:
        The latest consent, or ``None`` if there is none.
    """
    if not participant.consents:
        return None
    return max(participant.consents, key=lambda consent: consent.given_at)


async def _summarise(session: AsyncSession, participant: Participant) -> ParticipantSummary:
    """Build the list/dashboard view of a participant.

    Args:
        session: database session, for the aggregate counts.
        participant: the participant.

    Returns:
        The summary.
    """
    counts = (
        await session.execute(
            sa.select(
                # `size_bytes is not null` as well as the status: a reserved
                # slot is written UPLOADED before any bytes arrive, so status
                # alone counts a recording that may never be made. Matches the
                # dashboard in followups.py and the progress count in parent.py.
                sa.func.count(
                    sa.case(
                        (
                            sa.and_(Video.status.in_(_AWAITING_QC), Video.size_bytes.is_not(None)),
                            1,
                        )
                    )
                ),
                sa.func.count(sa.case((Video.rerecord_requested.is_(True), 1))),
                sa.func.max(RecordingSession.session_date),
            )
            .select_from(RecordingSession)
            .outerjoin(Video, Video.session_id == RecordingSession.id)
            .where(RecordingSession.participant_id == participant.id)
        )
    ).one()
    awaiting_qc, rerecord, last_session = counts

    today = datetime.now(UTC).date()
    pending = [f for f in participant.follow_ups if f.completed_at is None]
    next_due = min(pending, key=lambda f: f.due_on) if pending else None

    consent = _latest_consent(participant)
    return ParticipantSummary(
        id=str(participant.id),
        participant_code=participant.participant_code,
        group=participant.group,
        status=participant.status,
        dob_month_year=participant.dob_month_year,
        consent_given=consent is not None and consent.withdrawn_at is None,
        baseline_complete=participant.baseline is not None,
        followup_due=Timepoint(next_due.timepoint) if next_due else None,
        followup_overdue=bool(next_due and next_due.due_on < today),
        last_session_at=(
            datetime.combine(last_session, datetime.min.time(), tzinfo=UTC)
            if last_session
            else None
        ),
        videos_awaiting_qc=int(awaiting_qc or 0),
        rerecord_requested=int(rerecord or 0),
    )


@router.get("", response_model=Paginated[ParticipantSummary])
async def list_participants(
    actor: ClinicalDep,
    session: SessionDep,
    page: Annotated[PageParams, Depends()],
    search: Annotated[str | None, Query(max_length=64)] = None,
    group: ParticipantGroup | None = None,
    participant_status: Annotated[ParticipantStatus | None, Query(alias="status")] = None,
    followup_due: bool = False,
) -> Paginated[ParticipantSummary]:
    """List participants, filtered and paginated.

    Args:
        actor: the authenticated caller.
        session: database session.
        page: pagination parameters.
        search: substring match on the participant code. Deliberately **not** a
            name search — names are encrypted and unsearchable by design.
        group: restrict to one diagnostic group.
        participant_status: restrict to active or withdrawn.
        followup_due: only participants with an outstanding follow-up.

    Returns:
        One page of summaries.
    """
    del actor

    query = sa.select(Participant)
    if search:
        query = query.where(Participant.participant_code.ilike(f"%{search.upper()}%"))
    if group is not None:
        query = query.where(Participant.group == group)
    if participant_status is not None:
        query = query.where(Participant.status == participant_status)
    if followup_due:
        query = query.where(
            sa.exists().where(
                FollowUp.participant_id == Participant.id,
                FollowUp.completed_at.is_(None),
            )
        )

    total = (
        await session.execute(sa.select(sa.func.count()).select_from(query.subquery()))
    ).scalar_one()

    rows = (
        (
            await session.execute(
                query.order_by(Participant.participant_code)
                .offset(page.offset)
                .limit(page.page_size)
                .options(
                    selectinload(Participant.baseline),
                    selectinload(Participant.consents),
                    selectinload(Participant.follow_ups),
                )
            )
        )
        .scalars()
        .all()
    )

    return Paginated[ParticipantSummary](
        items=[await _summarise(session, row) for row in rows],
        total=int(total),
        page=page.page,
        page_size=page.page_size,
    )


@router.get("/{code}", response_model=ParticipantDetail)
async def get_participant(
    code: str,
    actor: ClinicalDep,
    session: SessionDep,
) -> ParticipantDetail:
    """Return one participant's record.

    Args:
        code: the participant code.
        actor: the authenticated caller.
        session: database session.

    Returns:
        The participant, their baseline, and their consent.
    """
    del actor
    participant = await _load(session, code)
    baseline = participant.baseline
    consent = _latest_consent(participant)

    return ParticipantDetail(
        participant=await _summarise(session, participant),
        baseline=(
            BaselineSchema(
                age_months=baseline.age_months,
                diagnosis_group=baseline.diagnosis_group,
                developmental_level=baseline.developmental_level,
                motor_status=baseline.motor_status,
                upper_limb_functional_status=baseline.upper_limb_functional_status,
                hearing_status=baseline.hearing_status,
                vision_status=baseline.vision_status,
                current_communication_mode=[
                    CurrentCommunicationMode(mode) for mode in baseline.current_communication_mode
                ],
                aac_use_access=baseline.aac_use_access,
                capability_flags=CapabilityFlags(**baseline.capability_flags()),
                assessed_by=baseline.assessed_by.name if baseline.assessed_by else None,
                assessed_at=baseline.assessed_at,
            )
            if baseline is not None
            else None
        ),
        consent=(
            ConsentRecord(
                consent_version=consent.consent_version,
                given_by=consent.given_by,
                given_at=consent.given_at,
                withdrawn_at=consent.withdrawn_at,
                withdrawal_reason=consent.withdrawal_reason,
            )
            if consent is not None
            else None
        ),
    )


@router.post("", response_model=ParticipantDetail, status_code=status.HTTP_201_CREATED)
async def create_participant(
    payload: ParticipantCreate,
    actor: ClinicianDep,
    request: Request,
    session: SessionDep,
) -> ParticipantDetail:
    """Enrol a participant.

    Identity and consent are written in the same transaction as the participant
    row. A participant that exists without recorded consent is not a partial
    enrolment — it is a data-protection incident, so the schema never holds one
    even briefly.

    Args:
        payload: the enrolment.
        actor: the authenticated clinician.
        request: the incoming request, for the audit entry.
        session: database session.

    Returns:
        The created participant.

    Raises:
        ApiError: 409 if the code is already in use.
    """
    participant = Participant(
        id=uuid.uuid4(),
        participant_code=payload.participant_code,
        group=payload.group,
        status=ParticipantStatus.ACTIVE,
        dob_month_year=payload.dob_month_year,
        enrolled_on=payload.enrolled_on or date.today(),  # noqa: DTZ011
    )
    participant.identity = IdentityVault(
        child_name=payload.identity.child_name,
        guardian_name=payload.identity.guardian_name,
        guardian_phone=payload.identity.guardian_phone,
        guardian_email=payload.identity.guardian_email,
        date_of_birth=(
            payload.identity.date_of_birth.isoformat() if payload.identity.date_of_birth else None
        ),
        address=payload.identity.address,
    )
    participant.consents = [
        Consent(
            consent_version=payload.consent.consent_version,
            given_by=payload.consent.given_by,
            given_at=payload.consent.given_at or datetime.now(UTC),
        )
    ]
    if payload.baseline is not None:
        participant.baseline = ClinicalBaseline(
            age_months=payload.baseline.age_months,
            diagnosis_group=payload.group,
            developmental_level=payload.baseline.developmental_level,
            motor_status=payload.baseline.motor_status,
            upper_limb_functional_status=payload.baseline.upper_limb_functional_status,
            hearing_status=payload.baseline.hearing_status,
            vision_status=payload.baseline.vision_status,
            current_communication_mode=[
                mode.value for mode in payload.baseline.current_communication_mode
            ],
            aac_use_access=payload.baseline.aac_use_access,
            assessed_by_id=actor.id,
            assessed_at=datetime.now(UTC),
            **payload.baseline.capability_flags.model_dump(),
        )

    session.add(participant)

    await audit.record(
        session,
        action=AuditAction.CONSENT_GIVE,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="participant",
        entity_id=participant.participant_code,
        ip=client_ip(request),
        # Context only — never the identifiers just written.
        detail={"group": payload.group.value, "consent_version": payload.consent.consent_version},
    )

    try:
        await session.flush()
    except IntegrityError as error:
        raise ApiError(status_code=409, detail="participant_code_taken") from error

    await session.refresh(participant)
    return await get_participant(participant.participant_code, actor, session)


@router.post("/{code}/withdraw", response_model=ParticipantDetail)
async def withdraw_participant(
    code: str,
    payload: WithdrawalRequest,
    actor: ClinicianDep,
    request: Request,
    session: SessionDep,
) -> ParticipantDetail:
    """Withdraw a participant from the study.

    Withdrawal is not a delete. The clinical record stays until the retention
    period elapses, and a purge job is scheduled to destroy the recordings at
    that point — the evidence that data *was* destroyed on time is itself
    something the ethics committee will ask to see.

    Args:
        code: the participant code.
        payload: the reason for withdrawal.
        actor: the authenticated clinician.
        request: the incoming request.
        session: database session.

    Returns:
        The updated participant.

    Raises:
        ApiError: 409 if they are already withdrawn.
    """
    participant = await _load(session, code)
    if participant.status is ParticipantStatus.WITHDRAWN:
        raise ApiError(status_code=409, detail="already_withdrawn")

    now = datetime.now(UTC)
    participant.status = ParticipantStatus.WITHDRAWN
    participant.withdrawn_at = now

    consent = _latest_consent(participant)
    if consent is not None and consent.withdrawn_at is None:
        consent.withdrawn_at = now
        consent.withdrawal_reason = payload.reason

    session.add(
        RetentionJob(
            participant_id=participant.id,
            scheduled_purge_at=now + timedelta(days=get_settings().retention_days),
            note="Scheduled automatically on consent withdrawal",
        )
    )

    await audit.record(
        session,
        action=AuditAction.PARTICIPANT_WITHDRAW,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="participant",
        entity_id=participant.participant_code,
        ip=client_ip(request),
        detail={"retention_days": get_settings().retention_days},
    )

    await session.flush()
    return await get_participant(code, actor, session)


@router.post("/{code}/consent", response_model=ConsentRecord, status_code=status.HTTP_201_CREATED)
async def record_consent(
    code: str,
    payload: ConsentIn,
    actor: ClinicianDep,
    request: Request,
    session: SessionDep,
) -> ConsentRecord:
    """Record a new consent — a re-consent at a new protocol version.

    A new row rather than an edit. Which version a family agreed to, and when,
    is a fact about the past that a later version must not overwrite.

    Args:
        code: the participant code.
        payload: the consent being recorded.
        actor: the authenticated clinician.
        request: the incoming request.
        session: database session.

    Returns:
        The recorded consent.
    """
    participant = await _load(session, code)
    consent = Consent(
        participant_id=participant.id,
        consent_version=payload.consent_version,
        given_by=payload.given_by,
        given_at=payload.given_at or datetime.now(UTC),
    )
    session.add(consent)

    await audit.record(
        session,
        action=AuditAction.CONSENT_GIVE,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="participant",
        entity_id=participant.participant_code,
        ip=client_ip(request),
        detail={"consent_version": payload.consent_version},
    )
    await session.flush()

    return ConsentRecord(
        consent_version=consent.consent_version,
        given_by=consent.given_by,
        given_at=consent.given_at,
        withdrawn_at=None,
        withdrawal_reason=None,
    )


@router.post("/{code}/consent/withdraw", response_model=ConsentRecord)
async def withdraw_consent(
    code: str,
    payload: ConsentWithdrawal,
    actor: ClinicianDep,
    request: Request,
    session: SessionDep,
) -> ConsentRecord:
    """Withdraw consent without withdrawing the participant.

    Args:
        code: the participant code.
        payload: the reason.
        actor: the authenticated clinician.
        request: the incoming request.
        session: database session.

    Returns:
        The updated consent record.

    Raises:
        ApiError: 404 if there is no consent to withdraw, 409 if it is already
            withdrawn.
    """
    participant = await _load(session, code)
    consent = _latest_consent(participant)
    if consent is None:
        raise ApiError(status_code=404, detail="consent_not_found")
    if consent.withdrawn_at is not None:
        raise ApiError(status_code=409, detail="consent_already_withdrawn")

    consent.withdrawn_at = datetime.now(UTC)
    consent.withdrawal_reason = payload.reason

    await audit.record(
        session,
        action=AuditAction.CONSENT_WITHDRAW,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="participant",
        entity_id=participant.participant_code,
        ip=client_ip(request),
        detail={"consent_version": consent.consent_version},
    )
    await session.flush()

    return ConsentRecord(
        consent_version=consent.consent_version,
        given_by=consent.given_by,
        given_at=consent.given_at,
        withdrawn_at=consent.withdrawn_at,
        withdrawal_reason=consent.withdrawal_reason,
    )
