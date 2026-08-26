"""Loading and saving model bundles.

A bundle is one JSON file holding every model for a stage plus its provenance.
Keeping them together means a stored :class:`ProfileResult` can always be traced
to the exact bundle that produced it, which is what makes a clinical result
auditable months later.

The demo bundles ship in the repository so the workspace has something to display
before real data exists. They are labelled ``mock`` in every result and must never
be presented as validated models.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from lumasense_shared import DOMAIN_ORDER, AnalysisMode, Domain

from .contracts import ModelNotFoundError
from .ordinal import BinaryModel, OrdinalModel, read_bundle, write_bundle
from .predict.model import PredictModel
from .profile.model import ProfileModel
from .profile.overall import ClinicalDecisionRule, OrdinalOverallLevelModel

#: Where model bundles live: `backend/data`, beside the packages rather than
#: inside one, because a trained bundle belongs to the deployment and not to the
#: library that reads it.
_DATA_DIR = Path(__file__).resolve().parent.parent / "data"

#: The shipped demo bundles. Pure JSON, scored in pure Python.
DEMO_DIR = _DATA_DIR / "demo"

#: Where trained bundles are written on the workspace PC. Gitignored.
TRAINED_DIR = _DATA_DIR / "trained"

PROFILE_BUNDLE = "profile.json"
PREDICT_BUNDLE_M6 = "predict-m6.json"
PREDICT_BUNDLE_M12 = "predict-m12.json"


@dataclass(frozen=True, slots=True)
class BundleMetadata:
    """Provenance recorded alongside every bundle."""

    version: str
    mode: str
    fitted_on: str
    cohort_size: int
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        """JSON-serialisable form."""
        return {
            "version": self.version,
            "mode": self.mode,
            "fitted_on": self.fitted_on,
            "cohort_size": self.cohort_size,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> BundleMetadata:
        """Rebuild from serialised form."""
        return cls(
            version=str(payload.get("version", "unknown")),
            mode=str(payload.get("mode", AnalysisMode.MOCK.value)),
            fitted_on=str(payload.get("fitted_on", "unknown")),
            cohort_size=int(payload.get("cohort_size", 0)),
            notes=str(payload.get("notes", "")),
        )


def save_profile_bundle(
    directory: Path,
    metadata: BundleMetadata,
    domain_models: dict[Domain, OrdinalModel],
    overall_model: OrdinalModel | None = None,
) -> Path:
    """Write a LumaSense Profile bundle."""
    payload: dict[str, Any] = {
        "bundle": "lumasense-profile",
        "metadata": metadata.to_dict(),
        "domains": {domain.value: domain_models[domain].to_dict() for domain in DOMAIN_ORDER},
    }
    if overall_model is not None:
        payload["overall"] = overall_model.to_dict()

    path = directory / PROFILE_BUNDLE
    write_bundle(path, payload)
    return path


def load_profile_bundle(
    directory: Path | None = None,
    *,
    prefer_ordinal_overall: bool = False,
    uses_aac: bool = False,
) -> ProfileModel:
    """Load a LumaSense Profile bundle.

    Args:
        directory: where to look. Defaults to the trained bundle if one exists,
            otherwise the shipped demo bundle.
        prefer_ordinal_overall: use the learned overall-level model when the
            bundle carries one. Off by default: build spec 2.3 leaves the choice
            between the rule and the model open pending validation, and the
            transparent rule is the safer default for the headline number.
        uses_aac: passed to the clinical decision rule, which treats active AAC
            use as a symbolic route.

    Raises:
        ModelNotFoundError: if no bundle is available.
    """
    source = directory if directory is not None else _default_profile_dir()
    path = source / PROFILE_BUNDLE
    if not path.is_file():
        raise ModelNotFoundError(
            f"no LumaSense Profile bundle at {path}. "
            "Run: python -m lumasense_ml.profile.train --demo"
        )

    payload = read_bundle(path)
    metadata = BundleMetadata.from_dict(payload.get("metadata", {}))
    domain_models = {
        domain: OrdinalModel.from_dict(payload["domains"][domain.value]) for domain in DOMAIN_ORDER
    }

    rule = ClinicalDecisionRule(uses_aac=uses_aac)
    strategy: object = rule
    if prefer_ordinal_overall and "overall" in payload:
        strategy = OrdinalOverallLevelModel(
            model=OrdinalModel.from_dict(payload["overall"]),
            fallback=rule,
        )

    return ProfileModel(
        version=metadata.version,
        domain_models=domain_models,
        overall_strategy=strategy,  # type: ignore[arg-type]
        mode=metadata.mode,
    )


def save_predict_bundle(
    directory: Path,
    horizon: str,
    metadata: BundleMetadata,
    overall_model: BinaryModel,
    domain_models: dict[Domain, BinaryModel],
) -> Path:
    """Write a LumaSense Predict bundle for one horizon."""
    payload = {
        "bundle": "lumasense-predict",
        "horizon": horizon,
        "metadata": metadata.to_dict(),
        "overall": overall_model.to_dict(),
        "domains": {domain.value: domain_models[domain].to_dict() for domain in DOMAIN_ORDER},
    }
    path = directory / (PREDICT_BUNDLE_M6 if horizon == "m6" else PREDICT_BUNDLE_M12)
    write_bundle(path, payload)
    return path


def load_predict_bundle(horizon: str, directory: Path | None = None) -> PredictModel:
    """Load a LumaSense Predict bundle for one horizon.

    Raises:
        ModelNotFoundError: if no bundle is available.
    """
    source = directory if directory is not None else _default_predict_dir(horizon)
    filename = PREDICT_BUNDLE_M6 if horizon == "m6" else PREDICT_BUNDLE_M12
    path = source / filename
    if not path.is_file():
        raise ModelNotFoundError(
            f"no LumaSense Predict bundle for {horizon} at {path}. "
            "Run: python -m lumasense_ml.predict.train --demo"
        )

    payload = read_bundle(path)
    metadata = BundleMetadata.from_dict(payload.get("metadata", {}))
    return PredictModel(
        version=metadata.version,
        horizon=horizon,
        overall_model=BinaryModel.from_dict(payload["overall"]),
        domain_models={
            domain: BinaryModel.from_dict(payload["domains"][domain.value])
            for domain in DOMAIN_ORDER
        },
        mode=metadata.mode,
    )


def _default_profile_dir() -> Path:
    """Prefer a trained bundle over the shipped demo one."""
    return TRAINED_DIR if (TRAINED_DIR / PROFILE_BUNDLE).is_file() else DEMO_DIR


def _default_predict_dir(horizon: str) -> Path:
    """Prefer a trained bundle over the shipped demo one."""
    filename = PREDICT_BUNDLE_M6 if horizon == "m6" else PREDICT_BUNDLE_M12
    return TRAINED_DIR if (TRAINED_DIR / filename).is_file() else DEMO_DIR


def available_bundles() -> dict[str, str]:
    """Report which bundles are present and where they came from.

    Surfaced by the admin page so an operator can see at a glance whether the
    system is serving demo models or trained ones.
    """
    found: dict[str, str] = {}
    for label, filename in (
        ("profile", PROFILE_BUNDLE),
        ("predict-m6", PREDICT_BUNDLE_M6),
        ("predict-m12", PREDICT_BUNDLE_M12),
    ):
        if (TRAINED_DIR / filename).is_file():
            found[label] = "trained"
        elif (DEMO_DIR / filename).is_file():
            found[label] = "demo"
        else:
            found[label] = "missing"
    return found
