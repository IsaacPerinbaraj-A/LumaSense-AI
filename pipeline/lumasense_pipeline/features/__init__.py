"""Turning a behaviour timeline into feature schema v1.

Pure Python: no heavy imports, so the whole feature layer is unit-testable on the
dev laptop even though the timelines it consumes come from the GPU pipeline.
"""

from __future__ import annotations

from .base import FeatureExtractionError, expected_keys, session_features, verify_complete
from .extractors import EXTRACTORS, FeatureValues, extract

__all__ = [
    "EXTRACTORS",
    "FeatureExtractionError",
    "FeatureValues",
    "expected_keys",
    "extract",
    "session_features",
    "verify_complete",
]
