"""Automatic video quality-control schemas (build spec 2.9).

QC runs before analysis. Every dimension the specification names is carried here,
whether it passed, failed or did not apply, because the SLP workspace displays the
complete QC breakdown in its detail drawer - a silently dropped dimension would
read as "not checked".
"""

from __future__ import annotations

from datetime import datetime

from pydantic import Field, model_validator

from ..generated.constants import (
    BLOCKING_QC_DIMENSIONS,
    QC_DIMENSIONS,
    Activity,
    QcDimension,
    QcDimensionGroup,
    QcFailureCode,
    QcOutcome,
    QcSeverity,
)
from .base import LumaSenseModel, VersionString


class QcDimensionResult(LumaSenseModel):
    """The outcome of one QC dimension."""

    dimension: QcDimension
    outcome: QcOutcome
    measured_value: float | bool | None = Field(
        default=None,
        description="The raw measurement, or null when the dimension did not apply.",
    )
    detail: str | None = Field(
        default=None,
        max_length=500,
        description="Human-readable detail for the QC drawer. Never contains PII.",
    )

    @property
    def group(self) -> QcDimensionGroup:
        """The dimension group this result belongs to."""
        return QC_DIMENSIONS[self.dimension].group

    @property
    def severity(self) -> QcSeverity:
        """Whether a failure of this dimension blocks analysis."""
        return QC_DIMENSIONS[self.dimension].severity

    @property
    def failure_code(self) -> QcFailureCode | None:
        """The machine-readable failure code, when this dimension failed."""
        if self.outcome is not QcOutcome.FAIL:
            return None
        return QC_DIMENSIONS[self.dimension].failure_code


class QcReport(LumaSenseModel):
    """The complete QC result for one video.

    ``overall_pass`` is derived, never supplied: a report passes if and only if no
    blocking dimension failed. Warnings are recorded and displayed but never block
    analysis.
    """

    activity: Activity
    dimensions: tuple[QcDimensionResult, ...] = Field(min_length=1)
    analysed_at: datetime | None = None
    analyser_version: VersionString = "qc-v1"

    @model_validator(mode="after")
    def _covers_every_dimension_exactly_once(self) -> QcReport:
        """Require every declared QC dimension, with no repeats."""
        found = [result.dimension for result in self.dimensions]
        if len(set(found)) != len(found):
            raise ValueError("QC report repeats a dimension")
        missing = [d.value for d in QC_DIMENSIONS if d not in set(found)]
        if missing:
            raise ValueError(
                f"QC report is missing {len(missing)} dimension(s): {missing}. "
                "Every dimension in build spec 2.9 must be stored and displayed."
            )
        return self

    @property
    def overall_pass(self) -> bool:
        """Whether analysis may proceed for this video."""
        return not self.failed_blocking_dimensions

    @property
    def failed_blocking_dimensions(self) -> tuple[QcDimension, ...]:
        """Blocking dimensions that failed, in canonical order."""
        failed = {
            result.dimension for result in self.dimensions if result.outcome is QcOutcome.FAIL
        }
        return tuple(d for d in BLOCKING_QC_DIMENSIONS if d in failed)

    @property
    def failure_reasons(self) -> tuple[str, ...]:
        """Clinician-facing failure reasons for every failed dimension."""
        return tuple(
            QC_DIMENSIONS[result.dimension].failure_reason
            for result in self.dimensions
            if result.outcome is QcOutcome.FAIL
        )

    @property
    def failure_codes(self) -> tuple[QcFailureCode, ...]:
        """Machine-readable failure codes, for the ``qc_results.failure_reasons`` column."""
        return tuple(
            QC_DIMENSIONS[result.dimension].failure_code
            for result in self.dimensions
            if result.outcome is QcOutcome.FAIL
        )

    @property
    def parent_hints(self) -> tuple[str, ...]:
        """Parent-facing hints for the failures, for the re-record notification."""
        return tuple(
            QC_DIMENSIONS[result.dimension].parent_hint
            for result in self.dimensions
            if result.outcome is QcOutcome.FAIL
            and QC_DIMENSIONS[result.dimension].severity is QcSeverity.BLOCKING
        )

    def results_by_group(self) -> dict[QcDimensionGroup, tuple[QcDimensionResult, ...]]:
        """Group the results the way the QC detail drawer renders them."""
        grouped: dict[QcDimensionGroup, list[QcDimensionResult]] = {
            group: [] for group in QcDimensionGroup
        }
        for result in self.dimensions:
            grouped[result.group].append(result)
        return {group: tuple(results) for group, results in grouped.items()}
