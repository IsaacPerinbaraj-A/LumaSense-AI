"""Fit the shipped demo models, in pure Python.

The demo bundle is fitted here rather than by scikit-learn so that the artifacts
committed to the repository are transparent JSON, reproducible on any machine, and
loadable without a heavy dependency.

The estimator is deliberately simple and honest about it: standardise, fit weights
by regularised correlation with the target, then place the ordinal cut points at
the empirical class boundaries of the resulting score. That is not a maximum
likelihood fit - :mod:`lumasense_ml.profile.train` uses ``mord.LogisticAT`` for
that, on the workspace PC, and writes a bundle in the same format.

What matters is that both produce the *same artifact shape*, so the serving path
is identical whether the weights came from here or from mord. The demo bundle
exists so the dashboard shows meaningful output before real data exists; it is
labelled ``mock`` in every result it produces and must never be presented as a
validated model.

Masked features are excluded from every statistic. A feature masked for a child is
absent from that child's contribution to the mean, the variance and the
correlation, so the fitted statistics describe the population that could actually
demonstrate the behaviour.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

from .contracts import FeatureVector
from .ordinal import BinaryModel, OrdinalModel, sigmoid

#: Ridge-style shrinkage. Keeps a feature observed in only a handful of children
#: from dominating, which matters here because masking makes the effective sample
#: size differ per feature.
RIDGE = 6.0

#: A feature must be present for this many participants to earn a weight.
MIN_OBSERVATIONS = 8

#: How many features a prognostic model keeps.
#:
#: The prognostic signal is weak and spread thinly. Fitting across all ~130
#: features dilutes it: the rescaling that gives the score a usable spread
#: amplifies 110 near-zero noise weights alongside the 20 informative ones, and
#: the result discriminates no better than the base rate. Keeping only the
#: strongest features concentrates what signal exists.
#:
#: Profile models are not selected this way - their signal is strong and
#: broad, and dropping features there would cost accuracy and make the
#: explanations thinner than the evidence warrants.
PROGNOSTIC_FEATURE_LIMIT = 20


@dataclass(frozen=True, slots=True)
class Standardisation:
    """Per-feature mean and scale, computed over the unmasked values only."""

    means: tuple[float, ...]
    scales: tuple[float, ...]
    counts: tuple[int, ...]


def standardise(
    feature_names: tuple[str, ...],
    vectors: list[FeatureVector],
) -> Standardisation:
    """Compute mean and standard deviation per feature, ignoring masked values."""
    means: list[float] = []
    scales: list[float] = []
    counts: list[int] = []

    for name in feature_names:
        observed = [float(value) for v in vectors if (value := v.values.get(name)) is not None]
        if not observed:
            means.append(0.0)
            scales.append(1.0)
            counts.append(0)
            continue
        mean = sum(observed) / len(observed)
        variance = sum((x - mean) ** 2 for x in observed) / max(1, len(observed) - 1)
        means.append(mean)
        scales.append(math.sqrt(variance) or 1.0)
        counts.append(len(observed))

    return Standardisation(tuple(means), tuple(scales), tuple(counts))


def _weights_from_correlation(
    feature_names: tuple[str, ...],
    vectors: list[FeatureVector],
    targets: list[float],
    stats: Standardisation,
) -> tuple[float, ...]:
    """Fit one weight per feature from its shrunk correlation with the target.

    Shrinkage is by observation count, so a feature that survived masking for only
    a few children contributes proportionally less. That is the right behaviour
    here: pointing is masked for every child with a motor limitation, and its
    weight should reflect the sub-population it was actually measured in.
    """
    target_mean = sum(targets) / len(targets) if targets else 0.0
    target_sd = (
        math.sqrt(sum((t - target_mean) ** 2 for t in targets) / max(1, len(targets) - 1)) or 1.0
    )

    weights: list[float] = []
    for index, name in enumerate(feature_names):
        pairs = [
            (float(value), t)
            for v, t in zip(vectors, targets, strict=True)
            if (value := v.values.get(name)) is not None
        ]
        if len(pairs) < MIN_OBSERVATIONS:
            weights.append(0.0)
            continue

        mean, scale = stats.means[index], stats.scales[index]
        covariance = sum(
            ((x - mean) / scale) * ((t - target_mean) / target_sd) for x, t in pairs
        ) / len(pairs)
        # Shrink toward zero by the effective sample size.
        weights.append(covariance * len(pairs) / (len(pairs) + RIDGE))

    return tuple(weights)


#: Target standard deviation of the linear score across the training cohort.
#:
#: Summing ~130 correlation weights produces a score with an arbitrary spread.
#: Left alone it saturates the link function and reports confidences of 0.999;
#: shrunk too far it regresses every child toward the middle class. Neither is a
#: free choice, so this value is **tuned against a stated criterion**: the mean
#: reported confidence should match the model's observed accuracy on held-out
#: data.
#:
#: Measured on a 200-participant held-out synthetic cohort:
#:
#:     SD    exact   within-1   mean confidence   gap
#:     1.4   57.3%     95.7%         0.508       -0.065
#:     2.5   74.4%     99.7%         0.601       -0.143
#:     4.0   75.2%     99.8%         0.713       -0.039
#:     4.5   75.2%     99.8%         0.738       -0.014
#:     6.5   75.2%     99.8%         0.814       +0.062
#:
#: 4.5 sits at the accuracy plateau with the confidence gap near zero and very
#: slightly negative - a model that is marginally *under*-confident, which is the
#: safer direction for clinical decision support.
#:
#: Re-tune with ml/tune_calibration.py whenever the feature schema changes.
TARGET_SCORE_SD = 4.5


def _score_all(
    feature_names: tuple[str, ...],
    weights: tuple[float, ...],
    stats: Standardisation,
    vectors: list[FeatureVector],
) -> list[float]:
    """Score every training vector, with the same masking correction as serving."""
    return [_raw_score(feature_names, weights, stats, vector.values) for vector in vectors]


def _rescale(
    weights: tuple[float, ...], scores: list[float], target_sd: float
) -> tuple[float, ...]:
    """Scale weights so the linear score has the target spread.

    Purely a change of units on the score: it cannot change the ranking of
    participants, only how sharply the link function turns that ranking into
    probabilities.
    """
    if len(scores) < 2:
        return weights
    mean = sum(scores) / len(scores)
    sd = math.sqrt(sum((s - mean) ** 2 for s in scores) / (len(scores) - 1))
    if sd <= 1e-9:
        return weights
    factor = target_sd / sd
    return tuple(w * factor for w in weights)


def _platt_calibrate(
    scores: list[float],
    targets: list[bool],
    iterations: int = 60,
) -> tuple[float, float]:
    """Fit ``P = sigmoid(a * score + b)`` by gradient ascent on the log-likelihood.

    Platt scaling. Without it the raw score is an uncalibrated ranking, and
    feeding it straight through a logistic turns a good ranking into badly
    calibrated probabilities - which for a prognostic number shown to a clinician
    is worse than useless.
    """
    if not scores:
        return 1.0, 0.0

    positives = sum(1 for t in targets if t)
    base = min(0.97, max(0.03, positives / len(targets)))
    a, b = 1.0, math.log(base / (1.0 - base))
    learning_rate = 0.5 / max(1.0, len(scores) ** 0.5)

    for _ in range(iterations):
        grad_a = grad_b = 0.0
        for score, target in zip(scores, targets, strict=True):
            predicted = sigmoid(a * score + b)
            error = (1.0 if target else 0.0) - predicted
            grad_a += error * score
            grad_b += error
        a += learning_rate * grad_a / len(scores) * 10.0
        b += learning_rate * grad_b / len(scores) * 10.0

    return a, b


def fit_ordinal(
    name: str,
    version: str,
    feature_names: tuple[str, ...],
    vectors: list[FeatureVector],
    targets: list[int],
    classes: tuple[int, ...],
) -> OrdinalModel:
    """Fit a proportional-odds model and place its cut points empirically.

    The thresholds are set so the predicted class distribution matches the
    observed one. That is what keeps the model calibrated on an imbalanced cohort:
    without it, a cohort where most children are Emerging would produce a model
    that predicts Emerging for everyone and looks accurate while saying nothing.

    Raises:
        ValueError: if there are no training examples.
    """
    if not vectors:
        raise ValueError(f"{name}: cannot fit with no training examples")

    stats = standardise(feature_names, vectors)
    weights = _weights_from_correlation(feature_names, vectors, [float(t) for t in targets], stats)

    # Rescale before placing the cut points, so the class probabilities have a
    # believable spread rather than saturating at 0 and 1.
    weights = _rescale(weights, _score_all(feature_names, weights, stats, vectors), TARGET_SCORE_SD)
    scores = _score_all(feature_names, weights, stats, vectors)
    thresholds = _empirical_thresholds(scores, targets, classes)

    return OrdinalModel(
        name=name,
        version=version,
        classes=classes,
        feature_names=feature_names,
        weights=weights,
        thresholds=thresholds,
        means=stats.means,
        scales=stats.scales,
    )


def _raw_score(
    feature_names: tuple[str, ...],
    weights: tuple[float, ...],
    stats: Standardisation,
    values: Mapping[str, float | None],
) -> float:
    """Score used during fitting, with the same masking correction as serving."""
    total = 0.0
    available = 0.0
    for index, name in enumerate(feature_names):
        value = values.get(name)
        if value is None:
            continue
        standardised = (float(value) - stats.means[index]) / (stats.scales[index] or 1.0)
        total += weights[index] * standardised
        available += abs(weights[index])
    mass = sum(abs(w) for w in weights) or 1.0
    ratio = available / mass
    return total / ratio if ratio > 0 else 0.0


def _empirical_thresholds(
    scores: list[float],
    targets: list[int],
    classes: tuple[int, ...],
) -> tuple[float, ...]:
    """Place cut points at the empirical quantiles of the observed class mix."""
    ordered = sorted(scores)
    if not ordered:  # pragma: no cover - guarded by fit_ordinal
        return tuple(float(i) for i in range(len(classes) - 1))

    total = len(targets) or 1
    thresholds: list[float] = []
    for class_value in classes[:-1]:
        # The cut point between class k and k+1 sits at the score quantile
        # matching the share of the cohort rated at or below k.
        share = sum(1 for t in targets if t <= class_value) / total
        index = min(len(ordered) - 1, max(0, int(share * len(ordered)) - 1))
        thresholds.append(ordered[index])

    # Enforce strictly ascending cut points; ties collapse a class entirely.
    ascending: list[float] = []
    for value in thresholds:
        if ascending and value <= ascending[-1]:
            ascending.append(ascending[-1] + 1e-3)
        else:
            ascending.append(value)
    return tuple(ascending)


def _select_top(weights: tuple[float, ...], limit: int) -> tuple[float, ...]:
    """Zero every weight outside the ``limit`` largest by magnitude."""
    if limit <= 0 or limit >= len(weights):
        return weights
    ranked = sorted(range(len(weights)), key=lambda i: abs(weights[i]), reverse=True)
    keep = set(ranked[:limit])
    return tuple(w if i in keep else 0.0 for i, w in enumerate(weights))


def fit_binary(
    name: str,
    version: str,
    feature_names: tuple[str, ...],
    vectors: list[FeatureVector],
    targets: list[bool],
    calibration_split: float = 0.2,
) -> BinaryModel:
    """Fit a logistic model and calibrate a conformal interval on held-out data.

    The interval half-width is the empirical quantile of absolute residuals on the
    held-out split, so a poorly fitting model reports a wide band rather than a
    tight one around a bad estimate. That is the honest behaviour for a prognosis.

    Raises:
        ValueError: if there are no training examples.
    """
    if not vectors:
        raise ValueError(f"{name}: cannot fit with no training examples")

    # Three splits, because each step must not see the data that judged it:
    # weights are fitted on the first, the probability calibration on the second,
    # and the conformal interval width on the third. Calibrating on the fitting
    # split produces an overfitted slope and a biased intercept - which shows up
    # as a model that systematically under-predicts on new participants.
    fit_end = max(1, int(len(vectors) * (1 - calibration_split * 2)))
    calibrate_end = max(fit_end + 1, int(len(vectors) * (1 - calibration_split)))

    fit_vectors, fit_targets = vectors[:fit_end], targets[:fit_end]
    calibrate_vectors = vectors[fit_end:calibrate_end]
    calibrate_targets = targets[fit_end:calibrate_end]
    conformal_vectors, conformal_targets = vectors[calibrate_end:], targets[calibrate_end:]

    stats = standardise(feature_names, fit_vectors)
    numeric = [1.0 if t else 0.0 for t in fit_targets]
    weights = _weights_from_correlation(feature_names, fit_vectors, numeric, stats)

    # Normalise the score's spread, then Platt-scale it into probabilities on the
    # held-out split. The correlation weights give a usable *ranking*; without
    # this step that ranking becomes badly calibrated probabilities, which score
    # worse than simply predicting the base rate.
    weights = _select_top(weights, PROGNOSTIC_FEATURE_LIMIT)
    weights = _rescale(
        weights, _score_all(feature_names, weights, stats, fit_vectors), TARGET_SCORE_SD
    )
    calibration_scores = _score_all(feature_names, weights, stats, calibrate_vectors)
    slope, intercept = _platt_calibrate(calibration_scores, calibrate_targets)
    weights = tuple(w * slope for w in weights)

    model = BinaryModel(
        name=name,
        version=version,
        feature_names=feature_names,
        weights=weights,
        intercept=intercept,
        means=stats.means,
        scales=stats.scales,
    )

    residuals: list[float] = []
    for vector, target in zip(conformal_vectors, conformal_targets, strict=True):
        probability = model.probability(vector.values)
        if probability is not None:
            residuals.append(abs((1.0 if target else 0.0) - probability))

    quantile = _quantile(residuals, 0.8) if residuals else 0.25
    return BinaryModel(
        name=model.name,
        version=model.version,
        feature_names=model.feature_names,
        weights=model.weights,
        intercept=model.intercept,
        means=model.means,
        scales=model.scales,
        calibration_quantile=round(quantile, 6),
    )


def _quantile(values: list[float], q: float) -> float:
    """Empirical quantile of a list."""
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(q * len(ordered))))
    return ordered[index]
