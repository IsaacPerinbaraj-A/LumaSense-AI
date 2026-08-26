"""LumaSense Predict - prognostic modelling (build spec 2.7, protocol 16-19).

Answers a different question from Profile. Profile asks *what does this pattern of
behaviour indicate now*; Predict asks *what outcome is associated with this
baseline pattern*.

The primary outcome is **change in the overall communication level** - level 2 to
level 3 at six months. Per-domain improvement probabilities are secondary. Both
come with conformal intervals, because a prognosis stated without uncertainty
invites more confidence than the evidence supports.

Input is the full baseline the protocol specifies: behavioural features, the six
SLP domain ratings, the overall level, and the clinical variables. The SLP ratings
are required rather than optional - the prognostic question is deliberately asked
from a clinically anchored starting point, not from behaviour alone.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from lumasense_shared import DOMAIN_ORDER, AnalysisMode, CapabilityFlag, Domain
from lumasense_shared.schemas import DomainImprovementProbability, PredictionResult

from ..contracts import FeatureVector, InsufficientEvidenceError, PredictionRequest
from ..engineering import (
    build_feature_vector,
    masked_domain_flags,
    with_domain_ratings,
    with_overall_level,
)
from ..ordinal import BinaryModel

#: A domain already at the ceiling cannot improve, so no probability is reported.
#: Predicting "40% chance of improvement" for a child already rated Established
#: would be incoherent.
CEILING_RATING = 3


@dataclass(frozen=True, slots=True)
class PredictModel:
    """The prognostic model bundle for one horizon.

    Attributes:
        version: bundle version, recorded on every result.
        horizon: ``m6`` or ``m12``.
        overall_model: P(the overall level rises).
        domain_models: P(this domain's rating rises), per domain.
        mode: ``mock`` for the shipped demo bundle, ``real`` for a trained one.
    """

    version: str
    horizon: str
    overall_model: BinaryModel
    domain_models: dict[Domain, BinaryModel]
    mode: str = AnalysisMode.MOCK.value

    def predict(self, request: PredictionRequest) -> PredictionResult:
        """Produce improvement probabilities for one participant at one horizon.

        Args:
            request: baseline features, SLP ratings, overall level and clinical
                variables.

        Returns:
            A validated :class:`PredictionResult` carrying the verbatim disclaimer.

        Raises:
            InsufficientEvidenceError: if the horizon does not match this bundle.
        """
        if request.horizon.value != self.horizon:
            raise InsufficientEvidenceError(
                f"this bundle predicts {self.horizon}, not {request.horizon.value}"
            )

        vector = build_feature_vector(request.feature_sets, request.baseline)
        vector = with_domain_ratings(vector, request.slp_ratings)
        vector = with_overall_level(vector, request.slp_overall_level.level)

        overall_probability = self.overall_model.probability(vector.values)
        overall_interval = self.overall_model.interval(vector.values)

        # A child already at the top level cannot rise further.
        if int(request.slp_overall_level.level) >= 5:
            overall_probability = None
            overall_interval = None

        domains = tuple(self._predict_domain(domain, vector, request) for domain in DOMAIN_ORDER)

        return PredictionResult(
            participant_code=request.participant_code,
            horizon=request.horizon,
            p_improve_overall=(
                round(overall_probability, 4) if overall_probability is not None else None
            ),
            overall_lower=round(overall_interval[0], 4) if overall_interval else None,
            overall_upper=round(overall_interval[1], 4) if overall_interval else None,
            domains=domains,
            model_version=self.version,
            mode=self.mode,
            created_at=datetime.now(UTC),
        )

    def _predict_domain(
        self,
        domain: Domain,
        vector: FeatureVector,
        request: PredictionRequest,
    ) -> DomainImprovementProbability:
        """Predict one domain's improvement probability, or report it as masked."""
        blocking = masked_domain_flags(domain, request.capabilities)
        if blocking:
            return DomainImprovementProbability(
                domain=domain,
                probability=None,
                masked_by=tuple(CapabilityFlag(flag) for flag in blocking),
            )

        current = request.slp_ratings.rating_for(domain)
        if int(current) >= CEILING_RATING:
            # Already Established: there is no higher rating to move to. Flagged
            # so the UI shows "already established" rather than an empty cell the
            # clinician has to interpret.
            return DomainImprovementProbability(domain=domain, probability=None, at_ceiling=True)

        model = self.domain_models[domain]
        probability = model.probability(vector.values)
        if probability is None:
            return DomainImprovementProbability(domain=domain, probability=None)

        interval = model.interval(vector.values)
        return DomainImprovementProbability(
            domain=domain,
            probability=round(probability, 4),
            lower=round(interval[0], 4) if interval else None,
            upper=round(interval[1], 4) if interval else None,
        )
