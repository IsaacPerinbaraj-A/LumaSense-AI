"""Follow-up scheduling.

The study measures change at baseline, six months and twelve months. Those
intervals are counted from the **baseline session**, not from enrolment: a
family whose first recording slipped by three weeks should be seen at six months
after the recording that anchors their measurement, not six months after a form
was signed.

Windows rather than exact dates, because a clinic visit that happens four days
late has not invalidated anything, and marking it overdue on the day would fill
the dashboard with noise that staff learn to ignore.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from lumasense_api.db.models import FollowUp, RecordingSession
from lumasense_shared import Timepoint

#: Months from the baseline session to each follow-up.
#: PROVISIONAL — the protocol names 6 and 12; the tolerance below does not
#: appear in it and needs SLP sign-off (docs/CLINICAL_DECISIONS.md).
FOLLOWUP_OFFSETS: dict[Timepoint, int] = {
    Timepoint.M6: 6,
    Timepoint.M12: 12,
}

#: Days either side of the target date that still count as "on schedule".
#: A visit inside the window is due, not late.
FOLLOWUP_WINDOW_DAYS = 30

#: How far ahead a follow-up is surfaced as "coming up".
UPCOMING_HORIZON_DAYS = 30


def _add_months(anchor: date, months: int) -> date:
    """Add whole months to a date, clamping the day.

    Args:
        anchor: the starting date.
        months: months to add.

    Returns:
        The shifted date. 31 August plus six months is 28 February, not an
        error — the alternative is a scheduler that crashes on some enrolments
        and not others.
    """
    month_index = anchor.month - 1 + months
    year = anchor.year + month_index // 12
    month = month_index % 12 + 1
    # Last day of the target month, so a clamped day never overflows.
    last_day = 31 if month == 12 else (date(year, month + 1, 1) - timedelta(days=1)).day
    return date(year, month, min(anchor.day, last_day))


@dataclass(frozen=True, slots=True)
class FollowUpStatus:
    """A follow-up and where it stands relative to today."""

    timepoint: Timepoint
    due_on: date
    completed_at: datetime | None

    def days_until_due(self, today: date) -> int:
        """Days remaining, negative once past.

        Args:
            today: the reference date.

        Returns:
            The signed day count.
        """
        return (self.due_on - today).days

    def is_overdue(self, today: date) -> bool:
        """Whether the visit is late enough to escalate.

        Args:
            today: the reference date.

        Returns:
            True if it is unfinished and past the tolerance window.
        """
        if self.completed_at is not None:
            return False
        return self.days_until_due(today) < -FOLLOWUP_WINDOW_DAYS

    def is_due(self, today: date) -> bool:
        """Whether the visit should be on someone's list now.

        Args:
            today: the reference date.

        Returns:
            True if it is unfinished and within the upcoming horizon or past it.
        """
        if self.completed_at is not None:
            return False
        return self.days_until_due(today) <= UPCOMING_HORIZON_DAYS


async def baseline_anchor(session: AsyncSession, participant_id: uuid.UUID) -> date | None:
    """Find the date the follow-up schedule counts from.

    Args:
        session: database session.
        participant_id: the participant.

    Returns:
        The baseline session date, or ``None`` if there has been no baseline
        recording yet — in which case nothing can be scheduled, and inventing a
        date from the enrolment form would put a wrong one on a clinician's list.
    """
    return (
        await session.execute(
            sa.select(sa.func.min(RecordingSession.session_date)).where(
                RecordingSession.participant_id == participant_id,
                RecordingSession.timepoint == Timepoint.BASELINE,
            )
        )
    ).scalar_one_or_none()


async def ensure_schedule(
    session: AsyncSession,
    participant_id: uuid.UUID,
    anchor: date,
) -> list[FollowUp]:
    """Create any missing follow-up rows for a participant.

    Idempotent, and it never moves a date that already exists. A rescheduled
    visit is a decision someone made; recomputing it from the anchor would
    silently undo that.

    Args:
        session: database session.
        participant_id: the participant.
        anchor: the baseline session date.

    Returns:
        The rows created by this call, which is empty on every call after the
        first.
    """
    existing = {
        row.timepoint
        for row in (
            await session.execute(
                sa.select(FollowUp).where(FollowUp.participant_id == participant_id)
            )
        )
        .scalars()
        .all()
    }

    created: list[FollowUp] = []
    for timepoint, months in FOLLOWUP_OFFSETS.items():
        if timepoint in existing:
            continue
        row = FollowUp(
            participant_id=participant_id,
            timepoint=timepoint,
            due_on=_add_months(anchor, months),
        )
        session.add(row)
        created.append(row)
    return created


def today_utc() -> date:
    """Return today's date in UTC.

    A single definition, so "overdue" does not depend on which process asked.

    Returns:
        Today's date.
    """
    return datetime.now(UTC).date()
