#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# LumaSense AI - analyse one recording from the command line.
#
# The quickest way to check the pipeline end to end without the API, the queue or
# the database.
#
#   # Mock mode: works anywhere, no file needed, no GPU.
#   bash scripts/process_video.sh --mock --activity a3
#
#   # Real mode: workspace PC, after scripts/download_models.sh.
#   bash scripts/process_video.sh recording.mp4 --activity a3
#
# Options:
#   --activity a1|a2|a3|a4|a5   which protocol activity (required)
#   --mock                      force mock mode, ignore the file
#   --participant CODE          participant code, default MUL-0001
#   --scenario NAME             mock only: force a scenario, e.g. qc_failed_lighting
#   --no-point / --no-reach     clear a capability flag, to see masking at work
#   --no-vision / --no-hearing  clear a sensory capability flag
#   --json                      print the raw feature JSON instead of a summary
# ---------------------------------------------------------------------------
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

VIDEO=""
ACTIVITY=""
PARTICIPANT="MUL-0001"
SCENARIO=""
MODE="${LUMASENSE_MODE:-real}"
JSON_OUT=0
FLAGS=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --activity)    ACTIVITY="$2"; shift 2 ;;
    --participant) PARTICIPANT="$2"; shift 2 ;;
    --scenario)    SCENARIO="$2"; shift 2 ;;
    --mock)        MODE="mock"; shift ;;
    --json)        JSON_OUT=1; shift ;;
    --no-point)    FLAGS="${FLAGS} pointing_possible"; shift ;;
    --no-reach)    FLAGS="${FLAGS} reaching_possible"; shift ;;
    --no-vision)   FLAGS="${FLAGS} vision_adequate"; shift ;;
    --no-hearing)  FLAGS="${FLAGS} hearing_adequate"; shift ;;
    -h|--help)     sed -n '2,25p' "${BASH_SOURCE[0]}"; exit 0 ;;
    -*)            echo "unknown option: $1" >&2; exit 2 ;;
    *)             VIDEO="$1"; shift ;;
  esac
done

[[ -n "$ACTIVITY" ]] || { echo "error: --activity is required (a1..a5)" >&2; exit 2; }
if [[ "$MODE" == "real" && -z "$VIDEO" ]]; then
  echo "error: real mode needs a video file. Use --mock to run without one." >&2
  exit 2
fi
if [[ -n "$VIDEO" && ! -f "$VIDEO" ]]; then
  echo "error: no such file: $VIDEO" >&2
  exit 2
fi

export LUMASENSE_MODE="$MODE"
export PYTHONPATH="${REPO_ROOT}/packages/shared/python:${REPO_ROOT}/pipeline:${PYTHONPATH:-}"

python - "$VIDEO" "$ACTIVITY" "$PARTICIPANT" "$SCENARIO" "$JSON_OUT" "$FLAGS" <<'PYTHON'
"""Analyse one recording and print a human-readable summary."""
import json
import sys
from pathlib import Path

from lumasense_pipeline import AnalysisRequest, PipelineConfig, VideoRef, get_provider
from lumasense_pipeline.orchestrator import analyse
from lumasense_shared import ACTIVITIES, Activity
from lumasense_shared.masking import CapabilityProfile, describe_masked_flags

video_path, activity_key, participant, scenario, json_out, flag_words = sys.argv[1:7]

activity = Activity(activity_key.lower())
info = ACTIVITIES[activity]

cleared = set(flag_words.split())
capabilities = CapabilityProfile(
    pointing_possible="pointing_possible" not in cleared,
    reaching_possible="reaching_possible" not in cleared,
    upper_limb_restricted=bool({"pointing_possible", "reaching_possible"} & cleared),
    vision_adequate="vision_adequate" not in cleared,
    hearing_adequate="hearing_adequate" not in cleared,
)

path = Path(video_path) if video_path else None
request = AnalysisRequest(
    video=VideoRef(
        video_id=path.stem if path else f"cli-{participant}-{activity.value}",
        participant_code=participant,
        activity=activity,
        path=path,
        duration_s=None if path else float(info.target_duration_s),
        width=None if path else 1920,
        height=None if path else 1080,
        fps=None if path else 30.0,
        has_audio=None if path else True,
    ),
    capabilities=capabilities,
    scenario=scenario or None,
)

provider = get_provider(PipelineConfig.from_env())
outcome = analyse(request, provider)

if json_out == "1":
    print(
        json.dumps(
            {
                "mode": provider.mode.value,
                "activity": activity.value,
                "qc_pass": outcome.qc.overall_pass,
                "failed_dimensions": [d.value for d in outcome.failed_dimensions],
                "features": outcome.features.values if outcome.features else None,
                "masked": list(outcome.features.masked_keys) if outcome.features else [],
            },
            indent=2,
            default=str,
        )
    )
    raise SystemExit(0)

print(f"\n  LumaSense Detect - {info.title}")
print(f"  mode={provider.mode.value}  participant={participant}  activity={activity.value}")
print("  " + "-" * 68)

print("\n  Quality control")
for group in ("video", "child", "environment", "audio"):
    results = [r for r in outcome.qc.dimensions if r.group.value == group]
    print(f"    {group}:")
    for result in results:
        mark = {"pass": "ok  ", "warn": "WARN", "fail": "FAIL", "not_applicable": "n/a "}[
            result.outcome.value
        ]
        print(f"      [{mark}] {result.dimension.value:22s} {result.measured_value}")

if not outcome.succeeded:
    print(f"\n  RESULT: re-record requested - {outcome.parent_message}")
    for hint in outcome.parent_hints:
        print(f"    - {hint}")
    raise SystemExit(1)

features = outcome.features
assert features is not None
scoreable = [k for k in features.values if k not in set(features.masked_keys)]
print(f"\n  Behavioural features: {len(scoreable)} scoreable, {len(features.masked_keys)} masked")

for key in sorted(scoreable):
    print(f"    {key:44s} {features.values[key]}")

if features.masked_keys:
    print("\n  Not physically demonstrable (excluded, never scored zero):")
    for key in features.masked_keys:
        reason = describe_masked_flags(features.masked_reasons[key])
        print(f"    {key:44s} <- {reason}")

print("\n  Decision support - not a replacement for clinical assessment.\n")
PYTHON
