"""The ``AnalysisProvider`` interface and its factory (build spec 1.4).

One interface, two implementations. Switching ``LUMASENSE_MODE`` between ``mock``
and ``real`` changes **no calling code**: the worker, the CLI and the tests all
talk to this protocol and never know which side they are on.

The factory imports the chosen implementation lazily. Importing this module in a
web process therefore costs nothing - the real provider, and through it torch,
OpenCV and MediaPipe, is only imported when ``real`` mode actually constructs one.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from lumasense_shared import AnalysisMode
from lumasense_shared.schemas import BehaviouralFeatureSet, QcReport

from .config import PipelineConfig
from .contracts import AnalysisDiagnostics, AnalysisRequest


@runtime_checkable
class AnalysisProvider(Protocol):
    """Everything the worker needs from LumaSense Detect.

    Implementations must honour three rules identically, in both modes:

    1. **Capability masking (build spec 2.6).** A feature the child cannot
       physically demonstrate is emitted as ``None`` and listed in
       ``masked_keys`` - never as ``0``.
    2. **Closed feature schema.** Only keys declared in feature schema v1 may be
       emitted, and only those belonging to the request's activity.
    3. **Complete QC.** Every declared QC dimension appears in the report, even
       when it did not apply.
    """

    @property
    def mode(self) -> AnalysisMode:
        """Which mode this provider implements."""
        ...

    def run_qc(self, request: AnalysisRequest) -> QcReport:
        """Run automatic video quality control (build spec 2.9).

        Args:
            request: the recording and the participant's capability flags.

        Returns:
            A complete QC report. ``overall_pass`` is derived from it; a failure
            is a normal outcome, not an exception.

        Raises:
            UndecodableVideoError: if the file cannot be opened at all, which is
                distinct from failing a QC dimension.
        """
        ...

    def extract_features(self, request: AnalysisRequest) -> BehaviouralFeatureSet:
        """Extract the activity's behavioural features (build spec 2.8).

        Only called after QC passes.

        Args:
            request: the recording and the participant's capability flags.

        Returns:
            A validated, capability-masked feature set for this activity.
        """
        ...

    def diagnostics(self) -> AnalysisDiagnostics:
        """Return non-clinical detail about the most recent analysis."""
        ...


def get_provider(config: PipelineConfig | None = None) -> AnalysisProvider:
    """Construct the provider for the configured mode.

    Args:
        config: pipeline configuration; read from the environment when omitted.

    Returns:
        A :class:`MockAnalysisProvider` or :class:`RealAnalysisProvider`.

    The import of the real provider is deliberately inside the branch. Build spec
    1.2 forbids heavy libraries on the dev laptop, and this is the line that
    enforces it: in mock mode nothing under ``lumasense_pipeline.real`` is ever
    imported, so ``torch`` cannot be pulled in by accident.
    """
    resolved = config if config is not None else PipelineConfig.from_env()

    if resolved.mode is AnalysisMode.MOCK:
        from .mock.provider import MockAnalysisProvider

        return MockAnalysisProvider(resolved)

    from .real.provider import RealAnalysisProvider

    return RealAnalysisProvider(resolved)
