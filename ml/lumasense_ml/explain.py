"""Explanations for the SLP (build spec Section 6, Profile tab).

The workspace shows "the top contributing behavioural factors in plain language".
Two things follow from that phrasing, and both are enforced here.

**Plain language, not SHAP values.** A clinician reading a profile needs to know
*what the model responded to*, not a signed float. So an attribution is rendered
as a sentence built from the feature's own clinical label - which already lives in
the shared spec and is already translated into Tamil - plus a direction.

**Contributions, not causes.** The wording is deliberately about what the model
weighed, never about what caused the child's communication. "The model weighed
this heavily" is defensible; "this is why your child is at level 2" is not, and
the disclaimer would not rescue it.

For a linear model, the exact Shapley value of a feature is its standardised
contribution ``w_i * z_i`` - no approximation needed, and no ``shap`` dependency
for the models that ship. The ``shap`` package is used in real mode for the
tree-based models, where the exact computation is not available in closed form.
"""

from __future__ import annotations

from dataclasses import dataclass

from lumasense_shared import FEATURES, Domain, DomainRating
from lumasense_shared.schemas import ExplanationFactor

from .contracts import FeatureVector
from .ordinal import BinaryModel, OrdinalModel

#: How many factors the Profile tab shows per domain. Enough to see a pattern,
#: few enough to read at a glance.
TOP_FACTORS = 4

#: Contributions below this share of the largest are noise, not signal.
MIN_RELATIVE_MAGNITUDE = 0.15


@dataclass(frozen=True, slots=True)
class Attribution:
    """One feature's signed contribution to a prediction."""

    feature_key: str
    contribution: float
    value: float

    @property
    def magnitude(self) -> float:
        """Absolute contribution."""
        return abs(self.contribution)

    @property
    def direction(self) -> str:
        """Whether this factor pushed the prediction up or down."""
        return "increases" if self.contribution >= 0 else "decreases"


def attribute(
    model: OrdinalModel | BinaryModel,
    vector: FeatureVector,
) -> list[Attribution]:
    """Compute each available feature's contribution to the linear predictor.

    For a linear model this *is* the Shapley value, exactly: the contribution of
    feature ``i`` is ``w_i * z_i``, and they sum to the score less the intercept.

    Masked features are absent from the result rather than present with a zero
    contribution. A zero would read as "this behaviour did not matter", when the
    truth is "this behaviour could not be observed".
    """
    attributions: list[Attribution] = []
    for name, weight, mean, scale in zip(
        model.feature_names, model.weights, model.means, model.scales, strict=True
    ):
        value = vector.values.get(name)
        if value is None:
            continue
        standardised = (float(value) - mean) / (scale if scale else 1.0)
        attributions.append(
            Attribution(
                feature_key=name,
                contribution=weight * standardised,
                value=float(value),
            )
        )
    return sorted(attributions, key=lambda a: a.magnitude, reverse=True)


def explain_domain(
    domain: Domain,
    model: OrdinalModel,
    vector: FeatureVector,
    predicted: DomainRating | None,
    limit: int = TOP_FACTORS,
) -> tuple[ExplanationFactor, ...]:
    """Render the top contributing factors for one domain.

    Returns an empty tuple when the domain was masked or not rated: there is
    nothing to explain about a rating that was not produced, and offering an
    explanation anyway would imply one was.
    """
    if predicted is None:
        return ()

    attributions = [
        a
        for a in attribute(model, vector)
        if a.feature_key in FEATURES  # clinical and session features are not behaviours
    ]
    if not attributions:
        return ()

    largest = attributions[0].magnitude or 1.0
    factors: list[ExplanationFactor] = []
    for attribution in attributions[:limit]:
        relative = attribution.magnitude / largest
        if relative < MIN_RELATIVE_MAGNITUDE:
            break
        factors.append(
            ExplanationFactor(
                feature_key=attribution.feature_key,
                plain_language=phrase_for(attribution),
                direction=attribution.direction,
                magnitude=round(min(1.0, relative), 3),
            )
        )
    del domain
    return tuple(factors)


def phrase_for(attribution: Attribution) -> str:
    """Render one attribution as a clinician-readable sentence.

    Built from the feature's own label in the shared spec, so the wording stays in
    step with the clinical model and inherits its Tamil translation rather than
    inventing a second vocabulary the translators never saw.
    """
    info = FEATURES.get(attribution.feature_key)
    if info is None:  # pragma: no cover - attribute() filters these out
        return attribution.feature_key

    label = info.label[0].lower() + info.label[1:]
    measured = _format_value(attribution.value, info.kind.value)
    weighed = "toward a higher rating" if attribution.contribution >= 0 else "toward a lower rating"
    return f"The model weighed {label} ({measured}) {weighed}."


def _format_value(value: float, kind: str) -> str:
    """Render a measurement with the unit its kind implies."""
    if kind == "boolean":
        return "observed" if value else "not observed"
    if kind in {"duration_s", "latency_s"}:
        return f"{value:.1f} s"
    if kind in {"ratio", "consistency", "similarity", "index"}:
        return f"{value:.0%}"
    if kind == "rate_per_min":
        return f"{value:.1f} per minute"
    if kind == "ordinal":
        return f"level {int(value)}"
    return f"{value:.0f}"


def explain_prediction(
    model: BinaryModel,
    vector: FeatureVector,
    limit: int = TOP_FACTORS,
) -> tuple[ExplanationFactor, ...]:
    """Render the top factors behind an improvement probability.

    Phrased about the prediction, never about the child's prospects. "The model
    weighed X" is a statement about the model; "your child is likely to improve
    because of X" is a clinical claim this system is not entitled to make.
    """
    attributions = [a for a in attribute(model, vector) if a.feature_key in FEATURES]
    if not attributions:
        return ()

    largest = attributions[0].magnitude or 1.0
    factors: list[ExplanationFactor] = []
    for attribution in attributions[:limit]:
        relative = attribution.magnitude / largest
        if relative < MIN_RELATIVE_MAGNITUDE:
            break
        factors.append(
            ExplanationFactor(
                feature_key=attribution.feature_key,
                plain_language=phrase_for(attribution),
                direction=attribution.direction,
                magnitude=round(min(1.0, relative), 3),
            )
        )
    return tuple(factors)


def shap_values(model: object, matrix: object) -> object:  # pragma: no cover - real mode only
    """Compute SHAP values for a tree-based model.

    Only used in real mode, for the gradient-boosted alternatives to the linear
    models. The linear models that ship need no approximation - see
    :func:`attribute` - so ``shap`` is never imported on the dev laptop.

    Args:
        model: a fitted tree ensemble.
        matrix: the feature matrix to explain.

    Returns:
        The SHAP values, as returned by ``shap.TreeExplainer``.
    """
    import shap  # Heavy: real mode only.

    explainer = shap.TreeExplainer(model)
    return explainer.shap_values(matrix)
