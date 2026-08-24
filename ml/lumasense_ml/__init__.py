"""LumaSense Profile and LumaSense Predict - the ML layer.

Two stages, both CPU-only:

* **Profile** - behavioural features plus clinical variables to six domain
  ratings (ordinal 0-3, each with a calibrated confidence) and an overall
  communication level (ordinal 1-5 with an uncertainty band).
* **Predict** - baseline features plus the six SLP ratings plus the overall level
  plus the clinical variables to P(improvement) at 6 and 12 months.

The shipped demo bundles are pure-JSON models scored in pure Python, so the
workspace shows meaningful output before real data exists and before scikit-learn
is installed. Real training uses mord, XGBoost and LightGBM and writes bundles in
the same format, so the serving path never changes.

Capability masking (build spec 2.6) is carried all the way through: a masked
feature is dropped from the model, never imputed, and a domain with no scoreable
evidence is reported as not physically demonstrable rather than rated.
"""

from __future__ import annotations

from .contracts import (
    DomainPrediction,
    FeatureVector,
    InsufficientEvidenceError,
    MlError,
    ModelNotFoundError,
    OverallPrediction,
    PredictionRequest,
    ProfileRequest,
    TrainingExample,
)
from .engineering import build_feature_vector
from .ordinal import BinaryModel, OrdinalModel
from .registry import (
    BundleMetadata,
    available_bundles,
    load_predict_bundle,
    load_profile_bundle,
)

__all__ = [
    "BinaryModel",
    "BundleMetadata",
    "DomainPrediction",
    "FeatureVector",
    "InsufficientEvidenceError",
    "MlError",
    "ModelNotFoundError",
    "OrdinalModel",
    "OverallPrediction",
    "PredictionRequest",
    "ProfileRequest",
    "TrainingExample",
    "available_bundles",
    "build_feature_vector",
    "load_predict_bundle",
    "load_profile_bundle",
]
