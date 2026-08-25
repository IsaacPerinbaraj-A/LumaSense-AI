# ---------------------------------------------------------------------------
# LumaSense AI — the API service.
#
#   docker build -f infra/api.Dockerfile -t lumasense-api .
#
# Build context is the REPOSITORY ROOT, not this directory: the API installs
# lumasense_shared, lumasense_pipeline and lumasense_ml from the monorepo.
#
# Deliberately CPU-only and small. The API never decodes video and never loads
# a model — it hands work to the worker. Nothing from pipeline/requirements.txt
# (torch, OpenCV, MediaPipe) is installed here, and services/api/tests/
# test_api_laptop_safety.py is what keeps it that way.
# ---------------------------------------------------------------------------

FROM python:3.12-slim-bookworm AS base

# Pinned by digest-free tag on purpose: the base is rebuilt for security
# updates, and pinning a digest here would freeze known CVEs into the image.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv

# --- dependencies ----------------------------------------------------------
# Copied before the source so a code change does not reinstall the world.
COPY packages/shared/python/requirements.txt packages/shared/python/
COPY services/api/requirements.txt services/api/requirements-real.txt services/api/
RUN pip install --require-hashes=false \
        -r services/api/requirements.txt \
        -r services/api/requirements-real.txt

# --- the packages ----------------------------------------------------------
COPY packages/shared/python packages/shared/python
COPY services/api services/api
RUN pip install --no-deps -e packages/shared/python

# The API imports lumasense_shared and its own package. Both reach the
# interpreter through PYTHONPATH rather than an install, so an editable source
# tree in a bind mount behaves the same as the baked-in copy.
ENV PYTHONPATH=/srv/services/api:/srv/packages/shared/python

# --- runtime user ----------------------------------------------------------
# Never root. This process holds database credentials and mints signed URLs for
# video of children; a container escape should not begin with uid 0.
RUN useradd --system --uid 10001 --home /srv --shell /usr/sbin/nologin lumasense \
    && chown -R lumasense:lumasense /srv
USER lumasense

EXPOSE 8000

# Compose owns the healthcheck so the readiness path is declared next to the
# dependency graph that uses it. /health/ready touches the database; /health
# does not, and is what a liveness probe should use.
#
# `--factory`: the application is built once configuration is in the
# environment, rather than at import time.
CMD ["uvicorn", "lumasense_api.main:asgi_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-server-header"]
