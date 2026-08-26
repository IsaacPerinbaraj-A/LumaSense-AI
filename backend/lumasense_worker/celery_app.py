"""The Celery application.

Imports Celery at module scope, unlike the rest of the package. This module is
the worker's entry point and is only ever loaded by a running worker, so there is
nothing to protect the laptop from here — and the alternative, a lazily-built
application, would mean the worker could not be started with the standard
``celery -A`` command.

The settings below are chosen for what this system does with them, not copied
from a template:

``task_acks_late``
    A message is acknowledged when the task finishes, not when it is picked up.
    A worker killed mid-analysis puts the recording back on the queue instead of
    losing it. A video that silently never gets analysed is worse than one
    analysed twice, because nobody is told.

``worker_prefetch_multiplier = 1``
    Detection over a five-minute recording takes minutes and the spread is wide.
    Prefetching would leave one worker holding a queue of recordings while
    another sits idle.

``task_reject_on_worker_lost``
    The same reasoning as late acknowledgement, for a hard kill or an OOM — and
    a GPU task getting OOM-killed is a real possibility on an 8 GB card.

Two queues, because the work is not alike. Quality control and detection need the
GPU and run one or two at a time; profiling and report rendering are CPU-only and
cheap. Splitting them stops a queue of report renders sitting behind a video.
"""

from __future__ import annotations

from celery import Celery

from lumasense_worker.settings import get_settings

#: The queue for stages that need the GPU.
GPU_QUEUE = "lumasense.gpu"

#: The queue for stages that do not.
CPU_QUEUE = "lumasense.cpu"


def build_app() -> Celery:
    """Construct the Celery application from configuration.

    Returns:
        The configured application.

    Raises:
        ConfigError: if no broker is configured.
    """
    settings = get_settings()
    application = Celery("lumasense", broker=settings.broker_url, backend=settings.result_backend)

    application.conf.update(
        # `tasks` is imported for its side effect of registering the four task
        # names the API routes to. Without it a worker starts, consumes, and
        # rejects everything as unregistered.
        imports=("lumasense_worker.tasks",),
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        worker_prefetch_multiplier=1,
        task_soft_time_limit=settings.task_soft_time_limit_s,
        task_time_limit=settings.task_time_limit_s,
        task_track_started=True,
        # JSON only. Pickle would let a compromised broker execute code in a
        # process that holds database credentials and decrypted video.
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        task_routes={
            "lumasense_worker.tasks.run_quality_control": {"queue": GPU_QUEUE},
            "lumasense_worker.tasks.run_detection": {"queue": GPU_QUEUE},
            "lumasense_worker.tasks.run_profile": {"queue": CPU_QUEUE},
            "lumasense_worker.tasks.refresh_report": {"queue": CPU_QUEUE},
        },
        task_default_queue=CPU_QUEUE,
        # Results are read by the API to report chain progress. A day is long
        # enough for that and short enough that Redis does not accumulate the
        # analysis history of every participant.
        result_expires=86400,
    )
    return application


#: The application `celery -A lumasense_worker.celery_app worker` resolves.
app = build_app()
