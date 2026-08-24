"""End-to-end orchestration of one recording (build spec 2.9, 3, 5).

The single entry point the Celery worker and the CLI both call. It encodes the
order the protocol requires:

    QC  ->  (fail: request a re-record, stop)
        ->  (pass: extract behavioural features)

Stopping on QC failure is not an optimisation. Analysing a recording where the
child's face was never visible would produce features that look like absent
communication but actually record a camera angle - exactly the confusion the
whole system is built to avoid.

Mode-agnostic: it talks only to the ``AnalysisProvider`` protocol, so the same
code path runs on the workspace PC GPU and on a CPU-only laptop.
"""

from __future__ import annotations

from dataclasses import dataclass

from lumasense_shared import RERECORD_MESSAGE, QcDimension
from lumasense_shared.schemas import BehaviouralFeatureSet, QcReport

from .contracts import AnalysisDiagnostics, AnalysisRequest
from .provider import AnalysisProvider, get_provider


@dataclass(frozen=True, slots=True)
class AnalysisOutcome:
    """Everything one analysis produced.

    Attributes:
        qc: the complete QC report. Always present.
        features: the behavioural features, or ``None`` when QC failed.
        rerecord_requested: whether the parent must record this activity again.
        parent_message: the verbatim message to send, when a re-record is needed.
        parent_hints: the parent-facing hints for the specific failures.
        diagnostics: non-clinical detail about the run.
    """

    qc: QcReport
    features: BehaviouralFeatureSet | None
    rerecord_requested: bool
    parent_message: str | None
    parent_hints: tuple[str, ...]
    diagnostics: AnalysisDiagnostics

    @property
    def succeeded(self) -> bool:
        """Whether features were produced."""
        return self.features is not None

    @property
    def failed_dimensions(self) -> tuple[QcDimension, ...]:
        """The blocking QC dimensions that failed, if any."""
        return self.qc.failed_blocking_dimensions


def analyse(
    request: AnalysisRequest,
    provider: AnalysisProvider | None = None,
) -> AnalysisOutcome:
    """Run quality control and, if it passes, behavioural feature extraction.

    Args:
        request: the recording and the participant's capability flags.
        provider: an explicit provider; built from the environment when omitted.

    Returns:
        The outcome. A QC failure is a normal result with
        ``rerecord_requested=True``, not an exception - the parent is asked to
        record again, which is a routine part of the protocol.

    Raises:
        UndecodableVideoError: if the file could not be opened at all, which is a
            technical failure rather than a quality one and needs an operator.
    """
    active = provider if provider is not None else get_provider()

    qc = active.run_qc(request)
    if not qc.overall_pass:
        return AnalysisOutcome(
            qc=qc,
            features=None,
            rerecord_requested=True,
            # Verbatim, from the shared spec (build spec 2.9). Never reworded.
            parent_message=RERECORD_MESSAGE,
            parent_hints=qc.parent_hints,
            diagnostics=active.diagnostics(),
        )

    features = active.extract_features(request)
    return AnalysisOutcome(
        qc=qc,
        features=features,
        rerecord_requested=False,
        parent_message=None,
        parent_hints=(),
        diagnostics=active.diagnostics(),
    )


def analyse_many(
    requests: list[AnalysisRequest],
    provider: AnalysisProvider | None = None,
) -> list[AnalysisOutcome]:
    """Analyse a whole recording session, reusing one provider.

    Reuse matters in real mode: constructing the provider loads several models
    onto the GPU, and a five-activity session would otherwise pay that cost five
    times.
    """
    active = provider if provider is not None else get_provider()
    return [analyse(request, active) for request in requests]
