"""Automatic video quality control (build spec 2.9).

The policy and its thresholds are pure Python and live in :mod:`.runner`, so they
are reviewable and testable without a video file. Measurement is the provider's
job; the decision is made here, identically in both modes.
"""

from __future__ import annotations

from .runner import QcMeasurements, build_report

__all__ = ["QcMeasurements", "build_report"]
