"""Fit LumaSense Predict, for both horizons.

``--demo`` fits the shipped bundles from a synthetic cohort in pure Python.
``--real`` fits with gradient boosting on the workspace PC and writes the same
artifact format.

An important detail either way: a participant whose follow-up has not been
recorded is **excluded** from that horizon's training set, never treated as "did
not improve". Treating an unobserved outcome as a negative would bias every model
toward pessimism, which for a prognostic tool shown to parents' clinicians is the
worst direction to be wrong in.

Usage::

    python -m lumasense_ml.predict.train --demo
    python -m lumasense_ml.predict.train --real --data cohort.jsonl   # workspace PC
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from lumasense_shared import DOMAIN_ORDER, AnalysisMode, Domain, PredictionHorizon

from ..contracts import FeatureVector, TrainingExample
from ..engineering import prediction_feature_names
from ..fitting import fit_binary
from ..ordinal import BinaryModel
from ..registry import DEMO_DIR, TRAINED_DIR, BundleMetadata, save_predict_bundle
from ..synthetic import generate_cohort, to_training_examples

DEFAULT_COHORT = 600
DEFAULT_VERSION = "predict-demo-1"


def fit_demo_bundle(
    horizon: PredictionHorizon,
    cohort_size: int = DEFAULT_COHORT,
    version: str = DEFAULT_VERSION,
) -> tuple[BinaryModel, dict[Domain, BinaryModel], BundleMetadata]:
    """Fit the overall and per-domain improvement models for one horizon.

    Raises:
        ValueError: if the cohort yields no observed outcomes for this horizon.
    """
    cohort = generate_cohort(cohort_size, seed_prefix=f"predict-train-{horizon.value}")
    examples = to_training_examples(cohort)
    names = prediction_feature_names()

    overall_vectors: list[FeatureVector] = []
    overall_targets: list[bool] = []
    for example in examples:
        improved = example.improved_overall(horizon)
        if improved is None:
            continue  # follow-up not recorded: excluded, not counted as a failure
        overall_vectors.append(_enriched(example))
        overall_targets.append(improved)

    if not overall_vectors:
        raise ValueError(f"no observed {horizon.value} outcomes in the cohort")

    overall_model = fit_binary(
        name=f"overall_improvement.{horizon.value}",
        version=version,
        feature_names=names,
        vectors=overall_vectors,
        targets=overall_targets,
    )

    domain_models: dict[Domain, BinaryModel] = {}
    for domain in DOMAIN_ORDER:
        vectors: list[FeatureVector] = []
        targets: list[bool] = []
        for example in examples:
            improved = example.improved_domain(domain, horizon)
            if improved is None:
                continue
            # A domain already at the ceiling cannot improve, so it carries no
            # information about what predicts improvement.
            if int(example.domain_ratings[domain]) >= 3:
                continue
            vectors.append(_enriched(example))
            targets.append(improved)

        if not vectors:
            raise ValueError(f"no observed {horizon.value} outcomes for {domain.value}")

        domain_models[domain] = fit_binary(
            name=f"domain_improvement.{domain.value}.{horizon.value}",
            version=version,
            feature_names=names,
            vectors=vectors,
            targets=targets,
        )

    metadata = BundleMetadata(
        version=version,
        mode=AnalysisMode.MOCK.value,
        fitted_on="synthetic cohort",
        cohort_size=len(overall_vectors),
        notes=(
            "Demo bundle fitted in pure Python from a synthetic cohort. Shows "
            "meaningful prognostic output before real follow-up data exists. "
            "NOT a validated clinical model."
        ),
    )
    return overall_model, domain_models, metadata


def _enriched(example: TrainingExample) -> FeatureVector:
    """Add the SLP ratings and overall level to a training example's vector.

    Build spec 2.7 makes these part of the prognostic input, not optional context.
    """
    values = dict(example.features.values)
    for domain, rating in example.domain_ratings.items():
        values[f"rating.{domain.value}"] = float(int(rating))
    values["rating.overall_level"] = float(int(example.overall_level))
    return FeatureVector(
        values=values,
        masked_names=example.features.masked_names,
        coverage=example.features.coverage,
        activities_present=example.features.activities_present,
    )


def fit_real_bundle(  # pragma: no cover - workspace PC only
    horizon: PredictionHorizon,
    data_path: Path,
    version: str,
) -> tuple[BinaryModel, dict[Domain, BinaryModel], BundleMetadata]:
    """Fit with gradient boosting and MAPIE conformal calibration.

    Heavy imports are inside the function so ``--demo`` never loads them.

    Raises:
        FileNotFoundError: if the dataset is missing.
        NotImplementedError: the tree-based path writes a different artifact shape
            and is deliberately not wired up until there is real follow-up data to
            validate it against.
    """
    if not data_path.is_file():
        raise FileNotFoundError(f"training data not found: {data_path}")

    raise NotImplementedError(
        "Real prognostic training needs labelled m6/m12 follow-up data, which does "
        "not exist yet. The estimator choice - XGBoost or LightGBM with MAPIE "
        "conformal calibration - should be made against that data rather than "
        "guessed now. Until then the demo bundle serves, clearly labelled as mock. "
        f"(requested horizon={horizon.value}, version={version})"
    )


def main(argv: list[str] | None = None) -> int:
    """Fit and write LumaSense Predict bundles."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="fit the shipped demo bundles")
    parser.add_argument("--real", action="store_true", help="fit on real data (workspace PC)")
    parser.add_argument("--data", type=Path, help="labelled JSONL, required with --real")
    parser.add_argument("--cohort", type=int, default=DEFAULT_COHORT)
    parser.add_argument("--version", default=DEFAULT_VERSION)
    parser.add_argument("--out", type=Path, help="output directory")
    args = parser.parse_args(argv)

    directory = args.out or (TRAINED_DIR if args.real else DEMO_DIR)

    for horizon in (PredictionHorizon.M6, PredictionHorizon.M12):
        if args.real:
            if args.data is None:
                print("error: --real needs --data", file=sys.stderr)
                return 2
            overall, domains, metadata = fit_real_bundle(horizon, args.data, args.version)
        else:
            overall, domains, metadata = fit_demo_bundle(horizon, args.cohort, args.version)

        path = save_predict_bundle(directory, horizon.value, metadata, overall, domains)
        print(f"wrote {path} ({metadata.cohort_size} participants with observed outcomes)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
