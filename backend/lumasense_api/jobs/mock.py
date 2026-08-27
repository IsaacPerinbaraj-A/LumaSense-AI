"""Mock job queue.

Accepts chains, runs nothing. Contacts no broker and imports no Celery, so the
whole media API is exercisable on a laptop with no Redis and no worker.

Task ids are derived from the video id and stage rather than randomly generated:
two runs of the demo produce the same ids, which is what makes a screenshot
comparable and a test deterministic.
"""

from __future__ import annotations

import uuid

from lumasense_api.jobs.provider import STAGE_CHAIN, EnqueuedChain
from lumasense_shared.generated.constants import JobStage

#: Namespace for deriving deterministic task ids. Arbitrary but fixed.
_TASK_NAMESPACE = uuid.UUID("9f2c1f4e-6d3a-4f57-9c1b-2f0a7d5e8b13")


class MockJobQueue:
    """A queue that records what it was asked to do."""

    def __init__(self) -> None:
        self.enqueued: list[EnqueuedChain] = []
        self.dispatched: list[str] = []
        self.cancelled: list[str] = []

    @property
    def mode(self) -> str:
        """Which implementation this is.

        Returns:
            Always ``mock``.
        """
        return "mock"

    def enqueue_analysis(
        self,
        video_id: uuid.UUID,
        stages: tuple[JobStage, ...] = STAGE_CHAIN,
    ) -> EnqueuedChain:
        """Record a chain without running it.

        Args:
            video_id: the recording to process.
            stages: the stages to run, in order.

        Returns:
            The recorded chain.
        """
        correlation = str(uuid.uuid5(_TASK_NAMESPACE, str(video_id)))
        chain = EnqueuedChain(
            correlation_id=correlation,
            stages=tuple(stages),
            task_ids=tuple(
                str(uuid.uuid5(_TASK_NAMESPACE, f"{video_id}:{stage.value}")) for stage in stages
            ),
        )
        self.enqueued.append(chain)
        return chain

    def dispatch(self, correlation_id: str) -> None:
        """Record a release without running anything.

        There is nothing to hold back, so an id this queue never issued is not
        an error here: nothing was going to run under it either way.

        Args:
            correlation_id: the chain to release.
        """
        self.dispatched.append(correlation_id)

    def cancel(self, correlation_id: str) -> None:
        """Record a cancellation.

        Args:
            correlation_id: the chain to cancel.
        """
        self.cancelled.append(correlation_id)
