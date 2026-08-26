"""The analysis job queue: the provider seam and its implementations."""

from functools import lru_cache

from lumasense_api.jobs.mock import MockJobQueue
from lumasense_api.jobs.provider import (
    STAGE_CHAIN,
    EnqueuedChain,
    JobQueue,
    QueueError,
)
from lumasense_api.settings import get_settings


@lru_cache(maxsize=1)
def get_queue() -> JobQueue:
    """Return the configured job queue.

    ``mock`` is the default, so an unconfigured process cannot dispatch work to
    a broker it was not told about — or hang waiting for one that is not there.

    Returns:
        The queue.
    """
    settings = get_settings()
    mode = settings.effective_queue_mode

    if mode == "mock":
        return MockJobQueue()

    if mode == "inline":
        # The real four stages, on a background thread in this process. What a
        # single-machine deployment wants: genuine analysis without running a
        # broker and a separate worker for a few thousand recordings.
        #
        # Imported here so the API never carries the pipeline unless it is
        # actually going to run one.
        from lumasense_worker.inline import InlineJobQueue

        return InlineJobQueue()

    # Imported here, not at module scope, so no web process loads Celery.
    from lumasense_api.jobs.celery_backend import CeleryJobQueue

    return CeleryJobQueue(
        broker_url=settings.celery_broker_url,
        result_backend=settings.celery_result_backend,
    )


__all__ = [
    "STAGE_CHAIN",
    "EnqueuedChain",
    "JobQueue",
    "MockJobQueue",
    "QueueError",
    "get_queue",
]
