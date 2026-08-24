# pipeline — LumaSense Detect

**Phase:** P6 · Real mode executes on the workspace PC GPU only.

Takes one standardized parent–child recording and produces two things: a complete
automatic QC report (build spec 2.9) and a versioned, activity-aware behavioural
feature set (build spec 2.8).

```
video ──▶ QC ──┬─▶ fail ─▶ "Please record this activity again."
               └─▶ pass ─▶ detect ─▶ behaviour timeline ─▶ features (masked) ─▶ ML
```

## One interface, two modes

Everything talks to the `AnalysisProvider` protocol. Switching `LUMASENSE_MODE`
between `mock` and `real` changes **no calling code**.

|               | `mock`                                | `real`                        |
| ------------- | ------------------------------------- | ----------------------------- |
| Runs on       | any CPU-only machine, CI, this laptop | workspace PC, NVIDIA GPU ≥8GB |
| Heavy imports | **none** — enforced by a test         | loaded lazily, on demand      |
| Needs a video | no                                    | yes                           |
| Needs weights | no                                    | `scripts/download_models.sh`  |
| Output        | deterministic clinical fixtures       | real behavioural analysis     |

`MULCOM_MODE` is accepted as a legacy alias for `LUMASENSE_MODE`.

## Try it now, on this laptop

```bash
make detect-demo
```

or, to watch capability masking work:

```bash
bash scripts/process_video.sh --mock --activity a3 --participant MUL-0004 --no-point --no-reach
```

The second prints the requesting features for a child who cannot point or reach.
Pointing and reaching come back as **masked, never zero**, while vocalization,
movement toward the object and request latency are still scored — which is the
entire clinical point of the safeguard.

## Layout

```
lumasense_pipeline/
  config.py          the mock/real switch, sampling rates, model paths
  contracts.py       value types crossing the pipeline boundary
  provider.py        the AnalysisProvider protocol + lazy factory
  orchestrator.py    QC → (fail: re-record) → features

  mock/              deterministic fixtures, zero heavy imports
    rng.py           seeded RNG, latent child ability, recording quality
    scenarios.py     named edge states fixtures can request by name
    generator.py     latent ability → coherent feature values
    qc.py            deterministic QC reports
    provider.py

  real/              GPU implementations, every heavy import lazy
    decoding.py      ffprobe metadata + sampled frame/audio decoding
    pose.py          MediaPipe Pose / Hands / Face Mesh
    gaze.py          SixDRepNet head pose + L2CS-Net gaze
    objects.py       YOLOX via MMDetection + ByteTrack
    audio.py         Silero VAD + pyannote + Whisper speech-likeness
    gesture.py       geometry → behaviour events
    provider.py

  qc/runner.py       the QC policy and its thresholds (pure Python)
  features/          behaviour timeline → the 114 declared features
```

## Why mock mode is not a stub

Mock mode is the mode the whole system runs in on a CPU-only machine, and the mode
the web app and the demo data are reviewed against. Drawing each of the 114
features independently from its range would produce data that is internally
contradictory — a child with zero responses and a 0.9 response rate — which would
look fine in a UI and teach the P7 demo models nonsense.

So values are **derived from a latent ability**, not drawn independently:

1. Each participant code seeds a latent ability per domain, stable across their
   five recordings, so A1–A5 describe one child.
2. Each feature's value comes from the mean ability of the domains it feeds,
   mapped onto its declared range with the sense its kind implies — higher ability
   means _more_ reaches but _shorter_ latencies and _lower_ prompt levels.
3. Each video id seeds a recording-quality latent that attenuates observation
   (a badly framed recording catches less) and drives QC outcomes.
4. A reconciliation pass repairs the arithmetic the schema implies: rates against
   their counts, successes against their opportunities, booleans against the
   counts they summarise.

The overall level is deliberately **not** the mean of the domain abilities, because
build spec 2.3 says it is not an average — mock data that contradicted that would
teach the demo models the wrong shape.

## The laptop-safety guarantee

`tests/test_laptop_safety.py` enforces build spec 1.2 two ways:

- **By inspection** — every `.py` file is parsed and checked for a module-scope
  import of `torch`, `cv2`, `mediapipe`, `mmdet`, `whisper`, `pyannote`, `numpy`
  and friends. `TYPE_CHECKING` blocks and in-function imports are allowed; those
  are the mechanism.
- **By execution** — a clean subprocess runs a full mock analysis and asserts none
  of those modules ended up in `sys.modules`, and that
  `lumasense_pipeline.real` was never imported at all.

If someone adds a top-level `import torch` to the real pipeline, CI fails here
rather than on the workspace PC weeks later.

## Real mode, on the workspace PC

```bash
pip install -r pipeline/requirements.txt      # never on the dev laptop
bash scripts/download_models.sh               # weights + sha256 verification
LUMASENSE_MODE=real bash scripts/process_video.sh recording.mp4 --activity a3
```

Default sampling: vision 12 fps at 720p, audio at full rate — configurable via
`LUMASENSE_VISION_FPS` and `LUMASENSE_VISION_MAX_HEIGHT`. Decoding every frame of
a three-minute 1080p recording would spend most of the GPU budget on redundant
images; 12 fps still resolves a gaze shift or a reach, the fastest behaviours the
protocol scores.

> Object detection is **YOLOX via MMDetection**, explicitly _not_ Ultralytics
> YOLOv8 — its AGPL licence is incompatible with this deployment. Licences across
> the stack are vetted; substitutions need approval.

## What has and has not been executed

The real-mode code is **code-complete and has never been run**, by design: build
spec 1.2 forbids installing torch, OpenCV or MediaPipe on the dev laptop. It is
written to be correct on first execution on the workspace PC, and everything that
_can_ be tested without a GPU is:

- the QC policy and its thresholds (pure Python, `qc/runner.py`)
- all five feature extractors, against the declared schema
- the gesture geometry
- the whole mock path, end to end

Expect first-run friction on the workspace PC around model-loading APIs — the
`sixdrepnet`, `l2cs` and `yolox` packages each pin their own conventions. That is
the one part no amount of care here can fully de-risk.
