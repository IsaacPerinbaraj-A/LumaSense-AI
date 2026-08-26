"""Clinical schemas: baseline variables, capability flags, ratings and levels.

These are the SLP-entered values of build spec 2.2, 2.3, 2.5, 2.6 and 2.7. They
cross every service boundary: the API validates them on the way in, the ML layer
consumes them as model inputs and as prognostic ground truth, and the report
renders them.

Ratings outside 0-3 and levels outside 1-5 are structurally impossible here,
because the fields are the generated ordinal enums rather than plain integers.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import Field, model_validator

from ..generated.constants import (
    DOMAIN_ORDER,
    AacUseAccess,
    CurrentCommunicationMode,
    DevelopmentalLevel,
    Domain,
    DomainRating,
    HearingStatus,
    MotorStatus,
    OverallLevel,
    ParticipantGroup,
    RatingSource,
    Timepoint,
    UpperLimbFunctionalStatus,
    VisionStatus,
)
from ..masking import CapabilityProfile
from .base import AgeMonths, LumaSenseModel


class CapabilityFlagSet(LumaSenseModel):
    """The six motor and sensory safeguard flags (build spec 2.6).

    ``upper_limb_restricted`` has inverted polarity: it masks when true.
    ``uses_aac`` is contextual and never masks anything.
    """

    pointing_possible: bool = Field(description="Is the child physically able to point?")
    reaching_possible: bool = Field(
        description="Is the child physically able to reach for an object?"
    )
    upper_limb_restricted: bool = Field(
        description="Is the child's upper-limb movement restricted? Masks when TRUE."
    )
    vision_adequate: bool = Field(
        description="Is the child's vision adequate to see the toys and the parent?"
    )
    hearing_adequate: bool = Field(
        description="Is the child's hearing adequate to hear their name being called?"
    )
    uses_aac: bool = Field(description="Does the child use or have access to AAC? Context only.")

    def to_profile(self) -> CapabilityProfile:
        """Convert to the :class:`~lumasense_shared.masking.CapabilityProfile` used for masking."""
        return CapabilityProfile(
            pointing_possible=self.pointing_possible,
            reaching_possible=self.reaching_possible,
            upper_limb_restricted=self.upper_limb_restricted,
            vision_adequate=self.vision_adequate,
            hearing_adequate=self.hearing_adequate,
            uses_aac=self.uses_aac,
        )


class ClinicalBaseline(LumaSenseModel):
    """The nine required baseline clinical variables plus the capability flags.

    All nine variables are mandatory (build spec 2.5): an incomplete baseline
    cannot be submitted, because a missing motor or sensory variable would leave
    the masking rule unable to protect the child.
    """

    age_months: AgeMonths
    diagnosis_group: ParticipantGroup
    developmental_level: DevelopmentalLevel
    motor_status: MotorStatus
    upper_limb_functional_status: UpperLimbFunctionalStatus
    hearing_status: HearingStatus
    vision_status: VisionStatus
    current_communication_mode: tuple[CurrentCommunicationMode, ...] = Field(
        min_length=1,
        description="Multi-select: children commonly use several modes at once.",
    )
    aac_use_access: AacUseAccess
    capability_flags: CapabilityFlagSet
    assessed_at: datetime | None = None

    @model_validator(mode="after")
    def _no_duplicate_communication_modes(self) -> ClinicalBaseline:
        """Reject a repeated communication mode."""
        modes = self.current_communication_mode
        if len(set(modes)) != len(modes):
            raise ValueError("current_communication_mode must not repeat a value")
        return self


class DomainRatingEntry(LumaSenseModel):
    """One domain rated at one timepoint, on the 0-3 scale (build spec 2.2)."""

    domain: Domain
    rating: DomainRating
    source: RatingSource = RatingSource.SLP
    rated_at: datetime | None = None


class DomainRatingSet(LumaSenseModel):
    """All six domain ratings for one participant at one timepoint.

    The set is complete and canonically ordered by construction: partial sets are
    rejected, so a profile is never built from a half-filled form.
    """

    timepoint: Timepoint
    ratings: tuple[DomainRatingEntry, ...] = Field(min_length=6, max_length=6)

    @model_validator(mode="after")
    def _covers_every_domain_in_order(self) -> DomainRatingSet:
        """Require exactly the six domains, in their canonical order."""
        found = tuple(entry.domain for entry in self.ratings)
        if found != DOMAIN_ORDER:
            raise ValueError(
                "ratings must cover all six domains in canonical order "
                f"{[d.value for d in DOMAIN_ORDER]}, found {[d.value for d in found]}"
            )
        return self

    def rating_for(self, domain: Domain) -> DomainRating:
        """Return the rating recorded for ``domain``."""
        for entry in self.ratings:
            if entry.domain is domain:
                return entry.rating
        raise KeyError(domain)  # pragma: no cover - the validator makes this unreachable

    def as_mapping(self) -> dict[Domain, DomainRating]:
        """Return the set keyed by domain, in canonical order."""
        return {entry.domain: entry.rating for entry in self.ratings}


class OverallLevelEntry(LumaSenseModel):
    """The overall communication level at one timepoint (build spec 2.3).

    Not an average of the domain ratings. An average would obscure the clinically
    meaningful pattern - strong requesting with weak declarative communication, for
    instance - so the level is produced by an ordinal classifier with a pluggable
    clinical decision rule, or entered directly by the SLP.
    """

    timepoint: Timepoint
    level: OverallLevel
    source: RatingSource
    rated_at: datetime | None = None
