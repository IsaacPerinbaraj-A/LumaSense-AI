"""LumaSense Profile - behavioural features to a six-domain communication profile.

One ordinal model per domain, predicting the 0-3 rating with a calibrated
confidence, plus the overall communication level from a pluggable strategy.

Two rules from the build spec are enforced here rather than left to the UI:

* **2.6** - a domain with no scoreable evidence is reported as masked, with the
  responsible capability flags, and carries no rating and no confidence.
* **2.3** - the overall level is never the mean of the domain ratings.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from lumasense_shared import (
    DOMAIN_ORDER,
    AnalysisMode,
    CapabilityFlag,
    Domain,
    DomainRating,
    UnratedReason,
)
from lumasense_shared.masking import CapabilityProfile
from lumasense_shared.schemas import DomainProfileResult, ProfileResult

from ..contracts import (
    DomainPrediction,
    FeatureVector,
    InsufficientEvidenceError,
    ProfileRequest,
)
from ..engineering import build_feature_vector, evidence_count, masked_domain_flags
from ..explain import explain_domain
from ..ordinal import OrdinalModel
from .overall import ClinicalDecisionRule, OverallLevelStrategy

#: Below this many contributing features, a domain rating is not reported.
#: A rating derived from one or two measurements would be presented with the same
#: visual weight as one derived from twenty, which would mislead the clinician.
MIN_DOMAIN_EVIDENCE = 3

#: At least this many of the five activities must have produced features.
#: One usable recording cannot support a six-domain profile.
MIN_ACTIVITIES = 2


@dataclass(frozen=True, slots=True)
class ProfileModel:
    """The full LumaSense Profile model bundle.

    Attributes:
        version: bundle version, recorded on every result.
        domain_models: one ordinal model per domain.
        overall_strategy: how the overall level is decided.
        mode: ``mock`` for the shipped demo bundle, ``real`` for a trained one.
    """

    version: str
    domain_models: dict[Domain, OrdinalModel]
    overall_strategy: OverallLevelStrategy
    mode: str = AnalysisMode.MOCK.value

    def profile(self, request: ProfileRequest) -> ProfileResult:
        """Produce the six-domain profile and the overall level.

        Args:
            request: the session's feature sets plus the clinical baseline.

        Returns:
            A validated :class:`ProfileResult`, carrying the verbatim disclaimer.

        Raises:
            InsufficientEvidenceError: if too few activities produced features.
                The workspace shows an empty state rather than a thin profile.
        """
        if len(request.feature_sets) < MIN_ACTIVITIES:
            raise InsufficientEvidenceError(
                f"{request.participant_code}: {len(request.feature_sets)} analysed recording(s); "
                f"at least {MIN_ACTIVITIES} are needed for a six-domain profile"
            )

        vector = build_feature_vector(request.feature_sets, request.baseline)
        capabilities = request.capabilities

        predictions: dict[Domain, DomainPrediction] = {
            domain: self._predict_domain(domain, vector, capabilities) for domain in DOMAIN_ORDER
        }

        overall = self.overall_strategy.decide(
            {domain: prediction.rating for domain, prediction in predictions.items()},
            vector,
        )

        domain_results = tuple(
            DomainProfileResult(
                domain=domain,
                rating=prediction.rating,
                confidence=prediction.confidence,
                unrated_reason=prediction.unrated_reason,
                masked_by=tuple(CapabilityFlag(flag) for flag in prediction.masked_by),
                masked_feature_keys=tuple(
                    name for name in vector.masked_names if _contributes_to(name, domain)
                ),
                explanation=explain_domain(
                    domain=domain,
                    model=self.domain_models[domain],
                    vector=vector,
                    predicted=prediction.rating,
                ),
            )
            for domain, prediction in predictions.items()
        )

        band = (
            (overall.lower, overall.upper)
            if overall.lower is not None and overall.upper is not None
            else None
        )

        return ProfileResult(
            participant_code=request.participant_code,
            domains=domain_results,
            overall_level=overall.level,
            overall_confidence=overall.confidence,
            overall_uncertainty_band=band,
            capability_flags=request.baseline.capability_flags,
            model_version=self.version,
            mode=self.mode,
            created_at=datetime.now(UTC),
        )

    def _predict_domain(
        self,
        domain: Domain,
        vector: FeatureVector,
        capabilities: CapabilityProfile,
    ) -> DomainPrediction:
        """Predict one domain, or report why it carries no rating."""
        blocking = masked_domain_flags(domain, capabilities)
        if blocking:
            # Every contributing feature is masked: the domain cannot be rated,
            # and the UI shows "Not physically demonstrable" instead of a score.
            return DomainPrediction(
                domain=domain,
                rating=None,
                unrated_reason=UnratedReason.MASKED,
                masked_by=blocking,
            )

        evidence = evidence_count(vector, domain)
        if evidence < MIN_DOMAIN_EVIDENCE:
            # Actionable, unlike masking: more usable recordings would fix it.
            return DomainPrediction(
                domain=domain,
                rating=None,
                unrated_reason=UnratedReason.INSUFFICIENT_EVIDENCE,
                evidence_features=evidence,
            )

        model = self.domain_models[domain]
        predicted, confidence, probabilities = model.predict(vector.values)
        if predicted is None:
            # Too much of this domain's weight mass was masked to trust a score.
            return DomainPrediction(
                domain=domain,
                rating=None,
                unrated_reason=UnratedReason.INSUFFICIENT_EVIDENCE,
                evidence_features=evidence,
            )

        return DomainPrediction(
            domain=domain,
            rating=DomainRating(predicted),
            confidence=round(confidence, 3),
            class_probabilities=tuple(round(p, 4) for p in probabilities),
            evidence_features=evidence,
        )


def _contributes_to(feature_name: str, domain: Domain) -> bool:
    """Whether a feature name contributes to a domain."""
    from lumasense_shared import FEATURES

    info = FEATURES.get(feature_name)
    return info is not None and domain in info.domains


def default_overall_strategy(uses_aac: bool = False) -> OverallLevelStrategy:
    """The overall-level strategy used until a model is validated against it.

    The clinical decision rule is the default deliberately. Build spec 2.3 leaves
    the choice open pending validation, and a transparent rule an SLP can read and
    challenge is the safer starting point for the number that headlines the report.
    """
    return ClinicalDecisionRule(uses_aac=uses_aac)
