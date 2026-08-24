"""Value types crossing the ML boundary.

Free of any heavy dependency, so the API can describe a profiling request and read
its result without importing scikit-learn. The clinical result types themselves -
:class:`ProfileResult`, :class:`PredictionResult` - live in
``lumasense_shared.schemas`` and are shared with the API and the report renderer.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from lumasense_shared import (
    Domain,
    DomainRating,
    OverallLevel,
    PredictionHorizon,
    UnratedReason,
)
from lumasense_shared.masking import CapabilityProfile
from lumasense_shared.schemas import (
    BehaviouralFeatureSet,
    ClinicalBaseline,
    DomainRatingSet,
    OverallLevelEntry,
)


class MlError(RuntimeError):
    """A profiling or prediction request could not be served."""


class InsufficientEvidenceError(MlError):
    """Too little scoreable evidence to produce a clinically meaningful result.

    Raised rather than returning a confident-looking answer built from almost
    nothing. A participant with one usable recording out of five should be shown
    an empty state, not a profile.
    """


class ModelNotFoundError(MlError):
    """No model artifact is available for the requested version."""


@dataclass(frozen=True, slots=True)
class ProfileRequest:
    """Everything LumaSense Profile needs for one participant.

    Attributes:
        participant_code: pseudonymized code.
        feature_sets: the behavioural features from this session's recordings.
            Fewer than five is normal - a QC failure means that activity has no
            features yet - and the model reports lower confidence accordingly.
        baseline: the nine clinical variables and the six capability flags.
        session_id: which recording session this profile is for, for provenance.
    """

    participant_code: str
    feature_sets: tuple[BehaviouralFeatureSet, ...]
    baseline: ClinicalBaseline
    session_id: str | None = None

    @property
    def capabilities(self) -> CapabilityProfile:
        """The capability flags that govern masking for this participant."""
        return self.baseline.capability_flags.to_profile()


@dataclass(frozen=True, slots=True)
class PredictionRequest:
    """Everything LumaSense Predict needs for one participant at one horizon.

    Build spec 2.7: the prognostic input is the baseline behavioural features plus
    the six SLP domain ratings plus the overall level plus the clinical variables.
    The SLP ratings are required - the prognostic question is explicitly asked
    from a clinically anchored baseline, not from behaviour alone.
    """

    participant_code: str
    feature_sets: tuple[BehaviouralFeatureSet, ...]
    baseline: ClinicalBaseline
    slp_ratings: DomainRatingSet
    slp_overall_level: OverallLevelEntry
    horizon: PredictionHorizon

    @property
    def capabilities(self) -> CapabilityProfile:
        """The capability flags that govern masking for this participant."""
        return self.baseline.capability_flags.to_profile()


@dataclass(frozen=True, slots=True)
class FeatureVector:
    """A participant-level feature vector, ready for a model.

    Attributes:
        values: feature name to value. ``None`` means masked - the child could
            not physically demonstrate it - and is never imputed.
        masked_names: the names that are masked, for reporting and for the
            available-weight renormalisation the models apply.
        coverage: proportion of the declared features that carried a value.
        activities_present: how many of the five activities contributed.
    """

    values: dict[str, float | None]
    masked_names: tuple[str, ...] = ()
    coverage: float = 0.0
    activities_present: int = 0

    def scoreable(self) -> dict[str, float]:
        """Only the features that carry a value."""
        return {name: value for name, value in self.values.items() if value is not None}

    def is_masked(self, name: str) -> bool:
        """Whether one feature was masked for this participant."""
        return self.values.get(name, None) is None


@dataclass(frozen=True, slots=True)
class DomainPrediction:
    """One domain's predicted rating with its calibrated confidence."""

    domain: Domain
    rating: DomainRating | None
    confidence: float | None = None
    class_probabilities: tuple[float, ...] = ()
    unrated_reason: UnratedReason | None = None
    masked_by: tuple[str, ...] = ()
    evidence_features: int = 0


@dataclass(frozen=True, slots=True)
class OverallPrediction:
    """The overall communication level with its uncertainty band.

    Never an average of the domain ratings (build spec 2.3): a mean would hide the
    clinically meaningful pattern, so this comes from an ordinal classifier or
    from the pluggable clinical decision rule.
    """

    level: OverallLevel | None
    confidence: float | None = None
    class_probabilities: tuple[float, ...] = ()
    lower: OverallLevel | None = None
    upper: OverallLevel | None = None
    decided_by: str = "ordinal_model"


@dataclass(frozen=True, slots=True)
class TrainingExample:
    """One labelled participant, for fitting or evaluating a model."""

    participant_code: str
    features: FeatureVector
    domain_ratings: dict[Domain, DomainRating]
    overall_level: OverallLevel
    capabilities: CapabilityProfile
    followup_domain_ratings: dict[PredictionHorizon, dict[Domain, DomainRating]] = field(
        default_factory=dict
    )
    followup_overall_level: dict[PredictionHorizon, OverallLevel] = field(default_factory=dict)

    def improved_overall(self, horizon: PredictionHorizon) -> bool | None:
        """Whether the overall level rose by ``horizon``.

        Returns ``None`` when that follow-up has not been recorded, so an
        unobserved outcome is never silently treated as "did not improve".
        """
        later = self.followup_overall_level.get(horizon)
        if later is None:
            return None
        return int(later) > int(self.overall_level)

    def improved_domain(self, domain: Domain, horizon: PredictionHorizon) -> bool | None:
        """Whether one domain's rating rose by ``horizon``."""
        later = self.followup_domain_ratings.get(horizon, {}).get(domain)
        if later is None:
            return None
        return int(later) > int(self.domain_ratings[domain])
