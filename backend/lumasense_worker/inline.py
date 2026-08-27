"""The analysis chain, run in this process instead of on a broker.

The third :class:`~lumasense_api.jobs.provider.JobQueue`. Mock records that a
job was requested and runs nothing; Celery needs Redis and a separate worker;
this runs the real four stages on a background thread in the API process.

**Why this is worth having, rather than a shortcut.** A study of this size —
low thousands of recordings over eighteen months, nobody waiting in real time —
does not need a broker. Redis and Celery buy horizontal scaling and durable
retries, and cost an institution with no DevOps two more services to keep
alive. On one machine the same work runs here with no infrastructure at all.

**Why a thread rather than the request.** A real GPU analysis takes minutes. Run
inline, it would hold an HTTP connection open until it finished or the client
gave up. The endpoint returns as soon as the work is accepted, exactly as it
does with Celery.

**Why enqueueing does not start it.** There is no broker between the caller and
the work here, so the thread would begin reading the database while the caller
still had the job rows uncommitted in its own transaction. Enqueueing builds
the thread; ``dispatch`` starts it, after the caller has committed.

**What is genuinely lost.** A process killed mid-analysis loses the run: there
is no broker holding the message, so nothing redelivers it. The job rows still
say `running`, which is how an operator sees it, and the recording can be
re-analysed. Celery survives that; this does not. It is the honest cost of
having no broker, and it is why `infra/` still exists for a deployment that
outgrows one machine.
"""

from __future__ import annotations

import logging
import threading
import uuid
from typing import Any

from lumasense_api.jobs.provider import STAGE_CHAIN, EnqueuedChain, QueueError
from lumasense_shared.generated.constants import JobStage

logger = logging.getLogger("lumasense.inline")

#: The stage functions, resolved lazily so importing this module pulls in
#: neither the pipeline nor the models.
_STEPS: dict[JobStage, str] = {
    JobStage.QC: "run_quality_control",
    JobStage.DETECT: "run_detection",
    JobStage.PROFILE: "run_profile",
    JobStage.REPORT_REFRESH: "refresh_report",
}


class InlineJobQueue:
    """Runs the analysis chain on a background thread in this process."""

    def __init__(self) -> None:
        # Prepared but not started. This is the whole reason enqueueing and
        # dispatching are separate calls: an unstarted thread costs nothing and
        # reads nothing, so it can be built inside the caller's transaction and
        # released once that transaction has committed the rows it will read.
        self._prepared: dict[str, threading.Thread] = {}
        self._started: dict[str, threading.Thread] = {}

    @property
    def mode(self) -> str:
        """Which implementation this is.

        Returns:
            Always ``inline``.
        """
        return "inline"

    def enqueue_analysis(
        self,
        video_id: uuid.UUID,
        stages: tuple[JobStage, ...] = STAGE_CHAIN,
    ) -> EnqueuedChain:
        """Prepare the chain's thread without starting it.

        The thread runs when :meth:`dispatch` is called. Starting it here
        instead would race the caller's own transaction: the thread opens its
        own database session within microseconds, and the job rows and the
        recording's new status are not committed until the caller's request
        ends. Under READ COMMITTED the thread would see neither.

        Args:
            video_id: the recording to process.
            stages: the stages to run, in order.

        Returns:
            What was accepted. The task ids are generated here rather than by a
            broker, and are what the API writes onto the job rows so a running
            stage can still find its own row.
        """
        correlation_id = str(uuid.uuid4())
        task_ids = tuple(str(uuid.uuid4()) for _ in stages)

        thread = threading.Thread(
            target=self._run_chain,
            args=(video_id, stages, task_ids),
            name=f"lumasense-analysis-{correlation_id[:8]}",
            # Daemon: a shutdown should not be held open by an analysis. The
            # run is lost either way — see the module docstring — and hanging
            # the process is the worse of the two outcomes.
            daemon=True,
        )
        self._prepared[correlation_id] = thread

        return EnqueuedChain(
            correlation_id=correlation_id,
            stages=tuple(stages),
            task_ids=task_ids,
        )

    def dispatch(self, correlation_id: str) -> None:
        """Start the prepared chain.

        Args:
            correlation_id: the chain to release.

        Raises:
            QueueError: if nothing was prepared under this id. That means
                either a double dispatch or an id from somewhere else, and both
                mean a recording someone believes is being analysed is not.
                Returning quietly would hide that until a clinician noticed a
                report that never arrived.
        """
        thread = self._prepared.pop(correlation_id, None)
        if thread is None:
            message = f"no analysis chain is waiting under correlation id {correlation_id}"
            raise QueueError(message)
        self._started[correlation_id] = thread
        thread.start()

    def _run_chain(
        self,
        video_id: uuid.UUID,
        stages: tuple[JobStage, ...],
        task_ids: tuple[str, ...],
    ) -> None:
        """Run every stage in order, on this thread.

        Each stage decides for itself whether to run — the same
        `blocking_reason` check the Celery path relies on — so a recording that
        fails quality control is not profiled, here or there.

        Args:
            video_id: the recording.
            stages: the stages, in order.
            task_ids: the id written on each stage's job row.
        """
        # Imported here, not at module scope: this pulls in the pipeline and the
        # models, and the API process should not carry them until it runs one.
        from lumasense_worker import steps
        from lumasense_worker.db import task_session

        for stage, task_id in zip(stages, task_ids, strict=False):
            step: Any = getattr(steps, _STEPS[stage])
            try:
                with task_session() as session:
                    job = steps.claim_job(
                        session,
                        video_id=video_id,
                        stage=stage,
                        task_id=task_id,
                    )
                    outcome = step(session, video_id)
                    steps.finish_job(job, outcome)
                logger.info("stage %s: %s", stage, outcome.detail)
            except Exception:
                # One stage failing must not take the thread down silently and
                # leave the remaining rows at `queued` forever. The bookkeeping
                # runs in its own transaction for the same reason it does in
                # the Celery path: the failed stage's transaction rolled back.
                logger.exception("stage %s failed", stage)
                self._record_failure(video_id, stage, task_id)
                return

    def _record_failure(
        self,
        video_id: uuid.UUID,
        stage: JobStage,
        task_id: str,
    ) -> None:
        """Mark a stage failed, in a transaction of its own.

        Args:
            video_id: the recording.
            stage: which stage.
            task_id: the stage's task id.
        """
        from lumasense_worker.db import task_session
        from lumasense_worker.steps import claim_job, fail_job

        try:
            with task_session() as session:
                job = claim_job(session, video_id=video_id, stage=stage, task_id=task_id)
                fail_job(job, "the stage failed unexpectedly")
        except Exception:  # pragma: no cover - the database is already in trouble
            logger.exception("could not record the failure of stage %s", stage)

    def cancel(self, correlation_id: str) -> None:
        """Stop a chain that has not finished.

        A thread cannot be interrupted safely part-way through a database
        transaction, so this does not try. The stages are short and each one
        re-checks whether it should run, so a cancelled chain stops at the next
        boundary rather than mid-stage.

        A chain that was prepared and never dispatched is dropped here too — it
        holds an unstarted thread object, which never becomes an OS thread but
        would otherwise sit in the dictionary for the life of the process.

        Args:
            correlation_id: the chain to cancel.
        """
        self._prepared.pop(correlation_id, None)
        self._started.pop(correlation_id, None)
