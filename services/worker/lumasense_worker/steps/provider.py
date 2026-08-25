"""The analysis provider, built once per worker process.

Constructing the real provider loads several models onto the GPU. That takes
tens of seconds and a few gigabytes of VRAM, so doing it per task would make the
load time dominate the analysis and would thrash the card. A Celery worker
process outlives its tasks, so the provider is cached for the life of the
process and reused.

Nothing here imports the pipeline's real implementation. ``get_provider()``
decides from ``LUMASENSE_MODE``, and in mock mode the heavy modules are never
touched — which is what lets this module be imported on the laptop.
"""

from __future__ import annotations

from functools import lru_cache

from lumasense_pipeline import AnalysisProvider, get_provider


@lru_cache(maxsize=1)
def analysis_provider() -> AnalysisProvider:
    """Return the process-wide analysis provider.

    Returns:
        The provider selected by ``LUMASENSE_MODE``.
    """
    return get_provider()


def reset_provider() -> None:
    """Drop the cached provider.

    Used by tests that switch modes, and by a worker asked to reload models
    without restarting.
    """
    analysis_provider.cache_clear()
