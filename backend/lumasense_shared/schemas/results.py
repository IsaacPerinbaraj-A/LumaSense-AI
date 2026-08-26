"""AI output schemas: LumaSense Profile, LumaSense Predict, and the report snapshot.

These carry everything the SLP workspace and the PDF render. Three rules from the
build spec are enforced structurally rather than left to the UI:

* a masked domain reports ``rating=None`` with its blocking flags, never a 0
  (2.6);
* every AI-facing payload carries the verbatim disclaimer (2.10);
* intervention priorities are carried under the verbatim, non-prescriptive title
  (2.11), as a list of domains for SLP review rather than as treatment advice.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import Field, computed_field, model_validator

from ..generated.constants import (
    DISCLAIMER,
    DOMAIN_ORDER,
    INTERVENTION_PRIORITIES_TITLE,
    REPORT_TITLE,
    SCALES,
    CapabilityFlag,
    Domain,
    DomainRating,
    OverallLevel,
    PredictionHorizon,
    Timepoint,
    UnratedReason,
)
from .base import AiOutputModel, LumaSenseModel, ParticipantCode, Probability, VersionString
from .clinical import CapabilityFlagSet, DomainRatingSet, OverallLevelEntry


def confidence_band(probability: float) -> str:
    """Return the confidence band key for a calibrated probability.

    Bounds come from ``scales.json`` so the UI, the report and the models all cut
    the bands at the same thresholds. Bands are half-open upward, with the top
    band closed, so the whole [0, 1] range is covered exactly once.
    """
    bands = SCALES["confidence_band"].values
    for index, band in enumerate(bands):
        minimum = band.min_probability if band.min_probability is not None else 0.0
        maximum = band.max_probability if band.max_probability is not None else 1.0
        is_last = index == len(bands) - 1
        if minimum <= probability < maximum or (is_last and probability <= maximum):
            return band.key
    return bands[0].key  # pragma: no cover - the bands cover [0, 1] exhaustively


class ExplanationFactor(LumaSenseModel):
    """One contributing behavioural factor, in plain language for the SLP.

    Derived from SHAP attributions but never surfaced as a raw SHAP value: the
    Profile tab shows what the model responded to, in clinical words.
    """

    feature_key: str
    plain_language: str = Field(
        max_length=300,
        description="What the model responded to, phrased for a clinician.",
    )
    direction: str = Field(pattern="^(increases|decreases)$")
    magnitude: Probability = Field(description="Normalised contribution strength, 0-1.")


class DomainProfileResult(LumaSenseModel):
    """The AI-predicted rating for one domain (build spec 2.1, 2.2, 2.6).

    A domain with no rating must always say why, and the two reasons are
    clinically different:

    * ``masked`` - the child cannot physically demonstrate the behaviour. This is
      permanent, is not a deficiency, and the UI shows "Not physically
      demonstrable". ``masked_by`` names the responsible capability flags.
    * ``insufficient_evidence`` - too few scoreable features reached this domain,
      usually because an activity failed QC. This is temporary and actionable.

    Collapsing them into one empty state would invite a re-record request for
    something a re-recording cannot fix.
    """

    domain: Domain
    rating: DomainRating | None
    confidence: Probability | None = None
    unrated_reason: UnratedReason | None = None
    masked_by: tuple[CapabilityFlag, ...] = ()
    masked_feature_keys: tuple[str, ...] = ()
    explanation: tuple[ExplanationFactor, ...] = ()

    @model_validator(mode="after")
    def _unrated_domains_say_why(self) -> DomainProfileResult:
        """A domain is either rated, or unrated with a stated reason."""
        if self.rating is not None:
            if self.unrated_reason is not None:
                raise ValueError(
                    f"domain {self.domain.value} carries a rating and an unrated reason"
                )
            if self.masked_by:
                raise ValueError(
                    f"domain {self.domain.value} is masked by "
                    f"{[f.value for f in self.masked_by]} and must not carry a rating "
                    "(build spec 2.6)"
                )
            return self

        if self.unrated_reason is None:
            raise ValueError(
                f"domain {self.domain.value} has no rating and no reason; "
                "an unrated domain must say why"
            )
        if self.unrated_reason is UnratedReason.MASKED and not self.masked_by:
            raise ValueError(
                f"domain {self.domain.value} is reported as masked but names no "
                "capability flag; the SLP must be told which limitation applies"
            )
        if self.confidence is not None:
            raise ValueError("an unrated domain must not carry a confidence value")
        return self

    @property
    def is_masked(self) -> bool:
        """Whether this domain could not be physically demonstrated."""
        return self.unrated_reason is UnratedReason.MASKED

    @property
    def needs_more_evidence(self) -> bool:
        """Whether this domain is unrated only for want of usable recordings."""
        return self.unrated_reason is UnratedReason.INSUFFICIENT_EVIDENCE


class ProfileResult(AiOutputModel):
    """LumaSense Profile output for one participant at one recording session."""

    participant_code: ParticipantCode
    domains: tuple[DomainProfileResult, ...] = Field(min_length=6, max_length=6)
    overall_level: OverallLevel | None
    overall_confidence: Probability | None = None
    overall_uncertainty_band: tuple[OverallLevel, OverallLevel] | None = Field(
        default=None,
        description="Inclusive conformal interval over the ordinal level scale.",
    )
    capability_flags: CapabilityFlagSet
    model_version: VersionString
    mode: str = Field(default="mock", pattern="^(mock|real)$")
    created_at: datetime | None = None

    @model_validator(mode="after")
    def _covers_every_domain_in_order(self) -> ProfileResult:
        """Require exactly the six domains, in canonical order."""
        found = tuple(entry.domain for entry in self.domains)
        if found != DOMAIN_ORDER:
            raise ValueError(
                "profile must cover all six domains in canonical order "
                f"{[d.value for d in DOMAIN_ORDER]}, found {[d.value for d in found]}"
            )
        return self

    @model_validator(mode="after")
    def _uncertainty_band_is_ordered(self) -> ProfileResult:
        """Require a well-formed, containing uncertainty band."""
        band = self.overall_uncertainty_band
        if band is None:
            return self
        low, high = band
        if int(low) > int(high):
            raise ValueError("overall_uncertainty_band must be (lower, upper)")
        if self.overall_level is not None and not int(low) <= int(self.overall_level) <= int(high):
            raise ValueError("overall_uncertainty_band must contain the predicted overall level")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def disclaimer(self) -> str:
        """The verbatim disclaimer carried on every AI output (build spec 2.10)."""
        return DISCLAIMER

    @property
    def masked_domains(self) -> tuple[Domain, ...]:
        """Domains that could not be physically demonstrated."""
        return tuple(entry.domain for entry in self.domains if entry.is_masked)

    @property
    def overall_confidence_band(self) -> str | None:
        """The confidence band label key for the overall level."""
        if self.overall_confidence is None:
            return None
        return confidence_band(self.overall_confidence)

    def rating_for(self, domain: Domain) -> DomainRating | None:
        """Return the AI rating for ``domain``, or ``None`` if it was masked."""
        for entry in self.domains:
            if entry.domain is domain:
                return entry.rating
        raise KeyError(domain)  # pragma: no cover - the validator makes this unreachable


class DomainImprovementProbability(LumaSenseModel):
    """Predicted probability that one domain improves by a given horizon."""

    domain: Domain
    probability: Probability | None
    lower: Probability | None = None
    upper: Probability | None = None
    masked_by: tuple[CapabilityFlag, ...] = ()
    at_ceiling: bool = False
    """True when the domain is already Established, so there is no higher rating
    to move to. Distinct from a low probability: the question does not apply."""

    @model_validator(mode="after")
    def _interval_is_ordered_and_containing(self) -> DomainImprovementProbability:
        """Require a well-formed conformal interval around the point estimate."""
        if self.masked_by and self.probability is not None:
            raise ValueError(
                f"domain {self.domain.value} is masked and must not carry a probability"
            )
        if self.lower is None or self.upper is None:
            return self
        if self.lower > self.upper:
            raise ValueError("prediction interval must be (lower, upper)")
        if self.probability is not None and not self.lower <= self.probability <= self.upper:
            raise ValueError("prediction interval must contain the point estimate")
        return self


class PredictionResult(AiOutputModel):
    """LumaSense Predict output for one participant at one horizon (build spec 2.7).

    The primary outcome is the probability of improvement in the overall
    communication level; per-domain improvement probabilities are secondary.
    """

    participant_code: ParticipantCode
    horizon: PredictionHorizon
    p_improve_overall: Probability | None
    overall_lower: Probability | None = None
    overall_upper: Probability | None = None
    domains: tuple[DomainImprovementProbability, ...] = Field(min_length=6, max_length=6)
    model_version: VersionString
    mode: str = Field(default="mock", pattern="^(mock|real)$")
    created_at: datetime | None = None

    @model_validator(mode="after")
    def _covers_every_domain_in_order(self) -> PredictionResult:
        """Require exactly the six domains, in canonical order."""
        found = tuple(entry.domain for entry in self.domains)
        if found != DOMAIN_ORDER:
            raise ValueError(
                "prediction must cover all six domains in canonical order "
                f"{[d.value for d in DOMAIN_ORDER]}, found {[d.value for d in found]}"
            )
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def disclaimer(self) -> str:
        """The verbatim disclaimer carried on every AI output (build spec 2.10)."""
        return DISCLAIMER

    @property
    def overall_confidence_band(self) -> str | None:
        """The confidence band label key for the overall improvement probability."""
        if self.p_improve_overall is None:
            return None
        return confidence_band(self.p_improve_overall)

    @property
    def is_low_confidence(self) -> bool:
        """Whether the overall prediction falls in the low-confidence band.

        The UI must show an explicit low-confidence warning when this is true.
        """
        return self.overall_confidence_band == "low"


class ReportSnapshot(AiOutputModel):
    """Everything the Communication Report renders, frozen at generation time.

    Stored alongside the PDF so a report can always be re-rendered exactly as it
    was issued, even after ratings are edited or models are retrained.
    """

    participant_code: ParticipantCode
    generated_at: datetime
    timepoint: Timepoint
    slp_ratings: DomainRatingSet | None = None
    slp_overall_level: OverallLevelEntry | None = None
    profile: ProfileResult | None = None
    predictions: tuple[PredictionResult, ...] = ()
    strengths: tuple[Domain, ...] = ()
    areas_requiring_support: tuple[Domain, ...] = ()
    intervention_priorities: tuple[Domain, ...] = Field(
        default=(),
        description=(
            "Domains surfaced under the verbatim heading "
            "'Suggested intervention priorities for SLP review'. Never prescriptive."
        ),
    )

    @model_validator(mode="after")
    def _strengths_and_gaps_are_disjoint(self) -> ReportSnapshot:
        """A domain cannot be both a strength and an area requiring support."""
        overlap = set(self.strengths) & set(self.areas_requiring_support)
        if overlap:
            raise ValueError(
                "a domain cannot be both a strength and an area requiring support: "
                f"{sorted(d.value for d in overlap)}"
            )
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def title(self) -> str:
        """The report title (build spec Section 6)."""
        return REPORT_TITLE

    @computed_field  # type: ignore[prop-decorator]
    @property
    def disclaimer(self) -> str:
        """The verbatim disclaimer carried on every report and PDF (build spec 2.10)."""
        return DISCLAIMER

    @computed_field  # type: ignore[prop-decorator]
    @property
    def intervention_priorities_title(self) -> str:
        """The verbatim, non-prescriptive priorities heading (build spec 2.11)."""
        return INTERVENTION_PRIORITIES_TITLE
