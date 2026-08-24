"""Evaluate LumaSense Profile and LumaSense Predict.

Reports the metrics that matter for an ordinal clinical target and for a
prognostic probability, plus calibration - which for a decision-support tool is
not optional. A model that is 60% accurate while reporting 95% confidence is more
dangerous than one that is 60% accurate and says so.

Metrics reported:

* **Profile** - exact agreement, within-one agreement, quadratic-weighted kappa,
  and a calibration table. Within-one matters because the rating scale is ordinal:
  predicting Developing when the truth is Emerging is a near miss, not a failure.
  Weighted kappa matters because exact agreement flatters a model on an imbalanced
  cohort.
* **Predict** - Brier score against the base-rate baseline, skill score, and a
  reliability table. A prognostic model that cannot beat the base rate should be
  reported as such rather than shipped quietly.

Runs on CPU with no heavy dependency. Calibration is emitted as a table rather
than a plot so it renders in a terminal and diffs in CI; ``--plot`` writes a PNG
via matplotlib when it is available.

Usage::

    python -m lumasense_ml.evaluate
    python -m lumasense_ml.evaluate --cohort 400 --folds 5
    python -m lumasense_ml.evaluate --plot calibration.png
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path

from lumasense_shared import DOMAIN_ORDER, DOMAINS, Domain, PredictionHorizon
from lumasense_shared.generated.constants import RatingSource, Timepoint
from lumasense_shared.schemas import OverallLevelEntry

from .contracts import PredictionRequest, ProfileRequest
from .registry import load_predict_bundle, load_profile_bundle
from .synthetic import generate_cohort

#: Number of bins in the calibration and reliability tables.
CALIBRATION_BINS = 5


@dataclass(frozen=True, slots=True)
class OrdinalMetrics:
    """Agreement metrics for one ordinal target."""

    label: str
    count: int
    exact: float
    within_one: float
    weighted_kappa: float
    mean_confidence: float

    @property
    def calibration_gap(self) -> float:
        """Mean confidence minus exact accuracy. Positive means overconfident."""
        return self.mean_confidence - self.exact

    def render(self) -> str:
        """One aligned line for the report."""
        return (
            f"  {self.label:32s} n={self.count:4d}  exact {self.exact:6.1%}  "
            f"within-1 {self.within_one:6.1%}  kappa {self.weighted_kappa:5.2f}  "
            f"conf {self.mean_confidence:5.3f} ({self.calibration_gap:+.3f})"
        )


@dataclass
class ReliabilityTable:
    """Predicted probability against observed frequency, binned."""

    bins: list[tuple[float, float, int, float, float]] = field(default_factory=list)

    def render(self) -> str:
        """A terminal-friendly reliability table."""
        lines = ["    predicted    n   observed   gap"]
        for low, high, count, predicted, observed in self.bins:
            if count == 0:
                continue
            lines.append(
                f"    {low:.2f}-{high:.2f} {count:4d}   {observed:6.1%}  "
                f"{predicted - observed:+.3f}"
            )
        return "\n".join(lines)


def quadratic_weighted_kappa(
    predicted: list[int],
    actual: list[int],
    classes: tuple[int, ...],
) -> float:
    """Cohen's kappa with quadratic weights.

    The right agreement statistic for an ordinal scale: it penalises a two-step
    error four times as heavily as a one-step error, and corrects for the
    agreement expected by chance on an imbalanced cohort.
    """
    if not predicted:
        return 0.0

    size = len(classes)
    index = {value: position for position, value in enumerate(classes)}
    observed = [[0.0] * size for _ in range(size)]
    for p, a in zip(predicted, actual, strict=True):
        observed[index[a]][index[p]] += 1.0

    total = float(len(predicted))
    actual_marginal = [sum(row) / total for row in observed]
    predicted_marginal = [sum(observed[r][c] for r in range(size)) / total for c in range(size)]

    denominator = (size - 1) ** 2 or 1
    numerator = 0.0
    expected_sum = 0.0
    for r in range(size):
        for c in range(size):
            weight = ((r - c) ** 2) / denominator
            numerator += weight * (observed[r][c] / total)
            expected_sum += weight * actual_marginal[r] * predicted_marginal[c]

    if expected_sum == 0:
        return 1.0 if numerator == 0 else 0.0
    return round(1.0 - numerator / expected_sum, 4)


def evaluate_profile(cohort_size: int, seed_prefix: str) -> list[OrdinalMetrics]:
    """Evaluate LumaSense Profile on a held-out synthetic cohort."""
    cohort = generate_cohort(cohort_size, seed_prefix=seed_prefix, code_prefix="EVA")
    model = load_profile_bundle()

    per_domain: dict[Domain, list[tuple[int, int, float]]] = {d: [] for d in DOMAIN_ORDER}
    overall: list[tuple[int, int, float]] = []

    for participant in cohort:
        result = model.profile(
            ProfileRequest(
                participant_code=participant.participant_code,
                feature_sets=participant.feature_sets,
                baseline=participant.baseline,
            )
        )
        for entry in result.domains:
            if entry.rating is None:
                continue
            truth = int(participant.domain_ratings.rating_for(entry.domain))
            per_domain[entry.domain].append((int(entry.rating), truth, entry.confidence or 0.0))
        if result.overall_level is not None:
            overall.append(
                (
                    int(result.overall_level),
                    int(participant.overall_level),
                    result.overall_confidence or 0.0,
                )
            )

    metrics = [
        _ordinal_metrics(DOMAINS[domain].report_label, rows, (0, 1, 2, 3))
        for domain, rows in per_domain.items()
        if rows
    ]
    if overall:
        metrics.append(_ordinal_metrics("OVERALL LEVEL", overall, (1, 2, 3, 4, 5)))
    return metrics


def _ordinal_metrics(
    label: str,
    rows: list[tuple[int, int, float]],
    classes: tuple[int, ...],
) -> OrdinalMetrics:
    """Compute agreement metrics for one target."""
    predicted = [p for p, _, _ in rows]
    actual = [a for _, a, _ in rows]
    exact = sum(1 for p, a in zip(predicted, actual, strict=True) if p == a) / len(rows)
    within = sum(1 for p, a in zip(predicted, actual, strict=True) if abs(p - a) <= 1) / len(rows)
    confidence = sum(c for _, _, c in rows) / len(rows)
    return OrdinalMetrics(
        label=label,
        count=len(rows),
        exact=round(exact, 4),
        within_one=round(within, 4),
        weighted_kappa=quadratic_weighted_kappa(predicted, actual, classes),
        mean_confidence=round(confidence, 4),
    )


@dataclass(frozen=True, slots=True)
class PrognosticMetrics:
    """Discrimination and calibration for one prognostic target."""

    label: str
    count: int
    base_rate: float
    mean_probability: float
    brier: float
    baseline_brier: float
    reliability: ReliabilityTable

    @property
    def skill(self) -> float:
        """Brier skill score against always predicting the base rate."""
        if self.baseline_brier == 0:
            return 0.0
        return round(1.0 - self.brier / self.baseline_brier, 4)

    def render(self) -> str:
        """A short block for the report."""
        verdict = "beats base rate" if self.skill > 0 else "NO BETTER THAN BASE RATE"
        return (
            f"  {self.label:32s} n={self.count:4d}  base {self.base_rate:5.1%}  "
            f"mean p {self.mean_probability:5.3f}\n"
            f"      Brier {self.brier:.4f} vs baseline {self.baseline_brier:.4f}  "
            f"skill {self.skill:+.1%}  [{verdict}]\n"
            f"{self.reliability.render()}"
        )


def evaluate_predict(cohort_size: int, seed_prefix: str) -> list[PrognosticMetrics]:
    """Evaluate LumaSense Predict at both horizons."""
    cohort = generate_cohort(cohort_size, seed_prefix=seed_prefix, code_prefix="EVA")
    results: list[PrognosticMetrics] = []

    for horizon in (PredictionHorizon.M6, PredictionHorizon.M12):
        model = load_predict_bundle(horizon.value)
        probabilities: list[float] = []
        outcomes: list[bool] = []

        for participant in cohort:
            prediction = model.predict(
                PredictionRequest(
                    participant_code=participant.participant_code,
                    feature_sets=participant.feature_sets,
                    baseline=participant.baseline,
                    slp_ratings=participant.domain_ratings,
                    slp_overall_level=OverallLevelEntry(
                        timepoint=Timepoint.BASELINE,
                        level=participant.overall_level,
                        source=RatingSource.SLP,
                    ),
                    horizon=horizon,
                )
            )
            if prediction.p_improve_overall is None:
                continue
            probabilities.append(prediction.p_improve_overall)
            outcomes.append(
                int(participant.followup_overall[horizon]) > int(participant.overall_level)
            )

        if not probabilities:
            continue

        base_rate = sum(1 for o in outcomes if o) / len(outcomes)
        brier = sum(
            (p - (1.0 if o else 0.0)) ** 2 for p, o in zip(probabilities, outcomes, strict=True)
        ) / len(probabilities)
        baseline = sum((base_rate - (1.0 if o else 0.0)) ** 2 for o in outcomes) / len(outcomes)

        results.append(
            PrognosticMetrics(
                label=f"P(overall level improves) at {horizon.value}",
                count=len(probabilities),
                base_rate=round(base_rate, 4),
                mean_probability=round(sum(probabilities) / len(probabilities), 4),
                brier=round(brier, 4),
                baseline_brier=round(baseline, 4),
                reliability=_reliability(probabilities, outcomes),
            )
        )
    return results


def _reliability(probabilities: list[float], outcomes: list[bool]) -> ReliabilityTable:
    """Bin predictions and compare predicted against observed frequency."""
    table = ReliabilityTable()
    width = 1.0 / CALIBRATION_BINS
    for index in range(CALIBRATION_BINS):
        low, high = index * width, (index + 1) * width
        members = [
            (p, o)
            for p, o in zip(probabilities, outcomes, strict=True)
            if low <= p < high or (index == CALIBRATION_BINS - 1 and p == 1.0)
        ]
        if not members:
            table.bins.append((low, high, 0, 0.0, 0.0))
            continue
        predicted = sum(p for p, _ in members) / len(members)
        observed = sum(1 for _, o in members if o) / len(members)
        table.bins.append((low, high, len(members), predicted, observed))
    return table


def write_calibration_plot(
    metrics: list[PrognosticMetrics],
    path: Path,
) -> None:  # pragma: no cover - optional dependency
    """Write a reliability diagram.

    matplotlib is imported here rather than at module scope so evaluation runs
    without it.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(1, len(metrics), figsize=(6 * len(metrics), 5), squeeze=False)
    for column, metric in enumerate(metrics):
        axis = axes[0][column]
        points = [(p, o) for _, _, n, p, o in metric.reliability.bins if n]
        axis.plot([0, 1], [0, 1], "--", color="grey", label="perfect calibration")
        if points:
            axis.plot([p for p, _ in points], [o for _, o in points], "o-", label="model")
        axis.set_title(metric.label, fontsize=10)
        axis.set_xlabel("predicted probability")
        axis.set_ylabel("observed frequency")
        axis.set_xlim(0, 1)
        axis.set_ylim(0, 1)
        axis.legend(fontsize=8)

    figure.tight_layout()
    figure.savefig(path, dpi=120)
    plt.close(figure)


def main(argv: list[str] | None = None) -> int:
    """Evaluate both stages and print a report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=int, default=200, help="held-out cohort size")
    parser.add_argument("--seed", default="eval-holdout", help="seed prefix for the cohort")
    parser.add_argument("--plot", type=Path, help="write a reliability diagram to this path")
    args = parser.parse_args(argv)

    print("LumaSense Profile - agreement with SLP ratings")
    print(f"  held-out synthetic cohort, n={args.cohort}\n")
    for agreement in evaluate_profile(args.cohort, args.seed):
        print(agreement.render())

    print("\nLumaSense Predict - prognostic discrimination and calibration\n")
    prognostic = evaluate_predict(args.cohort, args.seed)
    for metric in prognostic:
        print(metric.render())
        print()

    if args.plot and prognostic:
        write_calibration_plot(prognostic, args.plot)
        print(f"wrote reliability diagram to {args.plot}")

    print(
        "\nEvaluated against a SYNTHETIC cohort. These numbers say the pipeline is\n"
        "internally consistent, not that the models are clinically valid. Validation\n"
        "against real NIEPMD data is a separate exercise."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
