"""Does this machine's GPU actually run the stack LumaSense Detect needs?

Answers four questions in one run, on the real hardware, because none of them can
be answered on the development laptop:

1. Which CUDA architecture is the card, and does this torch build have kernels
   for it? A Blackwell card (RTX 50-series, sm_120) fails here against any torch
   built for CUDA 12.4 or earlier, and the failure is a runtime error rather than
   an install error — so it only shows up when something tries to compute.
2. Does a real convolution execute? `torch.cuda.is_available()` returns True on a
   card whose kernels are missing, which makes it useless as a check.
3. Does the replacement object detector load and run?
4. What exactly does the bundled ByteTrack return? The shape differs between
   versions, and the tracking code has to unpack it correctly.

Prints a report and exits non-zero if anything essential failed. Nothing here
touches participant data; it runs on a synthetic image.
"""

from __future__ import annotations

import sys
import traceback
from pathlib import Path
from typing import Any

# The vendored-network check imports from the repository, so backend/ has to be
# importable. Harmless when it is missing: that check reports and the other
# seven still run.
_BACKEND = Path(__file__).resolve().parents[2] / "backend"
if _BACKEND.is_dir() and str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

#: Collected results, printed as a block at the end so a failure part-way still
#: reports what did work.
findings: list[tuple[str, str]] = []
failures: list[str] = []


def record(label: str, value: str) -> None:
    """Note one finding.

    Args:
        label: what was measured.
        value: what it was.
    """
    findings.append((label, value))
    print(f"  {label:.<44} {value}", flush=True)


def fail(label: str, error: BaseException) -> None:
    """Note one failure without stopping the probe.

    Args:
        label: what was being attempted.
        error: what went wrong.
    """
    message = f"{type(error).__name__}: {error}"
    failures.append(f"{label} — {message}")
    print(f"  {label:.<44} FAILED", flush=True)
    print(f"      {message}", flush=True)


def probe_torch() -> Any:
    """Check torch, the device, and whether a kernel actually executes.

    Returns:
        The torch module, or ``None`` if it could not be imported.
    """
    try:
        import torch
    except Exception as error:
        fail("import torch", error)
        return None

    record("torch version", torch.__version__)
    record("torch CUDA build", str(torch.version.cuda))
    record("cuda.is_available()", str(torch.cuda.is_available()))

    if not torch.cuda.is_available():
        failures.append("no CUDA device visible — check the NVIDIA container runtime")
        return torch

    record("device name", torch.cuda.get_device_name(0))
    capability = torch.cuda.get_device_capability(0)
    record("compute capability", f"sm_{capability[0]}{capability[1]}")
    record("architectures in this build", str(torch.cuda.get_arch_list()))

    # The question that matters. `is_available()` is True on a card this build
    # has no kernels for; only running something proves it.
    try:
        import torch.nn as nn

        layer = nn.Conv2d(3, 8, 3).cuda()
        out = layer(torch.randn(1, 3, 64, 64, device="cuda"))
        torch.cuda.synchronize()
        record("real convolution on GPU", f"ok, output {tuple(out.shape)}")
    except Exception as error:
        fail("real convolution on GPU", error)

    return torch


def probe_detector() -> Any:
    """Check that the replacement detector loads and runs on the GPU.

    Returns:
        The detection result, or ``None``.
    """
    try:
        from ultralytics import YOLO
    except Exception as error:
        fail("import ultralytics", error)
        return None

    import ultralytics

    record("ultralytics version", ultralytics.__version__)

    try:
        import numpy as np

        # Downloads a small checkpoint on first run. The real pipeline uses a
        # larger one; this is only proving the code path works.
        model = YOLO("yolo11n.pt")
        frame = np.zeros((640, 640, 3), dtype=np.uint8)
        result = model.predict(frame, device=0, verbose=False)[0]
        record("detector ran on GPU", f"ok, {len(result.boxes)} boxes")
        return result
    except Exception as error:
        fail("detector on GPU", error)
        return None


def probe_tracker() -> None:
    """Report ByteTrack's real signature and what its update returns.

    Fed a genuine detection result rather than a stand-in. An earlier run failed
    with ``'SimpleNamespace' object is not subscriptable``: the tracker indexes
    the results object, it does not merely read attributes off it, so only the
    real thing exercises the path the pipeline will take.

    The image is the sample that ships inside ultralytics, so this needs no
    fixture of its own and never touches participant footage.
    """
    try:
        import inspect
        from types import SimpleNamespace

        from ultralytics import YOLO
        from ultralytics.trackers.byte_tracker import BYTETracker
        from ultralytics.utils import ASSETS
    except Exception as error:
        fail("import ByteTracker", error)
        return

    record("BYTETracker.__init__", str(inspect.signature(BYTETracker.__init__)))
    record("BYTETracker.update", str(inspect.signature(BYTETracker.update)))

    # The tracker reads its thresholds - and, in this version, the frame rate -
    # off `args`.
    args = SimpleNamespace(
        track_high_thresh=0.5,
        track_low_thresh=0.1,
        new_track_thresh=0.6,
        track_buffer=30,
        match_thresh=0.8,
        fuse_score=False,
        frame_rate=12,
    )

    # Two calling conventions, tried in order. A loop of lambdas would be
    # shorter and would also hide which one succeeded, which is the single fact
    # this part of the probe exists to establish.
    try:
        tracker = BYTETracker(args, frame_rate=12)
        record("constructed", "BYTETracker(args, frame_rate=...)")
    except TypeError:
        try:
            tracker = BYTETracker(args)
            record("constructed", "BYTETracker(args) - frame rate read from args")
        except TypeError as error:
            fail("BYTETracker(...)", error)
            return

    try:
        model = YOLO("yolo11n.pt")
        result = model.predict(str(ASSETS / "bus.jpg"), device=0, verbose=False)[0]
        record("sample detections", f"{len(result.boxes)} boxes")

        # ByteTrack activates a track on its second sighting, so a single frame
        # returns empty and says nothing about the row layout.
        # `.cpu()` because the boxes come back on the GPU and the tracker
        # converts them to numpy internally. Without it: "can't convert cuda:0
        # device type tensor to numpy".
        boxes = result.boxes.cpu()
        tracker.update(boxes)
        out = tracker.update(boxes)
        record("update returned", f"{type(out).__name__} shape={getattr(out, 'shape', 'n/a')}")
        if len(out):
            record("columns per row", str(out.shape[1]))
            record("row 0", str(out[0]))
        else:
            record("row 0", "(still empty after 2 frames)")
    except Exception as error:
        fail("BYTETracker.update", error)


def probe_mediapipe_api() -> None:
    """Check the specific MediaPipe API the pose stage is written against.

    `import mediapipe` succeeding proves nothing useful: pose.py uses the legacy
    `mp.solutions` API, and MediaPipe 1.0 is a major version that may have moved
    it. That would be a rewrite of the pose stage, not a version bump, so it is
    worth knowing now.
    """
    try:
        import mediapipe as mp
    except Exception as error:
        fail("import mediapipe", error)
        return

    solutions = getattr(mp, "solutions", None)
    if solutions is None:
        fail(
            "mp.solutions",
            AttributeError(
                "removed in this mediapipe. Expected when probing UNPINNED versions, "
                "which resolve 1.0.x. The candidate set pins 0.10.18, where it is "
                "present and pose.py needs no change - check with "
                "requirements-candidate.txt before concluding anything"
            ),
        )
        return

    for name in ("pose", "hands", "face_mesh"):
        if hasattr(solutions, name):
            record(f"mp.solutions.{name}", "present")
        else:
            fail(f"mp.solutions.{name}", AttributeError("missing"))


def restore_audio_metadata() -> str:
    """Put `torchaudio.AudioMetaData` back, if this torchaudio dropped it.

    pyannote 3.3.2 does `from torchaudio import AudioMetaData`. torchaudio 2.11
    removed it, and torchaudio's version is welded to torch's — so on a
    Blackwell card, where torch 2.11 is not optional, the import fails.

    Upgrading pyannote is not available as a fix: 4.x pulls in opentelemetry,
    which needs protobuf>=5, while mediapipe 0.10.18 needs protobuf<5. The two
    cannot share an environment.

    The class was always a plain record of what `torchaudio.info()` returns, so
    a dataclass with the same fields is a faithful stand-in rather than a
    guess.

    Returns:
        What was done, for the report.
    """
    import torchaudio

    if hasattr(torchaudio, "AudioMetaData"):
        return "not needed - torchaudio still has it"

    from dataclasses import dataclass

    @dataclass
    class AudioMetaData:
        """What torchaudio.info() reports about a file."""

        sample_rate: int
        num_frames: int
        num_channels: int
        bits_per_sample: int
        encoding: str

    torchaudio.AudioMetaData = AudioMetaData
    return "shim applied"


def probe_pyannote_api() -> None:
    """Check the one pyannote API audio.py uses.

    `import pyannote.audio` succeeding is not the question. audio.py calls
    `Model.from_pretrained(path)` and nothing else, so whether that attribute
    survives is what decides between a pin change and a code change.
    """
    try:
        record("AudioMetaData", restore_audio_metadata())
    except Exception as error:
        fail("restore torchaudio.AudioMetaData", error)
        return

    try:
        from pyannote.audio import Model
    except Exception as error:
        fail("from pyannote.audio import Model", error)
        return

    if hasattr(Model, "from_pretrained"):
        record("Model.from_pretrained", "present")
    else:
        fail("Model.from_pretrained", AttributeError("gone - audio.py needs rewriting"))


def probe_gaze_models() -> None:
    """Check the two gaze wrappers, the least certain part of the migration."""
    try:
        from sixdrepnet import SixDRepNet  # noqa: F401

        record("import sixdrepnet", "ok")
    except Exception as error:
        fail("import sixdrepnet", error)

    # `l2cs` is EXPECTED to be absent. It is not on PyPI in any form, which is
    # why the network was vendored into the repository; reporting that as a
    # failure would cry wolf on every run. What matters is [8/8], which checks
    # the vendored copy actually works.
    try:
        from l2cs import Pipeline  # noqa: F401

        record("import l2cs", "installed (unexpected - the vendored copy is used)")
    except ImportError:
        record("import l2cs", "absent, as intended - vendored instead, see [8/8]")


def probe_rest() -> None:
    """Check the packages that are kept, since they must survive the new torch."""
    for name in ("cv2", "mediapipe", "whisper", "silero_vad", "pyannote.audio", "soundfile"):
        try:
            module = __import__(name)
            version = getattr(module, "__version__", "installed")
            record(f"import {name}", str(version))
        except Exception as error:
            fail(f"import {name}", error)


def probe_vendored_l2cs() -> None:
    """Check the vendored gaze network builds and runs, without its weights.

    This is the piece of the migration with no other verification. `l2cs-net` is
    not on PyPI, so the network was copied into the repository — and a subtly
    wrong architecture or normalisation loads the published weights
    *successfully* and returns plausible gaze angles that are wrong. That is the
    worst available failure mode, because nothing errors.

    Weights are not needed to catch it. What is checked here is that the tensor
    shapes line up end to end: a 448x448 normalised input, two heads of exactly
    90 bins, and a decode that lands inside the +/-180 degree range the published
    scaling implies. A wrong ResNet depth or bin count fails one of those.
    """
    try:
        import numpy as np
        import torch

        from lumasense_pipeline.vendor.l2cs import (
            GAZE_BINS,
            build_resnet50,
            decode_gaze,
            prepare_face,
        )
    except Exception as error:
        fail("import vendored l2cs", error)
        return

    try:
        model = build_resnet50().eval()
        record("l2cs bins", str(GAZE_BINS))

        face = np.zeros((240, 200, 3), dtype=np.uint8)
        tensor = prepare_face(face, torch.device("cpu"))
        record("prepared input", str(tuple(tensor.shape)))
        if tuple(tensor.shape) != (1, 3, 448, 448):
            fail("input shape", ValueError(f"expected (1, 3, 448, 448), got {tuple(tensor.shape)}"))
            return

        with torch.no_grad():
            yaw_logits, pitch_logits = model(tensor)
        record("head outputs", f"{tuple(yaw_logits.shape)} and {tuple(pitch_logits.shape)}")
        if yaw_logits.shape[1] != GAZE_BINS or pitch_logits.shape[1] != GAZE_BINS:
            fail("bin count", ValueError("a head does not emit one value per bin"))
            return

        yaw, pitch = decode_gaze(yaw_logits, pitch_logits, torch.device("cpu"))
        degrees = (yaw * 180 / 3.141592653589793, pitch * 180 / 3.141592653589793)
        record("decoded (untrained)", f"yaw {degrees[0]:.1f} deg, pitch {degrees[1]:.1f} deg")
        if not all(-180 <= d <= 180 for d in degrees):
            fail("decode range", ValueError("decoded outside +/-180 degrees"))
            return
        record("l2cs end to end", "shapes and decode range are consistent")
    except Exception as error:
        fail("vendored l2cs", error)


def main() -> int:
    """Run every probe and report.

    Returns:
        0 if everything essential worked, 1 otherwise.
    """
    print("\n=== LumaSense GPU probe ===\n", flush=True)

    print("[1/8] torch and the device", flush=True)
    probe_torch()

    print("\n[2/8] object detector", flush=True)
    probe_detector()

    print("\n[3/8] tracker", flush=True)
    probe_tracker()

    print("\n[4/8] the rest of the stack", flush=True)
    probe_rest()

    print("\n[5/8] the MediaPipe API pose.py uses", flush=True)
    probe_mediapipe_api()

    print("\n[6/8] the pyannote API audio.py uses", flush=True)
    probe_pyannote_api()

    print("\n[7/8] gaze models", flush=True)
    probe_gaze_models()

    print("\n[8/8] the vendored l2cs network", flush=True)
    probe_vendored_l2cs()

    print("\n=== summary ===", flush=True)
    if failures:
        print(f"\n{len(failures)} problem(s):\n", flush=True)
        for item in failures:
            print(f"  ! {item}", flush=True)
        return 1

    print("\n  Everything ran. This hardware can run LumaSense Detect.\n", flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(1)
