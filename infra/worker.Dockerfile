# ---------------------------------------------------------------------------
# LumaSense AI — the analysis worker.
#
#   CPU only (profile and report queues):
#     docker build -f infra/worker.Dockerfile --target cpu -t lumasense-worker .
#
#   GPU (quality control and detection):
#     docker build -f infra/worker.Dockerfile --target gpu -t lumasense-worker-gpu .
#
# Build context is the REPOSITORY ROOT.
#
# Two targets because the work is not alike. Profiling and report rendering are
# pure-Python and cheap; quality control and detection load several models onto
# a GPU. Building one image for both would put a multi-gigabyte torch install
# into the container that renders PDFs.
#
# No CUDA base image. The PyTorch CUDA wheels carry their own CUDA runtime, so
# what the container needs from the host is the NVIDIA driver, which the NVIDIA
# container runtime provides (`gpus: all` in docker-compose.yml). A CUDA base
# would add several gigabytes to duplicate what the wheels already ship.
# ---------------------------------------------------------------------------

FROM python:3.12-slim-bookworm AS cpu

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv

# --- system libraries ------------------------------------------------------
# WeasyPrint renders the report through Pango and Cairo, which are system
# libraries rather than wheels. fonts-noto-core and fonts-noto-extra carry the
# Tamil glyphs: without them a Tamil report renders as a page of empty boxes,
# and it renders that way silently.
RUN apt-get update \
    && apt-get install --no-install-recommends -y \
        libpango-1.0-0 \
        libpangoft2-1.0-0 \
        libharfbuzz0b \
        libcairo2 \
        libgdk-pixbuf-2.0-0 \
        fonts-noto-core \
        fonts-noto-extra \
    && rm -rf /var/lib/apt/lists/*

# --- dependencies ----------------------------------------------------------
COPY packages/shared/python/requirements.txt packages/shared/python/
COPY services/api/requirements.txt services/api/requirements-real.txt services/api/
COPY services/worker/requirements.txt services/worker/
RUN pip install -r services/worker/requirements.txt

# --- the packages ----------------------------------------------------------
COPY packages/shared/python packages/shared/python
COPY pipeline pipeline
COPY ml ml
COPY services/api services/api
COPY services/worker services/worker
RUN pip install --no-deps -e packages/shared/python

ENV PYTHONPATH=/srv/services/worker:/srv/services/api:/srv/pipeline:/srv/ml:/srv/packages/shared/python

# --- scratch space ---------------------------------------------------------
# Where a recording is decoded. Container-local and never a shared volume: for
# the length of one analysis a child's video sits here unencrypted, and the
# worker deletes it in a finally block. Backing this with a network or backed-up
# volume would defeat that.
ENV LUMASENSE_WORK_DIR=/var/tmp/lumasense

RUN useradd --system --uid 10002 --home /srv --shell /usr/sbin/nologin lumasense \
    && mkdir -p /var/tmp/lumasense \
    && chown -R lumasense:lumasense /srv /var/tmp/lumasense
USER lumasense

CMD ["celery", "-A", "lumasense_worker.celery_app", "worker", "-Q", "lumasense.cpu", "-c", "2", "--loglevel=info"]


# ---------------------------------------------------------------------------
# GPU target: everything above, plus the vision and audio stack.
# ---------------------------------------------------------------------------
FROM cpu AS gpu

USER root

# OpenCV and the decoders need these. libgl1 in particular: without it
# `import cv2` fails at load with an error that names no missing package.
RUN apt-get update \
    && apt-get install --no-install-recommends -y \
        ffmpeg \
        libgl1 \
        libglib2.0-0 \
        libsm6 \
        libxext6 \
    && rm -rf /var/lib/apt/lists/*

# The heavy half. Kept in its own layer so a change to worker code does not
# reinstall several gigabytes of wheels.
COPY pipeline/requirements.txt pipeline/requirements-mock.txt pipeline/
RUN pip install -r pipeline/requirements.txt

# Model weights are NOT baked in. They are large, they are licensed
# individually, and an image that carried them could not be pushed to a
# registry NIEPMD does not control. Mounted at runtime; see
# docs/WORKSPACE_SETUP.md.
ENV LUMASENSE_MODEL_DIR=/models
RUN mkdir -p /models && chown lumasense:lumasense /models

USER lumasense

# Concurrency 1. Two detection tasks on one 8 GB card exhaust VRAM, and the
# failure is an OOM kill part-way through a child's recording.
CMD ["celery", "-A", "lumasense_worker.celery_app", "worker", "-Q", "lumasense.gpu", "-c", "1", "--loglevel=info"]
