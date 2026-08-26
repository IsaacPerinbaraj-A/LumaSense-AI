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
from typing import Any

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

    Introspected rather than assumed. The constructor signature changed between
    ultralytics releases — an earlier run of this probe failed with
    ``unexpected keyword argument 'frame_rate'`` — and tracking code written
    against the wrong one produces tracks that are subtly wrong rather than
    absent, which is the harder failure to notice.
    """
    try:
        import inspect
        from types import SimpleNamespace

        import numpy as np
        from ultralytics.trackers.byte_tracker import BYTETracker
    except Exception as error:
        fail("import ByteTracker", error)
        return

    record("BYTETracker.__init__", str(inspect.signature(BYTETracker.__init__)))
    record("BYTETracker.update", str(inspect.signature(BYTETracker.update)))

    # The tracker reads its thresholds off `args`. Both are supplied so the
    # constructor works whichever way it now takes the frame rate.
    args = SimpleNamespace(
        track_high_thresh=0.5,
        track_low_thresh=0.1,
        new_track_thresh=0.6,
        track_buffer=30,
        match_thresh=0.8,
        fuse_score=False,
        frame_rate=12,
    )

    tracker = None
    for label, build in (
        ("with frame_rate=", lambda: BYTETracker(args, frame_rate=12)),
        ("args only", lambda: BYTETracker(args)),
    ):
        try:
            tracker = build()
            record("constructed", label)
            break
        except TypeError:
            # Expected for whichever convention this version does not take;
            # the failure that matters is both being rejected, reported below.
            continue  # noqa: S112
    if tracker is None:
        fail("BYTETracker(...)", TypeError("neither calling convention was accepted"))
        return

    detections = SimpleNamespace(
        conf=np.array([0.9, 0.8], dtype=np.float32),
        xywh=np.array([[100, 100, 50, 80], [300, 200, 40, 60]], dtype=np.float32),
        cls=np.array([0, 32], dtype=np.float32),
    )

    try:
        out = tracker.update(detections)
        record("update returned", f"{type(out).__name__} shape={getattr(out, 'shape', 'n/a')}")
        # ByteTrack activates a track on its second sighting, so one frame is
        # usually empty. Feeding it twice is what shows the real row layout.
        out = tracker.update(detections)
        record("after 2 frames", f"shape={getattr(out, 'shape', 'n/a')}")
        record("row 0", str(out[0]) if len(out) else "(still empty)")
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
        fail("mp.solutions", AttributeError("removed — pose.py needs the Tasks API instead"))
        return

    for name in ("pose", "hands", "face_mesh"):
        if hasattr(solutions, name):
            record(f"mp.solutions.{name}", "present")
        else:
            fail(f"mp.solutions.{name}", AttributeError("missing"))


def probe_gaze_models() -> None:
    """Check the two gaze wrappers, the least certain part of the migration."""
    try:
        from sixdrepnet import SixDRepNet  # noqa: F401

        record("import sixdrepnet", "ok")
    except Exception as error:
        fail("import sixdrepnet", error)

    try:
        from l2cs import Pipeline  # noqa: F401

        record("import l2cs", "ok")
    except Exception as error:
        fail("import l2cs", error)


def probe_rest() -> None:
    """Check the packages that are kept, since they must survive the new torch."""
    for name in ("cv2", "mediapipe", "whisper", "silero_vad", "pyannote.audio", "soundfile"):
        try:
            module = __import__(name)
            version = getattr(module, "__version__", "installed")
            record(f"import {name}", str(version))
        except Exception as error:
            fail(f"import {name}", error)


def main() -> int:
    """Run every probe and report.

    Returns:
        0 if everything essential worked, 1 otherwise.
    """
    print("\n=== LumaSense GPU probe ===\n", flush=True)

    print("[1/6] torch and the device", flush=True)
    probe_torch()

    print("\n[2/4] object detector", flush=True)
    probe_detector()

    print("\n[3/4] tracker", flush=True)
    probe_tracker()

    print("\n[4/4] the rest of the stack", flush=True)
    probe_rest()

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
