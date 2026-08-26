"""Domain ratings, overall communication levels, and the follow-up schedule.

The rule that shapes this file: **a behaviour a child cannot physically perform
is never scored zero.** It is left unrated, with a reason. A zero would mean
"assessed as absent" and would flow into the model as evidence of impairment;
masked means "not assessable", which is a different fact entirely.

The database enforces that distinction rather than trusting callers, because it
is the one mistake in this system that would produce clinically wrong output
while looking entirely normal.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lumasense_api.db.base import Base, TimestampMixin, enum_column, fk, uuid_pk
from lumasense_shared import Domain, RatingSource, Timepoint, UnratedReason

if TYPE_CHECKING:
    from lumasense_api.db.models.participant import Participant
    from lumasense_api.db.models.user import User


class DomainRatingRecord(TimestampMixin, Base):
    """One domain's rating at one timepoint.

    Either ``rating`` is set, or ``unrated_reason`` is — never both, never
    neither. That is a CHECK constraint, not a convention.
    """

    __tablename__ = "domain_ratings"

    id: Mapped[uuid.UUID] = uuid_pk()
    participant_id: Mapped[uuid.UUID] = mapped_column(
        fk("participants.id", ondelete="CASCADE"),
        nullable=False,
    )
    timepoint: Mapped[Timepoint] = mapped_column(enum_column(Timepoint, length=16), nullable=False)
    domain: Mapped[Domain] = mapped_column(enum_column(Domain, length=24), nullable=False)

    #: 0-3 on the spec's scale. NULL means not rated — see ``unrated_reason``.
    rating: Mapped[int | None] = mapped_column(sa.SmallInteger)
    unrated_reason: Mapped[UnratedReason | None] = mapped_column(
        enum_column(UnratedReason, length=32),
    )

    source: Mapped[RatingSource] = mapped_column(
        enum_column(RatingSource, length=8), nullable=False
    )
    rated_by_id: Mapped[uuid.UUID | None] = mapped_column(fk("users.id", ondelete="SET NULL"))
    rated_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(sa.Text)

    participant: Mapped[Participant] = relationship(back_populates="domain_ratings")
    rated_by: Mapped[User | None] = relationship()

    __table_args__ = (
        sa.UniqueConstraint(
            "participant_id",
            "timepoint",
            "domain",
            "source",
            name="uq_domain_rating_per_timepoint",
        ),
        sa.CheckConstraint("rating IS NULL OR rating BETWEEN 0 AND 3", name="rating_range"),
        # The safeguard, in the schema. A masked behaviour carries a reason and
        # no score; a rated one carries a score and no reason.
        sa.CheckConstraint(
            "(rating IS NULL) <> (unrated_reason IS NULL)",
            name="rated_xor_unrated",
        ),
        sa.Index("ix_domain_ratings_participant_timepoint", "participant_id", "timepoint"),
    )

    def __repr__(self) -> str:
        """Return a debug representation."""
        shown = self.rating if self.rating is not None else f"unrated:{self.unrated_reason}"
        return f"<DomainRating {self.domain}@{self.timepoint} = {shown}>"


class OverallLevelRecord(TimestampMixin, Base):
    """The overall communication level, 1-5, at one timepoint.

    Deliberately its own table and **not** derived from the domain ratings. The
    clinical model is explicit that the overall level is not an average of the
    six domains; storing it separately means nothing can quietly recompute it.
    """

    __tablename__ = "overall_levels"

    id: Mapped[uuid.UUID] = uuid_pk()
    participant_id: Mapped[uuid.UUID] = mapped_column(
        fk("participants.id", ondelete="CASCADE"),
        nullable=False,
    )
    timepoint: Mapped[Timepoint] = mapped_column(enum_column(Timepoint, length=16), nullable=False)

    level: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False)
    source: Mapped[RatingSource] = mapped_column(
        enum_column(RatingSource, length=8), nullable=False
    )
    rated_by_id: Mapped[uuid.UUID | None] = mapped_column(fk("users.id", ondelete="SET NULL"))
    rated_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    rationale: Mapped[str | None] = mapped_column(sa.Text)

    participant: Mapped[Participant] = relationship(back_populates="overall_levels")
    rated_by: Mapped[User | None] = relationship()

    __table_args__ = (
        sa.UniqueConstraint(
            "participant_id",
            "timepoint",
            "source",
            name="uq_overall_level_per_timepoint",
        ),
        sa.CheckConstraint("level BETWEEN 1 AND 5", name="level_range"),
    )


class FollowUp(TimestampMixin, Base):
    """A scheduled follow-up assessment at m6 or m12.

    A row rather than a computed date, so that a rescheduled visit is a fact in
    the database instead of an exception to a formula, and so "overdue" is a
    comparison against a stored date rather than an assumption about enrolment.
    """

    __tablename__ = "follow_ups"

    id: Mapped[uuid.UUID] = uuid_pk()
    participant_id: Mapped[uuid.UUID] = mapped_column(
        fk("participants.id", ondelete="CASCADE"),
        nullable=False,
    )
    timepoint: Mapped[Timepoint] = mapped_column(enum_column(Timepoint, length=16), nullable=False)

    due_on: Mapped[date] = mapped_column(sa.Date, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    notified_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    participant: Mapped[Participant] = relationship(back_populates="follow_ups")

    __table_args__ = (
        sa.UniqueConstraint("participant_id", "timepoint", name="uq_follow_up_per_timepoint"),
        sa.Index("ix_follow_ups_due", "due_on", "completed_at"),
    )
