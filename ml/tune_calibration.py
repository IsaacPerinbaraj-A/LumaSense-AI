"""Re-tune the score-scale constant against held-out accuracy.

``TARGET_SCORE_SD`` in :mod:`lumasense_ml.fitting` is not a free parameter: it is
chosen so the mean confidence the models report matches the accuracy they
actually achieve. A model that is 75% accurate while reporting 95% confidence is
worse than one that is 75% accurate and says so, because the overconfidence is
invisible to the clinician reading the screen.

Re-run this whenever the feature schema or the synthetic generator changes, and
paste the winning value back into ``fitting.TARGET_SCORE_SD`` with its table.

Usage::

    python ml/tune_calibration.py
    python ml/tune_calibration.py --train 800 --holdout 300
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
for _root in (
    REPO_ROOT / "packages" / "shared" / "python",
    REPO_ROOT / "pipeline",
    REPO_ROOT / "ml",
):
    if str(_root) not in sys.path:
        sys.path.insert(0, str(_root))

from lumasense_ml import fitting  # noqa: E402
from lumasense_ml.contracts import ProfileRequest  # noqa: E402
from lumasense_ml.engineering import domain_feature_names  # noqa: E402
from lumasense_ml.profile.model import ProfileModel  # noqa: E402
from lumasense_ml.profile.overall import ClinicalDecisionRule  # noqa: E402
from lumasense_ml.synthetic import generate_cohort, to_training_examples  # noqa: E402
from lumasense_shared import DOMAIN_ORDER, DomainRating  # noqa: E402

#: Candidate values to sweep.
CANDIDATES = (1.4, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 6.5)


def sweep(train_size: int, holdout_size: int) -> list[tuple[float, float, float, float]]:
    """Fit at each candidate scale and measure accuracy against confidence.

    Returns:
        ``(scale, exact, within_one, mean_confidence)`` per candidate.
    """
    train = generate_cohort(train_size, seed_prefix="profile-train")
    holdout = generate_cohort(holdout_size, seed_prefix="eval-holdout", code_prefix="EVA")
    examples = to_training_examples(train)
    vectors = [example.features for example in examples]

    rows: list[tuple[float, float, float, float]] = []
    original = fitting.TARGET_SCORE_SD
    try:
        for scale in CANDIDATES:
            fitting.TARGET_SCORE_SD = scale
            models = {
                domain: fitting.fit_ordinal(
                    name=f"domain.{domain.value}",
                    version="tune",
                    feature_names=domain_feature_names(domain),
                    vectors=vectors,
                    targets=[int(example.domain_ratings[domain]) for example in examples],
                    classes=tuple(int(r) for r in DomainRating),
                )
                for domain in DOMAIN_ORDER
            }
            model = ProfileModel(
                version="tune",
                domain_models=models,
                overall_strategy=ClinicalDecisionRule(),
                mode="mock",
            )

            exact = within = total = 0
            confidences: list[float] = []
            for participant in holdout:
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
                    total += 1
                    confidences.append(entry.confidence or 0.0)
                    if int(entry.rating) == truth:
                        exact += 1
                    if abs(int(entry.rating) - truth) <= 1:
                        within += 1

            rows.append(
                (
                    scale,
                    exact / total if total else 0.0,
                    within / total if total else 0.0,
                    sum(confidences) / len(confidences) if confidences else 0.0,
                )
            )
    finally:
        fitting.TARGET_SCORE_SD = original

    return rows


def main(argv: list[str] | None = None) -> int:
    """Run the sweep and print a table."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=int, default=600)
    parser.add_argument("--holdout", type=int, default=200)
    args = parser.parse_args(argv)

    rows = sweep(args.train, args.holdout)

    print(f"{'SD':>5} {'exact':>8} {'within-1':>9} {'mean conf':>10} {'gap':>8}")
    best: tuple[float, float] | None = None
    for scale, exact, within, confidence in rows:
        gap = confidence - exact
        print(f"{scale:5.1f} {exact:8.1%} {within:9.1%} {confidence:10.3f} {gap:+8.3f}")
        # Prefer the smallest absolute gap; break ties toward under-confidence,
        # which is the safer direction for clinical decision support.
        score = abs(gap) + (0.01 if gap > 0 else 0.0)
        if best is None or score < best[1]:
            best = (scale, score)

    if best is not None:
        print(f"\nBest calibrated scale: TARGET_SCORE_SD = {best[0]}")
        print("Paste this into lumasense_ml/fitting.py with the table above.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
