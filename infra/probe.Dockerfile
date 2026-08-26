# ---------------------------------------------------------------------------
# LumaSense AI — hardware probe.
#
#   docker build -f infra/probe.Dockerfile -t lumasense-probe infra/
#   docker run --rm --gpus all lumasense-probe
#
# Build context is infra/.
#
# Answers, on the real machine, what cannot be answered on the development
# laptop: whether this GPU runs the stack LumaSense Detect needs, and what the
# replacement detector and tracker actually return.
#
# Run this BEFORE building the GPU worker. The worker image is several gigabytes
# and takes a long time; this is a few hundred megabytes and takes minutes, and
# it fails fast with a readable reason rather than at the first analysis.
#
# Deliberately unpinned. A probe's job is to discover what the current wheels do
# on this hardware — pinning would just assert the guess being tested.
# ---------------------------------------------------------------------------

FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# OpenCV and the audio stack need these at import time. libgl1 in particular:
# without it `import cv2` fails with an error that names no missing package.
RUN apt-get update \
    && apt-get install --no-install-recommends -y \
        ffmpeg libgl1 libglib2.0-0 libsm6 libxext6 \
    && rm -rf /var/lib/apt/lists/*

# CUDA 12.8 wheels. This is the whole point of the probe: 12.8 is the first
# CUDA release with Blackwell (sm_120) support, and the currently pinned
# torch 2.5.1 ships 12.4 — which has no kernels for an RTX 50-series card.
RUN pip install --index-url https://download.pytorch.org/whl/cu128 \
        torch torchvision

# The replacement for mmdet. Pure PyTorch with no compiled CUDA extensions,
# which is what makes it portable across torch versions — the property mmcv
# lacks and the reason it blocks the upgrade.
RUN pip install ultralytics

# The packages that are kept. They must survive the newer torch, and that is
# not obvious for the two older gaze models, so the probe reports each one.
RUN pip install \
        opencv-python-headless \
        mediapipe \
        openai-whisper \
        silero-vad \
        pyannote.audio \
        soundfile

COPY probe/gpu_probe.py /srv/gpu_probe.py
WORKDIR /srv

CMD ["python", "gpu_probe.py"]
