"""The analysis job queue, behind a provider seam.

Processing one recording is a chain: quality control, then feature detection,
then profiling, then a report refresh. Each stage needs the one before it to
have succeeded, and the whole thing runs on the workspace PC's GPU — never
here.

So the API never calls Celery. It asks a :class:`JobQueue` to enqueue a chain
and records what it was told. Two implementations:

``mock``
    Records the request and marks it queued. Nothing runs, nothing is imported,
    no broker is contacted. The web app sees a job move through its states
    because the mock advances it, not because a GPU did anything.

``real``
    Celery over Redis, dispatching to the worker. Imported lazily.

**The queue is never the record of truth.** A job's state lives in the
``analysis_jobs`` table, written in the same transaction as whatever triggered
it. A broker that loses a message must not also lose the fact that work was
owed — the row is what a retry is rebuilt from.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Protocol

from lumasense_shared.generated.constants import JobStage

#: The order stages run in. Each depends on the one before, so a failure part
#: way through leaves the later stages un-run rather than running on nothing.
STAGE_CHAIN: tuple[JobStage, ...] = (
    JobStage.QC,
    JobStage.DETECT,
    JobStage.PROFILE,
    JobStage.REPORT_REFRESH,
)


class QueueError(RuntimeError):
    """The job could not be enqueued."""


@dataclass(frozen=True, slots=True)
class EnqueuedChain:
    """What the queue accepted."""

    #: Correlates the database rows with the broker's own task ids.
    correlation_id: str
    stages: tuple[JobStage, ...]
    task_ids: tuple[str, ...]


class JobQueue(Protocol):
    """What the API needs from a task queue."""

    @property
    def mode(self) -> str:
        """Which implementation this is.

        Returns:
            ``mock`` or ``real``.
        """
        ...

    def enqueue_analysis(
        self,
        video_id: uuid.UUID,
        stages: tuple[JobStage, ...] = STAGE_CHAIN,
    ) -> EnqueuedChain:
        """Queue the analysis chain for one recording.

        Args:
            video_id: the recording to process.
            stages: the stages to run, in order.

        Returns:
            What was accepted.

        Raises:
            QueueError: if the broker refuses.
        """
        ...

    def cancel(self, correlation_id: str) -> None:
        """Stop a chain that has not finished.

        Args:
            correlation_id: the chain to cancel.
        """
        ...
