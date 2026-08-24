"""Pure-Python ordinal regression: scoring, serialisation and masking.

The clinical targets are ordinal, not categorical. A domain rating of 0, 1, 2, 3
is ordered - predicting 3 when the truth is 0 is a worse error than predicting 1 -
and a plain multiclass classifier throws that ordering away. So both LumaSense
Profile and LumaSense Predict use the proportional-odds model:

    P(y <= k) = sigmoid(theta_k - w.x)

with ascending cut points ``theta``. This is the same model ``mord.LogisticAT``
fits; training happens there, and the fitted coefficients are serialised here as
plain JSON.

Why plain JSON rather than a pickle:

* a pickle is arbitrary code execution on load, and these artifacts ship in the
  repository so the dashboard has something to show before real data exists;
* a JSON artifact is reviewable and diffable, so a change in clinical behaviour
  shows up in a pull request rather than as a changed binary blob;
* scoring needs no scikit-learn, so the demo models run anywhere the rest of mock
  mode runs.

**Masking (build spec 2.6).** A masked feature is dropped from the dot product,
never imputed. The score is then renormalised by the weight mass that was actually
available - see :meth:`OrdinalModel.score` for why that is the right correction
rather than substituting a population mean.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: Below this share of available weight mass, a prediction is not trustworthy.
#: A child with almost every contributing feature masked must produce an empty
#: state, not a confident-looking rating built from one measurement.
MIN_AVAILABLE_WEIGHT_RATIO = 0.25


def sigmoid(x: float) -> float:
    """Numerically stable logistic function."""
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-min(x, 60.0)))
    exp_x = math.exp(max(x, -60.0))
    return exp_x / (1.0 + exp_x)


@dataclass(frozen=True, slots=True)
class ScoreResult:
    """The linear predictor and how much evidence went into it."""

    score: float
    available_features: int
    available_weight_ratio: float

    @property
    def is_sufficient(self) -> bool:
        """Whether enough weight mass survived masking to trust the score."""
        return self.available_weight_ratio >= MIN_AVAILABLE_WEIGHT_RATIO


@dataclass(frozen=True, slots=True)
class OrdinalModel:
    """A serialisable proportional-odds ordinal model.

    Attributes:
        name: what this model predicts, for example ``domain.requesting``.
        version: model version, recorded on every result it produces.
        classes: the ordered class values, for example ``(0, 1, 2, 3)``.
        feature_names: the features this model reads, in weight order.
        weights: one coefficient per feature, on the standardised scale.
        thresholds: ``len(classes) - 1`` ascending cut points.
        means, scales: standardisation statistics from the training set.
    """

    name: str
    version: str
    classes: tuple[int, ...]
    feature_names: tuple[str, ...]
    weights: tuple[float, ...]
    thresholds: tuple[float, ...]
    means: tuple[float, ...]
    scales: tuple[float, ...]

    def __post_init__(self) -> None:
        """Reject a structurally invalid model."""
        n = len(self.feature_names)
        if not (len(self.weights) == len(self.means) == len(self.scales) == n):
            raise ValueError(f"{self.name}: weights, means and scales must match feature_names")
        if len(self.thresholds) != len(self.classes) - 1:
            raise ValueError(
                f"{self.name}: expected {len(self.classes) - 1} thresholds, "
                f"found {len(self.thresholds)}"
            )
        if list(self.thresholds) != sorted(self.thresholds):
            raise ValueError(f"{self.name}: thresholds must be ascending")
        if list(self.classes) != sorted(self.classes):
            raise ValueError(f"{self.name}: classes must be ascending")

    @property
    def total_weight_mass(self) -> float:
        """Sum of absolute coefficients, the denominator for masking correction."""
        return sum(abs(w) for w in self.weights) or 1.0

    def score(self, values: Mapping[str, float | None]) -> ScoreResult:
        """Compute the linear predictor, skipping masked features.

        A masked feature is **dropped**, not imputed. Dropping alone would
        systematically shrink the score toward the intercept, which would push
        every child with a motor or sensory limitation toward the middle of the
        scale - the exact artefact build spec 2.6 exists to prevent. So the score
        is scaled by the ratio of total to available weight mass.

        That correction says: score this child on the evidence they *can* produce,
        on the same scale as everyone else. Substituting a population mean would
        instead say: assume this child is average on everything they cannot
        physically do, which is a claim the data does not support.

        Args:
            values: feature name to value; ``None`` means masked.

        Returns:
            The score, the number of features that contributed, and the share of
            weight mass that was available.
        """
        total = 0.0
        available_mass = 0.0
        available_count = 0

        for name, weight, mean, scale in zip(
            self.feature_names, self.weights, self.means, self.scales, strict=True
        ):
            value = values.get(name)
            if value is None:
                continue
            standardised = (float(value) - mean) / (scale if scale else 1.0)
            total += weight * standardised
            available_mass += abs(weight)
            available_count += 1

        ratio = available_mass / self.total_weight_mass
        corrected = total / ratio if ratio > 0 else 0.0
        return ScoreResult(
            score=corrected,
            available_features=available_count,
            available_weight_ratio=ratio,
        )

    def class_probabilities(self, values: Mapping[str, float | None]) -> tuple[float, ...]:
        """Return P(y = k) for each class, in class order."""
        score = self.score(values).score
        cumulative = [sigmoid(theta - score) for theta in self.thresholds]
        probabilities: list[float] = []
        previous = 0.0
        for cumulative_probability in cumulative:
            probabilities.append(max(0.0, cumulative_probability - previous))
            previous = cumulative_probability
        probabilities.append(max(0.0, 1.0 - previous))

        total = sum(probabilities) or 1.0
        return tuple(p / total for p in probabilities)

    def predict(
        self, values: Mapping[str, float | None]
    ) -> tuple[int | None, float, tuple[float, ...]]:
        """Predict the class, its calibrated confidence, and the full distribution.

        Returns ``(None, 0.0, ())`` when too much of the model's weight mass was
        masked - the caller must then report the target as not physically
        demonstrable rather than guessing.
        """
        result = self.score(values)
        if not result.is_sufficient:
            return None, 0.0, ()

        probabilities = self.class_probabilities(values)
        best = max(range(len(probabilities)), key=lambda i: probabilities[i])
        return self.classes[best], probabilities[best], probabilities

    def interval(
        self,
        values: Mapping[str, float | None],
        coverage: float = 0.8,
    ) -> tuple[int, int] | None:
        """Return the smallest contiguous class interval covering ``coverage``.

        An ordinal analogue of a conformal prediction set: because the classes are
        ordered, a contiguous band is the clinically meaningful statement -
        "somewhere between level 2 and level 3" - rather than an arbitrary set.
        """
        probabilities = self.class_probabilities(values)
        if not probabilities or not self.score(values).is_sufficient:
            return None

        best_span: tuple[int, int] | None = None
        for low in range(len(probabilities)):
            mass = 0.0
            for high in range(low, len(probabilities)):
                mass += probabilities[high]
                if mass >= coverage:
                    if best_span is None or (high - low) < (best_span[1] - best_span[0]):
                        best_span = (low, high)
                    break

        if best_span is None:
            return self.classes[0], self.classes[-1]
        return self.classes[best_span[0]], self.classes[best_span[1]]

    # -- serialisation ---------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation, rounded for stable diffs."""
        return {
            "name": self.name,
            "version": self.version,
            "kind": "ordinal_proportional_odds",
            "classes": list(self.classes),
            "feature_names": list(self.feature_names),
            "weights": [round(w, 6) for w in self.weights],
            "thresholds": [round(t, 6) for t in self.thresholds],
            "means": [round(m, 6) for m in self.means],
            "scales": [round(s, 6) for s in self.scales],
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> OrdinalModel:
        """Rebuild a model from its serialised form.

        Raises:
            ValueError: if the payload is not an ordinal model or is malformed.
        """
        kind = payload.get("kind")
        if kind != "ordinal_proportional_odds":
            raise ValueError(f"expected an ordinal model, found kind={kind!r}")
        return cls(
            name=str(payload["name"]),
            version=str(payload["version"]),
            classes=tuple(int(c) for c in payload["classes"]),
            feature_names=tuple(str(f) for f in payload["feature_names"]),
            weights=tuple(float(w) for w in payload["weights"]),
            thresholds=tuple(float(t) for t in payload["thresholds"]),
            means=tuple(float(m) for m in payload["means"]),
            scales=tuple(float(s) for s in payload["scales"]),
        )


@dataclass(frozen=True, slots=True)
class BinaryModel:
    """A serialisable logistic model, for the improvement probabilities.

    LumaSense Predict asks a yes/no question - will this domain improve by six
    months - so it is binary rather than ordinal. Masking is handled exactly as in
    :class:`OrdinalModel`.
    """

    name: str
    version: str
    feature_names: tuple[str, ...]
    weights: tuple[float, ...]
    intercept: float
    means: tuple[float, ...]
    scales: tuple[float, ...]
    calibration_quantile: float = 0.0
    """Half-width of the conformal interval, from held-out calibration."""

    def __post_init__(self) -> None:
        """Reject a structurally invalid model."""
        n = len(self.feature_names)
        if not (len(self.weights) == len(self.means) == len(self.scales) == n):
            raise ValueError(f"{self.name}: weights, means and scales must match feature_names")

    @property
    def total_weight_mass(self) -> float:
        """Sum of absolute coefficients."""
        return sum(abs(w) for w in self.weights) or 1.0

    def score(self, values: Mapping[str, float | None]) -> ScoreResult:
        """Linear predictor with the same masking correction as the ordinal model."""
        total = self.intercept
        available_mass = 0.0
        available_count = 0

        for name, weight, mean, scale in zip(
            self.feature_names, self.weights, self.means, self.scales, strict=True
        ):
            value = values.get(name)
            if value is None:
                continue
            standardised = (float(value) - mean) / (scale if scale else 1.0)
            total += weight * standardised
            available_mass += abs(weight)
            available_count += 1

        ratio = available_mass / self.total_weight_mass
        if ratio > 0:
            total = self.intercept + (total - self.intercept) / ratio
        return ScoreResult(
            score=total,
            available_features=available_count,
            available_weight_ratio=ratio,
        )

    def probability(self, values: Mapping[str, float | None]) -> float | None:
        """Calibrated probability, or ``None`` when too much was masked."""
        result = self.score(values)
        if not result.is_sufficient:
            return None
        return sigmoid(result.score)

    def interval(self, values: Mapping[str, float | None]) -> tuple[float, float] | None:
        """Conformal interval around the probability, clipped to [0, 1].

        The half-width comes from held-out calibration residuals, so the interval
        widens honestly when the model is poorly calibrated rather than being a
        cosmetic band around the point estimate.
        """
        probability = self.probability(values)
        if probability is None:
            return None
        half = self.calibration_quantile
        return max(0.0, probability - half), min(1.0, probability + half)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation."""
        return {
            "name": self.name,
            "version": self.version,
            "kind": "binary_logistic",
            "feature_names": list(self.feature_names),
            "weights": [round(w, 6) for w in self.weights],
            "intercept": round(self.intercept, 6),
            "means": [round(m, 6) for m in self.means],
            "scales": [round(s, 6) for s in self.scales],
            "calibration_quantile": round(self.calibration_quantile, 6),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> BinaryModel:
        """Rebuild a model from its serialised form.

        Raises:
            ValueError: if the payload is not a binary model.
        """
        kind = payload.get("kind")
        if kind != "binary_logistic":
            raise ValueError(f"expected a binary model, found kind={kind!r}")
        return cls(
            name=str(payload["name"]),
            version=str(payload["version"]),
            feature_names=tuple(str(f) for f in payload["feature_names"]),
            weights=tuple(float(w) for w in payload["weights"]),
            intercept=float(payload["intercept"]),
            means=tuple(float(m) for m in payload["means"]),
            scales=tuple(float(s) for s in payload["scales"]),
            calibration_quantile=float(payload.get("calibration_quantile", 0.0)),
        )


def write_bundle(path: Path, payload: dict[str, Any]) -> None:
    """Write a model bundle as sorted, indented JSON for stable diffs."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def read_bundle(path: Path) -> dict[str, Any]:
    """Read a model bundle.

    Raises:
        FileNotFoundError: if the artifact is missing.
    """
    if not path.is_file():
        raise FileNotFoundError(f"model artifact not found: {path}")
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return payload
