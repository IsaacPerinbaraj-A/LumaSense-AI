"""Follow-ups, notifications and the dashboard."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request, status

from lumasense_api.api.deps import (
    ClinicalDep,
    ClinicianDep,
    CurrentActorDep,
    SessionDep,
    client_ip,
)
from lumasense_api.api.errors import ApiError
from lumasense_api.db.models import (
    FollowUp,
    Notification,
    Participant,
    RecordingSession,
    Video,
)
from lumasense_api.schemas.clinical import (
    DashboardSummary,
    FollowUpCompletion,
    FollowUpEntry,
    NotificationItem,
)
from lumasense_api.schemas.common import PageParams, Paginated
from lumasense_api.services import audit
from lumasense_api.services.followups import (
    FollowUpStatus,
    baseline_anchor,
    ensure_schedule,
    today_utc,
)
from lumasense_shared import NotificationType, ParticipantGroup, ParticipantStatus, Timepoint
from lumasense_shared.generated.constants import AuditAction, VideoStatus

router = APIRouter(tags=["clinical"])


def _entry(code: str, row: FollowUp) -> FollowUpEntry:
    """Render a follow-up row.

    Args:
        code: the participant code.
        row: the database row.

    Returns:
        The response entry.
    """
    today = today_utc()
    status_ = FollowUpStatus(
        timepoint=Timepoint(row.timepoint),
        due_on=row.due_on,
        completed_at=row.completed_at,
    )
    return FollowUpEntry(
        participant_code=code,
        timepoint=status_.timepoint,
        due_on=row.due_on,
        completed_at=row.completed_at,
        overdue=status_.is_overdue(today),
        days_until_due=status_.days_until_due(today),
    )


@router.get("/follow-ups", response_model=Paginated[FollowUpEntry])
async def list_follow_ups(
    actor: ClinicalDep,
    session: SessionDep,
    page: Annotated[PageParams, Depends()],
    overdue_only: bool = False,
    include_completed: bool = False,
) -> Paginated[FollowUpEntry]:
    """List scheduled follow-ups, soonest first.

    Args:
        actor: the authenticated caller.
        session: database session.
        page: pagination parameters.
        overdue_only: only visits past the tolerance window.
        include_completed: include visits already done.

    Returns:
        One page of follow-ups.
    """
    del actor
    query = (
        sa.select(FollowUp, Participant.participant_code).join(
            Participant, Participant.id == FollowUp.participant_id
        )
        # A withdrawn participant is not owed a visit, and leaving them on the
        # list is how a clinic ends up contacting a family that asked to stop.
        .where(Participant.status == ParticipantStatus.ACTIVE)
    )
    if not include_completed:
        query = query.where(FollowUp.completed_at.is_(None))
    if overdue_only:
        query = query.where(FollowUp.due_on < today_utc(), FollowUp.completed_at.is_(None))

    total = (
        await session.execute(sa.select(sa.func.count()).select_from(query.subquery()))
    ).scalar_one()
    rows = (
        await session.execute(
            query.order_by(FollowUp.due_on).offset(page.offset).limit(page.page_size)
        )
    ).all()

    items = [_entry(code, row) for row, code in rows]
    if overdue_only:
        # The query used the raw date; the tolerance window is applied here so
        # both paths agree on what "overdue" means.
        items = [item for item in items if item.overdue]

    return Paginated[FollowUpEntry](
        items=items, total=int(total), page=page.page, page_size=page.page_size
    )


@router.post("/participants/{code}/follow-ups", response_model=list[FollowUpEntry])
async def schedule_follow_ups(
    code: str,
    actor: ClinicianDep,
    session: SessionDep,
) -> list[FollowUpEntry]:
    """Create the m6 and m12 schedule from the baseline session.

    Idempotent, and it never moves a date that already exists — a rescheduled
    visit is a decision someone made, and recomputing it would silently undo it.

    Args:
        code: the participant code.
        actor: the authenticated clinician.
        session: database session.

    Returns:
        The participant's full schedule.

    Raises:
        ApiError: 404 if unknown; 409 if there is no baseline recording to count
            from, since inventing a date would put a wrong one on a list.
    """
    del actor
    participant = (
        await session.execute(
            sa.select(Participant).where(Participant.participant_code == code.upper())
        )
    ).scalar_one_or_none()
    if participant is None:
        raise ApiError(status_code=404, detail="participant_not_found")

    anchor = await baseline_anchor(session, participant.id)
    if anchor is None:
        raise ApiError(status_code=409, detail="no_baseline_session")

    await ensure_schedule(session, participant.id, anchor)
    await session.flush()

    rows = (
        (
            await session.execute(
                sa.select(FollowUp)
                .where(FollowUp.participant_id == participant.id)
                .order_by(FollowUp.due_on)
            )
        )
        .scalars()
        .all()
    )
    return [_entry(participant.participant_code, row) for row in rows]


@router.post("/participants/{code}/follow-ups/{timepoint}/complete", response_model=FollowUpEntry)
async def complete_follow_up(
    code: str,
    timepoint: Timepoint,
    payload: FollowUpCompletion,
    actor: ClinicianDep,
    request: Request,
    session: SessionDep,
) -> FollowUpEntry:
    """Mark a follow-up done.

    Args:
        code: the participant code.
        timepoint: m6 or m12.
        payload: when it happened, and any note.
        actor: the authenticated clinician.
        request: the incoming request.
        session: database session.

    Returns:
        The updated follow-up.

    Raises:
        ApiError: 404 if there is no such scheduled visit; 409 if it is already
            complete.
    """
    row = (
        await session.execute(
            sa.select(FollowUp, Participant.participant_code)
            .join(Participant, Participant.id == FollowUp.participant_id)
            .where(
                Participant.participant_code == code.upper(),
                FollowUp.timepoint == timepoint,
            )
        )
    ).one_or_none()
    if row is None:
        raise ApiError(status_code=404, detail="follow_up_not_found")

    follow_up, participant_code = row
    if follow_up.completed_at is not None:
        raise ApiError(status_code=409, detail="follow_up_already_complete")

    follow_up.completed_at = payload.completed_at or datetime.now(UTC)

    await audit.record(
        session,
        action=AuditAction.OVERALL_LEVEL_EDIT,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="participant",
        entity_id=participant_code,
        ip=client_ip(request),
        detail={"event": "follow_up_complete", "timepoint": timepoint.value},
    )
    await session.flush()
    return _entry(participant_code, follow_up)


# --- notifications -----------------------------------------------------------


@router.get("/notifications", response_model=Paginated[NotificationItem])
async def list_notifications(
    actor: CurrentActorDep,
    session: SessionDep,
    page: Annotated[PageParams, Depends()],
    unread_only: bool = False,
) -> Paginated[NotificationItem]:
    """List the caller's notifications, newest first.

    Scoped to the caller, always. A notification names a participant, so serving
    someone else's would leak a clinical relationship.

    Args:
        actor: the authenticated caller.
        session: database session.
        page: pagination parameters.
        unread_only: only unread notifications.

    Returns:
        One page of notifications.
    """
    query = sa.select(Notification).where(Notification.user_id == actor.id)
    if unread_only:
        query = query.where(Notification.read_at.is_(None))

    total = (
        await session.execute(sa.select(sa.func.count()).select_from(query.subquery()))
    ).scalar_one()
    rows = (
        (
            await session.execute(
                query.order_by(Notification.created_at.desc())
                .offset(page.offset)
                .limit(page.page_size)
            )
        )
        .scalars()
        .all()
    )
    return Paginated[NotificationItem](
        items=[
            NotificationItem(
                id=str(row.id),
                type=NotificationType(row.type),
                payload={k: str(v) for k, v in (row.payload or {}).items()},
                created_at=row.created_at,
                read_at=row.read_at,
            )
            for row in rows
        ],
        total=int(total),
        page=page.page,
        page_size=page.page_size,
    )


@router.post("/notifications/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_read(notification_id: str, actor: CurrentActorDep, session: SessionDep) -> None:
    """Mark one notification read.

    Args:
        notification_id: the notification's id.
        actor: the authenticated caller.
        session: database session.

    Raises:
        ApiError: 404 if it does not exist **or belongs to someone else** — the
            same response either way, so this cannot be used to discover that a
            notification exists for another clinician.
    """
    import uuid

    try:
        parsed = uuid.UUID(notification_id)
    except ValueError as error:
        raise ApiError(status_code=404, detail="notification_not_found") from error

    row = (
        await session.execute(
            sa.select(Notification).where(
                Notification.id == parsed, Notification.user_id == actor.id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ApiError(status_code=404, detail="notification_not_found")
    if row.read_at is None:
        row.read_at = datetime.now(UTC)


@router.post("/notifications/read-all", status_code=status.HTTP_204_NO_CONTENT)
async def mark_all_read(actor: CurrentActorDep, session: SessionDep) -> None:
    """Mark every one of the caller's notifications read.

    Args:
        actor: the authenticated caller.
        session: database session.
    """
    await session.execute(
        sa.update(Notification)
        .where(Notification.user_id == actor.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )


# --- dashboard ---------------------------------------------------------------


@router.get("/dashboard", response_model=DashboardSummary)
async def dashboard(actor: ClinicalDep, session: SessionDep) -> DashboardSummary:
    """Return the counts the dashboard shows.

    One query per figure rather than one query per participant: the dashboard is
    the first screen every clinician opens, and a per-row loop over the cohort
    would make it the slowest.

    Args:
        actor: the authenticated caller.
        session: database session.

    Returns:
        The summary.
    """
    del actor
    today = today_utc()

    by_group_rows = (
        await session.execute(
            sa.select(Participant.group, sa.func.count())
            .where(Participant.status == ParticipantStatus.ACTIVE)
            .group_by(Participant.group)
        )
    ).all()
    by_group = {group: 0 for group in ParticipantGroup}
    for group, count in by_group_rows:
        by_group[ParticipantGroup(group)] = int(count)

    statuses: dict[ParticipantStatus, int] = {
        ParticipantStatus(row[0]): int(row[1])
        for row in (
            await session.execute(
                sa.select(Participant.status, sa.func.count()).group_by(Participant.status)
            )
        ).all()
    }

    follow_up_rows = (
        (
            await session.execute(
                sa.select(FollowUp)
                .join(Participant, Participant.id == FollowUp.participant_id)
                .where(
                    FollowUp.completed_at.is_(None),
                    Participant.status == ParticipantStatus.ACTIVE,
                )
            )
        )
        .scalars()
        .all()
    )
    pending = [
        FollowUpStatus(Timepoint(r.timepoint), r.due_on, r.completed_at) for r in follow_up_rows
    ]

    video_counts = (
        await session.execute(
            sa.select(
                # `size_bytes is not null` as well as the status: a reserved
                # slot is written UPLOADED the moment a ticket is issued, so
                # counting status alone puts a recording nobody has made yet —
                # possibly one whose bytes never arrive — into the clinical
                # queue. `size_bytes` is the marker upload_content and the tus
                # hook both write, and the one create_upload's duplicate check
                # already trusts. participants.py counts the same way.
                sa.func.count(
                    sa.case(
                        (
                            sa.and_(
                                Video.status.in_(
                                    [VideoStatus.UPLOADED.value, VideoStatus.QC_PENDING.value]
                                ),
                                Video.size_bytes.is_not(None),
                            ),
                            1,
                        )
                    )
                ),
                sa.func.count(sa.case((Video.status == VideoStatus.PROCESSING.value, 1))),
                sa.func.count(sa.case((Video.rerecord_requested.is_(True), 1))),
            )
            .select_from(Video)
            .join(RecordingSession, RecordingSession.id == Video.session_id)
            .join(Participant, Participant.id == RecordingSession.participant_id)
            .where(Participant.status == ParticipantStatus.ACTIVE)
        )
    ).one()

    return DashboardSummary(
        participants_by_group=by_group,
        active_participants=int(statuses.get(ParticipantStatus.ACTIVE, 0)),
        withdrawn_participants=int(statuses.get(ParticipantStatus.WITHDRAWN, 0)),
        followups_due=sum(1 for item in pending if item.is_due(today)),
        followups_overdue=sum(1 for item in pending if item.is_overdue(today)),
        videos_awaiting_qc=int(video_counts[0] or 0),
        videos_processing=int(video_counts[1] or 0),
        rerecord_requested=int(video_counts[2] or 0),
    )
