"""Mock-mode implementation: deterministic clinical fixtures, no heavy imports."""

from __future__ import annotations

from .provider import MockAnalysisProvider
from .rng import ChildProfile, RecordingQuality
from .scenarios import SCENARIOS, Scenario, UnknownScenarioError, resolve_scenario

__all__ = [
    "SCENARIOS",
    "ChildProfile",
    "MockAnalysisProvider",
    "RecordingQuality",
    "Scenario",
    "UnknownScenarioError",
    "resolve_scenario",
]
