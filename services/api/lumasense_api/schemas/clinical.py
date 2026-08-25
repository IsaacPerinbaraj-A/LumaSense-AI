"""Ratings, overall levels, follow-ups, notifications and the dashboard."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import Field, model_validator

from lumasense_api.schemas.common import ApiModel
from lumasense_shared import (
    Domain,
    NotificationType,
    ParticipantGroup,
    RatingSource,
    Timepoint,
    UnratedReason,
)

#: The clinical scales. Restated as bounds rather than imported as types because
#: Pydantic needs the numeric range at the field, and the shared IntEnums already
#: guarantee the same values everywhere else.
MIN_RATING, MAX_RATING = 0, 3
MIN_LEVEL, MAX_LEVEL = 1, 5


class DomainRatingIn(ApiModel):
    """One domain's rating, as an SLP submits it.

    Either a rating or a reason it was not rated — never both, never neither.
    The database enforces the same thing; this catches it at the edge, where the
    response can say which field is wrong instead of surfacing a constraint name.
    """

    domain: Domain
    rating: int | None = Field(default=None, ge=MIN_RATING, le=MAX_RATING)
    unrated_reason: UnratedReason | None = None
    notes: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _rated_xor_unrated(self) -> DomainRatingIn:
        """Enforce exactly one of rating and reason.

        Returns:
            The validated model.

        Raises:
            ValueError: if both or neither is set. A masked behaviour scored
                zero is the one mistake in this system that looks entirely
                normal on screen and is clinically false.
        """
        if (self.rating is None) == (self.unrated_reason is None):
            message = "set exactly one of rating and unrated_reason"
            raise ValueError(message)
        return self


class DomainRatingEntry(ApiModel):
    """A recorded domain rating."""

    domain: Domain
    rating: int | None
    unrated_reason: UnratedReason | None
    source: RatingSource
    rated_by: str | None
    rated_at: datetime | None
    notes: str | None


class DomainEvidenceInfo(ApiModel):
    """How much evidence survives masking for one domain.

    Drives the capability notice on screen: the SLP sees what was excluded and
    why, rather than a rating that quietly rests on two features out of eleven.
    """

    domain: Domain
    total_features: int
    available_features: int
    coverage: float = Field(ge=0.0, le=1.0)
    fully_masked: bool
    sufficient_for_automatic_rating: bool
    #: Why an automatic rating would be declined. ``None`` means it would not be.
    would_be_unrated_as: UnratedReason | None
    #: The flags responsible, so the notice can name them.
    masked_by: list[str]


class RatingsSubmission(ApiModel):
    """A full set of domain ratings for one timepoint.

    All six domains at once rather than one at a time: a partial set on screen
    is indistinguishable from a set where the missing domains were considered
    and left unrated, and those are different clinical statements.
    """

    ratings: list[DomainRatingIn] = Field(min_length=1, max_length=6)

    @model_validator(mode="after")
    def _no_duplicate_domains(self) -> RatingsSubmission:
        """Reject a submission naming the same domain twice.

        Returns:
            The validated model.

        Raises:
            ValueError: if a domain appears more than once, which would make
                the stored result depend on ordering.
        """
        seen = [entry.domain for entry in self.ratings]
        if len(set(seen)) != len(seen):
            message = "each domain may appear at most once"
            raise ValueError(message)
        return self


class OverallLevelIn(ApiModel):
    """The overall communication level, 1-5, as an SLP submits it.

    **Not derived from the domain ratings.** The clinical model is explicit that
    the overall level is not their average, so the API never computes it and
    never offers a default — it is a separate clinical judgement, and a rationale
    is invited precisely because it cannot be read off the six numbers above it.
    """

    level: int = Field(ge=MIN_LEVEL, le=MAX_LEVEL)
    rationale: str | None = Field(default=None, max_length=2000)


class OverallLevelEntry(ApiModel):
    """A recorded overall level."""

    level: int
    source: RatingSource
    rated_by: str | None
    rated_at: datetime | None
    rationale: str | None


class RatingsAtTimepoint(ApiModel):
    """Everything recorded at one timepoint."""

    timepoint: Timepoint
    ratings: list[DomainRatingEntry]
    overall_level: int | None
    overall_source: RatingSource | None
    rated_at: datetime | None


class ParticipantRatings(ApiModel):
    """A participant's ratings across every timepoint, with masking context."""

    participant_code: str
    timepoints: list[RatingsAtTimepoint]
    evidence: list[DomainEvidenceInfo]


class FollowUpEntry(ApiModel):
    """A scheduled follow-up."""

    participant_code: str
    timepoint: Timepoint
    due_on: date
    completed_at: datetime | None
    overdue: bool
    days_until_due: int


class FollowUpCompletion(ApiModel):
    """Marking a follow-up done."""

    completed_at: datetime | None = None
    note: str | None = Field(default=None, max_length=2000)


class NotificationItem(ApiModel):
    """One in-app notification.

    ``payload`` carries message parameters, not a rendered sentence: the text is
    assembled from the translation catalogue at display time, so a notification
    created while an English session was open still reads in Tamil for a
    Tamil-speaking clinician.
    """

    id: str
    type: NotificationType
    payload: dict[str, str]
    created_at: datetime
    read_at: datetime | None


class DashboardSummary(ApiModel):
    """The counts the dashboard shows."""

    participants_by_group: dict[ParticipantGroup, int]
    active_participants: int
    withdrawn_participants: int
    followups_due: int
    followups_overdue: int
    videos_awaiting_qc: int
    videos_processing: int
    rerecord_requested: int
