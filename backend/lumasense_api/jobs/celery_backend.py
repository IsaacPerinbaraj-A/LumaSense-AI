"""Celery job queue. Workspace PC and deployment only.

``celery`` is imported inside the method that needs it, never at module scope,
so importing this package does not pull a broker client into a web process.

The chain is built with Celery's ``chain`` primitive rather than by each task
enqueuing the next. A task that queues its successor has no way to be cancelled
part-way and no single id to report progress against; a chain has both.

Task **names** are used rather than imported functions. The worker owns the
implementations — they load torch, OpenCV and MediaPipe — and importing them
here would drag the entire GPU stack into the API (build spec 1.2).
"""

from __future__ import annotations

import uuid
from typing import Any

from lumasense_api.jobs.provider import STAGE_CHAIN, EnqueuedChain, QueueError
from lumasense_shared.generated.constants import JobStage

#: Task names, resolved by the worker. Kept in one place so a rename is a single
#: edit rather than a silent routing failure.
TASK_NAMES: dict[JobStage, str] = {
    JobStage.QC: "lumasense_worker.tasks.run_quality_control",
    JobStage.DETECT: "lumasense_worker.tasks.run_detection",
    JobStage.PROFILE: "lumasense_worker.tasks.run_profile",
    JobStage.REPORT_REFRESH: "lumasense_worker.tasks.refresh_report",
}


class CeleryJobQueue:
    """A queue backed by Celery over Redis."""

    def __init__(self, broker_url: str, result_backend: str) -> None:
        if not broker_url:
            message = "LUMASENSE_CELERY_BROKER_URL is required in real mode"
            raise QueueError(message)
        self._broker_url = broker_url
        self._result_backend = result_backend or broker_url
        self._app: Any | None = None

    @property
    def mode(self) -> str:
        """Which implementation this is.

        Returns:
            Always ``real``.
        """
        return "real"

    def _get_app(self) -> Any:
        """Build the Celery application on first use.

        Returns:
            The application.

        Raises:
            QueueError: if Celery is not installed, which means this process was
                started in real mode without the deployment requirements.
        """
        if self._app is None:
            try:
                from celery import Celery
            except ImportError as error:  # pragma: no cover - deployment only
                message = (
                    "LUMASENSE_MODE=real needs celery; " "install backend/requirements-real.txt"
                )
                raise QueueError(message) from error
            self._app = Celery(
                "lumasense",
                broker=self._broker_url,
                backend=self._result_backend,
            )
        return self._app

    def enqueue_analysis(
        self,
        video_id: uuid.UUID,
        stages: tuple[JobStage, ...] = STAGE_CHAIN,
    ) -> EnqueuedChain:
        """Queue the analysis chain.

        Args:
            video_id: the recording to process.
            stages: the stages to run, in order.

        Returns:
            What the broker accepted.

        Raises:
            QueueError: if the broker refuses.
        """
        app = self._get_app()
        try:
            from celery import chain as celery_chain
        except ImportError as error:  # pragma: no cover - deployment only
            message = "celery is not installed"
            raise QueueError(message) from error

        signatures = [
            app.signature(TASK_NAMES[stage], kwargs={"video_id": str(video_id)}, immutable=True)
            for stage in stages
        ]
        try:
            result = celery_chain(*signatures).apply_async()
        except Exception as error:  # pragma: no cover - deployment only
            message = "could not enqueue the analysis chain"
            raise QueueError(message) from error

        ids: list[str] = []
        node: Any | None = result
        while node is not None:
            ids.append(str(node.id))
            node = getattr(node, "parent", None)

        return EnqueuedChain(
            correlation_id=str(result.id),
            stages=tuple(stages),
            task_ids=tuple(reversed(ids)),
        )

    def dispatch(self, correlation_id: str) -> None:
        """Release the chain, which the broker is already holding.

        Nothing to do: ``apply_async`` handed the message to Redis before this
        call, so the work is releasable from the moment it is enqueued. What
        keeps it correct in practice is that a worker takes a few milliseconds
        to pick the message up, by which time the caller's transaction has
        committed — but that is latency, not a guarantee, and it is not one
        this class can make.

        The call is kept rather than removed from the protocol because the
        ordering has to be stated somewhere. A caller written against a queue
        with no ``dispatch`` learns nothing about when it may commit, and the
        inline queue — the one that genuinely starts work on the spot — has no
        way to be correct without it.

        Args:
            correlation_id: the chain, which the broker already routes by its
                own task id.
        """
        del correlation_id

    def cancel(self, correlation_id: str) -> None:
        """Revoke a chain that has not finished.

        Args:
            correlation_id: the chain to cancel.
        """
        self._get_app().control.revoke(correlation_id, terminate=False)
