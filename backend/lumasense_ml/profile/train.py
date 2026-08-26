"""Fit LumaSense Profile.

Two paths, one artifact format.

``--demo`` fits the shipped bundle from a synthetic cohort using the pure-Python
estimator in :mod:`lumasense_ml.fitting`. It runs anywhere, needs no
scikit-learn, and produces the JSON committed to the repository so the workspace
has something to display before real data exists.

``--real`` fits with ``mord.LogisticAT`` on the workspace PC and writes a bundle
in exactly the same format. The serving path does not change; only the weights do.

Usage::

    python -m lumasense_ml.profile.train --demo
    python -m lumasense_ml.profile.train --demo --cohort 800 --version profile-demo-2
    python -m lumasense_ml.profile.train --real --data cohort.jsonl   # workspace PC
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from lumasense_shared import DOMAIN_ORDER, AnalysisMode, Domain, DomainRating, OverallLevel

from ..contracts import FeatureVector
from ..engineering import domain_feature_names, overall_feature_names
from ..fitting import fit_ordinal
from ..ordinal import OrdinalModel
from ..registry import DEMO_DIR, TRAINED_DIR, BundleMetadata, save_profile_bundle
from ..synthetic import generate_cohort, to_training_examples

DEFAULT_COHORT = 600
DEFAULT_VERSION = "profile-demo-1"


def fit_demo_bundle(
    cohort_size: int = DEFAULT_COHORT,
    version: str = DEFAULT_VERSION,
    seed_prefix: str = "profile-train",
) -> tuple[dict[Domain, OrdinalModel], OrdinalModel, BundleMetadata]:
    """Fit every Profile model from a synthetic cohort.

    Returns:
        The six domain models, the overall-level model, and the bundle metadata.
    """
    cohort = generate_cohort(cohort_size, seed_prefix=seed_prefix)
    examples = to_training_examples(cohort)
    vectors: list[FeatureVector] = [example.features for example in examples]

    domain_models: dict[Domain, OrdinalModel] = {}
    for domain in DOMAIN_ORDER:
        targets = [int(example.domain_ratings[domain]) for example in examples]
        domain_models[domain] = fit_ordinal(
            name=f"domain.{domain.value}",
            version=version,
            feature_names=domain_feature_names(domain),
            vectors=vectors,
            targets=targets,
            classes=tuple(int(r) for r in DomainRating),
        )

    # The overall model reads the domain ratings alongside the behaviour, so its
    # vectors carry them.
    overall_vectors = [
        _with_ratings(example.features, example.domain_ratings) for example in examples
    ]
    overall_model = fit_ordinal(
        name="overall_level",
        version=version,
        feature_names=overall_feature_names(),
        vectors=overall_vectors,
        targets=[int(example.overall_level) for example in examples],
        classes=tuple(int(level) for level in OverallLevel),
    )

    metadata = BundleMetadata(
        version=version,
        mode=AnalysisMode.MOCK.value,
        fitted_on="synthetic cohort",
        cohort_size=cohort_size,
        notes=(
            "Demo bundle fitted in pure Python from a synthetic cohort that shares "
            "the pipeline's latent-ability model. Shows meaningful output before "
            "real data exists. NOT a validated clinical model."
        ),
    )
    return domain_models, overall_model, metadata


def _with_ratings(
    vector: FeatureVector,
    ratings: dict[Domain, DomainRating],
) -> FeatureVector:
    """Add the six domain ratings to a feature vector."""
    values = dict(vector.values)
    for domain, rating in ratings.items():
        values[f"rating.{domain.value}"] = float(int(rating))
    return FeatureVector(
        values=values,
        masked_names=vector.masked_names,
        coverage=vector.coverage,
        activities_present=vector.activities_present,
    )


def fit_real_bundle(
    data_path: Path,
    version: str,
) -> tuple[dict[Domain, OrdinalModel], OrdinalModel, BundleMetadata]:  # pragma: no cover
    """Fit with mord on real labelled data. Workspace PC only.

    Heavy imports are inside this function so ``--demo`` never pulls in
    scikit-learn, mord or MLflow.

    Args:
        data_path: JSONL of labelled participants, one per line.
        version: version to stamp on the bundle.

    Raises:
        FileNotFoundError: if the dataset is missing.
    """
    import json

    import mlflow
    import mord
    import numpy as np

    if not data_path.is_file():
        raise FileNotFoundError(f"training data not found: {data_path}")

    rows = [json.loads(line) for line in data_path.read_text(encoding="utf-8").splitlines() if line]
    mlflow.set_experiment("lumasense-profile")

    domain_models: dict[Domain, OrdinalModel] = {}
    with mlflow.start_run(run_name=version):
        mlflow.log_param("cohort_size", len(rows))
        mlflow.log_param("estimator", "mord.LogisticAT")

        for domain in DOMAIN_ORDER:
            model, score = _fit_mord_model(
                name=f"domain.{domain.value}",
                version=version,
                feature_names=domain_feature_names(domain),
                rows=rows,
                targets=[int(row["domain_ratings"][domain.value]) for row in rows],
                classes=tuple(int(r) for r in DomainRating),
                mord=mord,
                np=np,
            )
            domain_models[domain] = model
            mlflow.log_metric(f"{domain.value}_train_score", score)

        overall_model, overall_score = _fit_mord_model(
            name="overall_level",
            version=version,
            feature_names=overall_feature_names(),
            rows=rows,
            targets=[int(row["overall_level"]) for row in rows],
            classes=tuple(int(level) for level in OverallLevel),
            mord=mord,
            np=np,
        )
        mlflow.log_metric("overall_train_score", overall_score)

    metadata = BundleMetadata(
        version=version,
        mode=AnalysisMode.REAL.value,
        fitted_on=str(data_path),
        cohort_size=len(rows),
        notes="Fitted with mord.LogisticAT on labelled participant data.",
    )
    return domain_models, overall_model, metadata


def _fit_mord_model(  # pragma: no cover - real mode only
    *,
    name: str,
    version: str,
    feature_names: tuple[str, ...],
    rows: list[dict[str, object]],
    targets: list[int],
    classes: tuple[int, ...],
    mord: Any,
    np: Any,
) -> tuple[OrdinalModel, float]:
    """Fit one ordinal model with mord and convert it to the serialisable format.

    mord cannot consume NaN, so masked features are mean-imputed **for fitting
    only**. The serving path still drops them and applies the weight-mass
    correction, which is what keeps the two consistent: fitting needs a rectangular
    matrix, scoring must not invent a value for a behaviour the child cannot
    perform.
    """
    matrix = np.array(
        [[_or_nan(_feature_of(row, name_)) for name_ in feature_names] for row in rows],
        dtype=float,
    )
    column_means = np.nan_to_num(np.nanmean(matrix, axis=0))
    missing = np.where(np.isnan(matrix))
    matrix[missing] = np.take(column_means, missing[1])

    scales = matrix.std(axis=0)
    scales[scales == 0] = 1.0
    standardised = (matrix - column_means) / scales

    target_array = np.array(targets, dtype=int)
    estimator = mord.LogisticAT(alpha=1.0)
    estimator.fit(standardised, target_array)

    model = OrdinalModel(
        name=name,
        version=version,
        classes=classes,
        feature_names=feature_names,
        weights=tuple(float(w) for w in estimator.coef_),
        thresholds=tuple(float(t) for t in estimator.theta_),
        means=tuple(float(m) for m in column_means),
        scales=tuple(float(s) for s in scales),
    )
    return model, float(estimator.score(standardised, target_array))


def _or_nan(value: float | None) -> float:  # pragma: no cover - real mode only
    """Convert a masked feature to NaN, which mord needs to see a rectangle."""
    return float("nan") if value is None else value


def _feature_of(row: dict[str, object], name: str) -> float | None:  # pragma: no cover
    """Read one feature from a serialised training row."""
    features = row.get("features")
    if not isinstance(features, dict):
        return None
    value = features.get(name)
    return None if value is None else float(value)


def main(argv: list[str] | None = None) -> int:
    """Fit and write a LumaSense Profile bundle."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="fit the shipped demo bundle")
    parser.add_argument("--real", action="store_true", help="fit with mord (workspace PC)")
    parser.add_argument("--data", type=Path, help="labelled JSONL, required with --real")
    parser.add_argument("--cohort", type=int, default=DEFAULT_COHORT)
    parser.add_argument("--version", default=DEFAULT_VERSION)
    parser.add_argument("--out", type=Path, help="output directory")
    args = parser.parse_args(argv)

    if args.real:
        if args.data is None:
            print("error: --real needs --data", file=sys.stderr)
            return 2
        domain_models, overall_model, metadata = fit_real_bundle(args.data, args.version)
        directory = args.out or TRAINED_DIR
    else:
        domain_models, overall_model, metadata = fit_demo_bundle(args.cohort, args.version)
        directory = args.out or DEMO_DIR

    path = save_profile_bundle(directory, metadata, domain_models, overall_model)
    print(f"wrote {path} ({metadata.cohort_size} participants, version {metadata.version})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
