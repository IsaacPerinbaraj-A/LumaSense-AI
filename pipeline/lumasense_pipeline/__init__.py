"""LumaSense Detect - the behavioural analysis pipeline.

Takes a standardized parent-child recording and produces automatic video quality
control plus a versioned, activity-aware behavioural feature set (build spec 2.8,
2.9).

Two implementations sit behind one ``AnalysisProvider`` interface, selected by
``LUMASENSE_MODE``:

* ``mock`` - deterministic fixtures, no heavy import, runs anywhere;
* ``real`` - the GPU pipeline, which runs on the workspace PC only.

Importing this package is always cheap. Nothing under ``lumasense_pipeline.real``
is imported until real mode actually constructs a provider.
"""

from __future__ import annotations

from .config import ConfigError, ModelPaths, PipelineConfig, SamplingConfig, resolve_mode
from .contracts import (
    AnalysisDiagnostics,
    AnalysisRequest,
    BehaviourEvent,
    DetectionTimeline,
    DomainEvidence,
    Interval,
    PipelineError,
    UndecodableVideoError,
    VideoRef,
)
from .provider import AnalysisProvider, get_provider

__all__ = [
    "AnalysisDiagnostics",
    "AnalysisProvider",
    "AnalysisRequest",
    "BehaviourEvent",
    "ConfigError",
    "DetectionTimeline",
    "DomainEvidence",
    "Interval",
    "ModelPaths",
    "PipelineConfig",
    "PipelineError",
    "SamplingConfig",
    "UndecodableVideoError",
    "VideoRef",
    "get_provider",
    "resolve_mode",
]
