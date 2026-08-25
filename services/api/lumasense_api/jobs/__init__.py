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
    if settings.mode != "real":
        return MockJobQueue()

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
