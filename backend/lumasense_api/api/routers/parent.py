"""What a guardian's own account can see: their children, and what is owed.

Staff reach participants through ``/participants``, which is guarded by the
clinical roles. This router exists so that "my children" has exactly one
meaning — the children this account is recorded as a guardian of — instead of
being a filter a shared route could forget to apply. The set comes from
:func:`guarded_participant_ids`, the same source
:func:`assert_may_reach_participant` checks a single participant against, so the
list and the per-child guard cannot drift apart.

Nothing clinical crosses this boundary. A guardian gets a participant code they
already know from paper records, whether a session is waiting for them, and how
many activities are still outstanding. A rating, a profile, a prognosis or a
report is discussed with a clinician; none of them has a shape here to be
returned in.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, datetime

import sqlalchemy as sa
from fastapi import APIRouter
from sqlalchemy.orm import selectinload

from lumasense_api.api.deps import ParentDep, SessionDep, guarded_participant_ids
from lumasense_api.db.models import Participant, ParticipantGuardian, RecordingSession
from lumasense_api.schemas.media import LinkedChild
from lumasense_shared import Activity, ParticipantStatus

router = APIRouter(prefix="/me", tags=["parent"])


def _recency(recording: RecordingSession) -> tuple[date, datetime]:
    """Sort key ordering sessions oldest to newest.

    Args:
        recording: the recording session.

    Returns:
        Its session date, then its creation time. ``session_date`` has day
        precision, so two sessions opened on the same day tie on it; the
        creation timestamp breaks that in the order they were actually opened.
    """
    return recording.session_date, recording.created_at


@router.get("/children", response_model=list[LinkedChild])
async def list_my_children(actor: ParentDep, session: SessionDep) -> list[LinkedChild]:
    """List the children this guardian may record for.

    The **open session** is the child's most recent :class:`RecordingSession` by
    session date, and it counts as open while any activity is still missing a
    recording or any recording has been asked for again.

    That is a derived answer, not a stored one: ``RecordingSession`` has no
    closing timestamp and nothing in the API closes one. It is left as an open
    question for NIEPMD rather than settled here — a session that stops
    accepting footage because the fifth file arrived is a different clinical
    promise from one a clinician marks finished, and inventing the rule in a
    read-only route would be the wrong place to make that choice.

    Args:
        actor: the authenticated guardian.
        session: database session.

    Returns:
        One entry per linked child, ordered by participant code so the list is
        stable between refreshes. Withdrawn children are included, with no open
        session: the family needs to see why they cannot record.
    """
    child_ids = await guarded_participant_ids(session, actor)
    if not child_ids:
        # ``None`` is unreachable behind ParentDep — the helper returns it only
        # for staff — and an empty tuple is a real state: an account created
        # before the guardian link is written.
        return []

    links = (
        await session.execute(
            sa.select(ParticipantGuardian, Participant)
            .join(Participant, Participant.id == ParticipantGuardian.participant_id)
            .where(
                ParticipantGuardian.user_id == actor.id,
                ParticipantGuardian.participant_id.in_(child_ids),
            )
            .order_by(Participant.participant_code)
        )
    ).all()

    recordings = (
        (
            await session.execute(
                sa.select(RecordingSession)
                .where(RecordingSession.participant_id.in_(child_ids))
                .options(selectinload(RecordingSession.videos))
            )
        )
        .scalars()
        .all()
    )

    by_child: dict[uuid.UUID, list[RecordingSession]] = defaultdict(list)
    for recording in recordings:
        by_child[recording.participant_id].append(recording)

    # From the shared catalogue. The protocol is five activities today and the
    # number belongs to the clinical spec, so it is never written down here.
    activities_total = len(Activity)

    children: list[LinkedChild] = []
    for link, participant in links:
        owned = by_child.get(participant.id, [])
        latest = max(owned, key=_recency) if owned else None

        # Distinct activities, because a re-recorded activity is a second row
        # for the same slot and must not count twice. `size_bytes` rather than
        # the row's existence: a slot reserved and abandoned has no footage in
        # it, and counting it would tell a family they had finished.
        recorded = (
            len({video.activity for video in latest.videos if video.size_bytes is not None})
            if latest is not None
            else 0
        )
        rerecords = sum(
            1 for recording in owned for video in recording.videos if video.rerecord_requested
        )

        withdrawn = participant.status is ParticipantStatus.WITHDRAWN
        # A withdrawn family must not be invited to record again, whatever the
        # session's own state says. The row stays visible; the invitation does
        # not.
        is_open = (
            not withdrawn and latest is not None and (recorded < activities_total or rerecords > 0)
        )

        children.append(
            LinkedChild(
                participant_code=participant.participant_code,
                relationship_to_child=link.relationship_to_child,
                has_open_session=is_open,
                open_session_id=str(latest.id) if is_open and latest is not None else None,
                open_session_timepoint=latest.timepoint if is_open and latest is not None else None,
                activities_recorded=recorded,
                activities_total=activities_total,
                rerecord_requested=rerecords,
                withdrawn=withdrawn,
            )
        )

    return children
