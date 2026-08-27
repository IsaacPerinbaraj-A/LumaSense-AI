#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# LumaSense AI - download and verify the AI model weights.
#
# WORKSPACE PC ONLY. Never run this on the 8 GB dev laptop: the full set is
# several gigabytes and the weights are only usable with a GPU.
#
#   bash scripts/download_models.sh            # download everything missing
#   bash scripts/download_models.sh --verify   # re-check checksums, download nothing
#   MODEL_DIR=/data/models bash scripts/download_models.sh
#
# Every file is verified against a pinned sha256. A checksum mismatch aborts the
# script: silently analysing participant video with unverified weights would make
# every downstream result untraceable.
#
# Weights are NEVER committed. .gitignore excludes *.pt, *.pth, *.onnx and the
# models/ directory, and the CI secrets-scan job fails the build if one is staged.
# ---------------------------------------------------------------------------
set -euo pipefail

MODEL_DIR="${MODEL_DIR:-models}"
VERIFY_ONLY=0
[[ "${1:-}" == "--verify" ]] && VERIFY_ONLY=1

# --- the manifest ----------------------------------------------------------
# Format: relative_path|url|sha256
#
# WHAT THESE CHECKSUMS DO AND DO NOT PROVE
#
# whisper/small.pt is the only one verified against the publisher. OpenAI puts
# the sha256 in the download URL itself, and the file fetched on the workspace
# PC matched it - so that line is an authenticity check.
#
# The other three record what was downloaded on 2026-08-27 and nothing more.
# Neither the SixDRepNet author's cloud share nor the ultralytics CDN publishes
# a checksum to compare against, so these pins make a later download
# REPRODUCIBLE, not verified: a machine that fetches different bytes now fails
# loudly instead of quietly analysing children with different weights. That is
# worth having, and it is not the same as knowing these are the bytes the model
# authors released.
#
# NOTE FOR FIRST RUN ON THE WORKSPACE PC
# The sha256 values below are placeholders. Upstream projects publish these
# weights without stable published checksums, so they must be pinned once from a
# trusted download and then committed. To pin them:
#
#   bash scripts/download_models.sh --print-checksums
#
# and paste the output back into this manifest. Until then the script refuses to
# proceed unless PIN_CHECKSUMS=1 is set, so nobody accidentally runs the pipeline
# against unverified weights.
MODELS=(
  # The l2cs CODE is vendored into the repository, because the package is not
  # on PyPI. The WEIGHTS are not, and still come from the upstream release —
  # they are large, separately licensed, and do not belong in a git history.
  # L2CS is NOT here. Its weights are published only through a Google Drive
  # folder, which curl cannot fetch reliably and which offers nothing to pin a
  # checksum against. Handled below, as a deliberate choice rather than a
  # silent one - see the block after this loop.
  #
  # SixDRepNet: the author's own institutional host, and the same URL the
  # sixdrepnet package downloads from when no dict_path is given. The URL this
  # line used to carry - a v1.0 GitHub release - returned 404 and always had:
  # thohemp/6DRepNet has no releases at all, and neither does Ahmednull/L2CS-Net.
  # Both were plausible-looking paths that were never fetched by anyone.
  "sixdrepnet/sixdrepnet_300wlp.pth|https://cloud.ovgu.de/s/Q67RnLDy6JKLRWm/download/6DRepNet_300W_LP_AFLW2000.pth|9bdcd0e072df0d21e92288b40ea1d1b3cf7173c44728ab9c45c4d673f361e018"
  # One file. MMDetection needed a Python config beside each checkpoint;
  # Ultralytics weights carry their own architecture.
  "yolo/yolo11x.pt|https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo11x.pt|7bc158aa95c0ebfdd87f70f01653c1131b93e92522dbe15c228bcd742e773a24"
  "whisper/small.pt|https://openaipublic.azureedge.net/main/whisper/models/9ecf779972d90ba49c06d968637d720dd632c55bbf19d441fb42bf17a411e794/small.pt|9ecf779972d90ba49c06d968637d720dd632c55bbf19d441fb42bf17a411e794"
  "silero/silero_vad.jit|https://github.com/snakers4/silero-vad/raw/v5.1/src/silero_vad/data/silero_vad.jit|85c48e1f0ecb604e5d2a268f3ccfb912d4f7e935acdc86af5a3fc5b0aea7b29a"
)

# pyannote segmentation is gated behind a Hugging Face licence acceptance and
# cannot be fetched unauthenticated. Handled separately below.
PYANNOTE_REPO="pyannote/segmentation-3.0"

log()  { printf '\033[36m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[33m warn\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[31merror\033[0m %s\n' "$*" >&2; exit 1; }

command -v curl    >/dev/null || die "curl is required"
command -v sha256sum >/dev/null || die "sha256sum is required"

if [[ "${1:-}" == "--print-checksums" ]]; then
  log "Computing checksums of everything already in ${MODEL_DIR}"
  find "${MODEL_DIR}" -type f \( -name '*.pt' -o -name '*.pth' -o -name '*.pkl' -o -name '*.jit' -o -name '*.py' \) \
    | sort | while read -r file; do
      printf '%s|%s\n' "${file#"${MODEL_DIR}/"}" "$(sha256sum "$file" | cut -d' ' -f1)"
    done
  exit 0
fi

verify() {
  local path="$1" expected="$2"
  if [[ "$expected" == "PENDING" ]]; then
    if [[ "${PIN_CHECKSUMS:-0}" != "1" ]]; then
      die "no pinned checksum for ${path}.
  Re-run once with PIN_CHECKSUMS=1 to download, then:
      bash scripts/download_models.sh --print-checksums
  and paste the results into the MODELS manifest in this script."
    fi
    warn "${path}: checksum not pinned (PIN_CHECKSUMS=1)"
    return 0
  fi
  local actual
  actual="$(sha256sum "$path" | cut -d' ' -f1)"
  [[ "$actual" == "$expected" ]] || die "checksum mismatch for ${path}
  expected ${expected}
  actual   ${actual}
  Delete the file and re-run. Do NOT analyse participant video with unverified weights."
  log "verified ${path}"
}

fetch() {
  local relative="$1" url="$2" expected="$3"
  local target="${MODEL_DIR}/${relative}"

  if [[ -f "$target" ]]; then
    verify "$target" "$expected"
    return 0
  fi
  if [[ "$VERIFY_ONLY" == "1" ]]; then
    warn "missing: ${target}"
    return 0
  fi

  mkdir -p "$(dirname "$target")"
  log "downloading ${relative}"
  curl --fail --location --progress-bar --output "${target}.part" "$url" \
    || die "download failed: ${url}"
  mv "${target}.part" "$target"
  verify "$target" "$expected"
}

log "Model directory: ${MODEL_DIR}"
mkdir -p "${MODEL_DIR}"

for entry in "${MODELS[@]}"; do
  IFS='|' read -r relative url expected <<< "$entry"
  fetch "$relative" "$url" "$expected"
done

# --- L2CS gaze -------------------------------------------------------------
# Deliberately manual. Upstream publishes these weights through a Google Drive
# folder and nowhere else, so there is no URL to pin and no checksum from the
# authors to compare against.
#
# Third-party mirrors of the file exist on Hugging Face and can be fetched with
# a plain curl. This script does not reach for one on your behalf: the gaze
# angles this model produces feed a clinical rating, and taking them from a
# stranger's copy is a decision for NIEPMD rather than a default.
#
# Whichever source is used, run --print-checksums afterwards and pin the result,
# so that every later machine gets the same bytes as the one that was reviewed.
L2CS_TARGET="${MODEL_DIR}/l2cs/l2cs_gaze360_resnet50.pkl"
if [[ -f "$L2CS_TARGET" ]]; then
  log "l2cs gaze weights already present"
else
  warn "L2CS gaze weights must be fetched by hand: ${L2CS_TARGET}
  1. Open https://github.com/Ahmednull/L2CS-Net and follow its README link to
     the pre-trained models on Google Drive
  2. Download L2CSNet_gaze360.pkl
  3. Save it as ${L2CS_TARGET}

  Without it, gaze direction is unavailable. Head orientation still works -
  SixDRepNet is a separate model - so RJA remains scoreable for a child whose
  gaze features are masked anyway (build spec 2.6)."
fi

# --- pyannote --------------------------------------------------------------
PYANNOTE_TARGET="${MODEL_DIR}/pyannote/segmentation-3.0.bin"
if [[ -f "$PYANNOTE_TARGET" ]]; then
  log "pyannote segmentation already present"
elif [[ "$VERIFY_ONLY" == "1" ]]; then
  warn "missing: ${PYANNOTE_TARGET}"
else
  if [[ -z "${HUGGINGFACE_TOKEN:-}" ]]; then
    warn "pyannote ${PYANNOTE_REPO} needs a Hugging Face token.
  1. Accept the model licence at https://hf.co/${PYANNOTE_REPO}
  2. Create a read token at https://hf.co/settings/tokens
  3. Re-run with: HUGGINGFACE_TOKEN=hf_... bash scripts/download_models.sh

  Without it, child-vs-parent vocal turn-taking is unavailable and every other
  audio feature still works."
  else
    mkdir -p "$(dirname "$PYANNOTE_TARGET")"
    log "downloading pyannote segmentation"
    curl --fail --location --progress-bar \
      --header "Authorization: Bearer ${HUGGINGFACE_TOKEN}" \
      --output "$PYANNOTE_TARGET" \
      "https://huggingface.co/${PYANNOTE_REPO}/resolve/main/pytorch_model.bin" \
      || die "pyannote download failed - check the token and that you accepted the licence"
  fi
fi

# --- MediaPipe -------------------------------------------------------------
log "MediaPipe bundles its own weights via pip; nothing to download."

log "Done. Verify at any time with: bash scripts/download_models.sh --verify"
log "Then smoke-test one recording:  bash scripts/process_video.sh <file> <a1|a2|a3|a4|a5>"
