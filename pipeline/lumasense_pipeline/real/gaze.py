"""Gaze and head-pose estimation (build spec 3, pipeline/gaze).

**Runs on the workspace PC only.** Heavy imports are inside functions.

Two models, because they answer different questions and fail differently:

* **SixDRepNet** gives head orientation (yaw, pitch, roll). Robust, and it works
  when the eyes are not resolvable at all.
* **L2CS-Net** gives gaze direction proper.

The distinction is clinically load-bearing. Head orientation is available to a
child with visual impairment, while gaze features are masked for them (build spec
2.6). Keeping the two apart is what lets RJA stay scoreable when
``vision_adequate`` is false - see the capability requirements in feature schema
v1, where head-orientation features carry no ``requires_vision`` tag.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from ..config import PipelineConfig

#: Half-angle, in degrees, within which a gaze ray counts as landing on a target.
#: Generous by eye-tracking standards, because the protocol asks whether the
#: child looked at the parent or the toy, not exactly where on it.
GAZE_TARGET_TOLERANCE_DEG = 22.0

#: Minimum dwell for a look to count as a gaze event rather than a pass-over.
MIN_GAZE_DWELL_S = 0.20


@dataclass(frozen=True, slots=True)
class HeadPose:
    """Head orientation in degrees, camera-relative."""

    yaw: float
    pitch: float
    roll: float
    confidence: float = 1.0

    def angular_distance_to(self, target_yaw: float, target_pitch: float) -> float:
        """Angle between this head orientation and a target direction."""
        return math.degrees(
            math.acos(
                max(
                    -1.0,
                    min(
                        1.0,
                        math.cos(math.radians(self.yaw - target_yaw))
                        * math.cos(math.radians(self.pitch - target_pitch)),
                    ),
                )
            )
        )


@dataclass(frozen=True, slots=True)
class GazeVector:
    """Gaze direction in degrees, camera-relative."""

    yaw: float
    pitch: float
    confidence: float = 1.0


@dataclass(frozen=True, slots=True)
class GazeFrame:
    """Head pose and gaze for one frame."""

    timestamp_s: float
    head: HeadPose | None = None
    gaze: GazeVector | None = None


class HeadPoseEstimator:
    """SixDRepNet head-pose estimation."""

    def __init__(self, config: PipelineConfig) -> None:
        self._config = config
        self._model: Any = None
        self._device: Any = None

    def __enter__(self) -> HeadPoseEstimator:
        """Load the SixDRepNet weights onto the configured device."""
        import torch  # Heavy: real mode only.
        from sixdrepnet import SixDRepNet  # Heavy: real mode only.

        weights = self._config.models.resolve(self._config.models.head_pose_sixdrepnet)
        self._device = torch.device(self._config.device)
        self._model = SixDRepNet(
            gpu_id=0 if self._device.type == "cuda" else -1,
            dict_path=str(weights),
        )
        return self

    def __exit__(self, *exc_info: object) -> None:
        """Release the model."""
        self._model = None

    def estimate(self, face_crop: Any) -> HeadPose | None:
        """Estimate head orientation from a cropped face image.

        Returns ``None`` when the model declines to produce an estimate, which
        happens on heavily occluded or motion-blurred crops.
        """
        if self._model is None:
            raise RuntimeError("HeadPoseEstimator must be used as a context manager")
        try:
            pitch, yaw, roll = self._model.predict(face_crop)
        except (ValueError, RuntimeError):
            return None
        return HeadPose(yaw=float(yaw), pitch=float(pitch), roll=float(roll))


class GazeEstimator:
    """L2CS-Net gaze estimation."""

    def __init__(self, config: PipelineConfig) -> None:
        self._config = config
        self._pipeline: Any = None

    def __enter__(self) -> GazeEstimator:
        """Load the L2CS-Net weights onto the configured device."""
        import torch  # Heavy: real mode only.
        from l2cs import Pipeline as L2CSPipeline  # Heavy: real mode only.

        weights = self._config.models.resolve(self._config.models.gaze_l2cs)
        self._pipeline = L2CSPipeline(
            weights=weights,
            arch="ResNet50",
            device=torch.device(self._config.device),
        )
        return self

    def __exit__(self, *exc_info: object) -> None:
        """Release the model."""
        self._pipeline = None

    def estimate(self, frame: Any) -> GazeVector | None:
        """Estimate gaze direction for the most prominent face in a frame.

        Returns ``None`` when no face is found, which is normal input rather than
        an error - a child who turns away simply has no gaze that frame.
        """
        if self._pipeline is None:
            raise RuntimeError("GazeEstimator must be used as a context manager")
        try:
            result = self._pipeline.step(frame)
        except (ValueError, RuntimeError, IndexError):
            return None
        if result is None or len(getattr(result, "pitch", [])) == 0:
            return None
        return GazeVector(
            yaw=float(math.degrees(result.yaw[0])),
            pitch=float(math.degrees(result.pitch[0])),
            confidence=(
                float(result.scores[0]) if getattr(result, "scores", None) is not None else 1.0
            ),
        )


def direction_to(
    origin_xy: tuple[float, float],
    target_xy: tuple[float, float],
) -> tuple[float, float]:
    """Approximate the yaw and pitch from one image point toward another.

    A weak-perspective approximation: adequate here because the tolerance for
    "looked at the parent" is over twenty degrees, and a full calibrated 3-D
    reconstruction would need per-recording camera intrinsics the protocol does
    not collect.
    """
    dx = target_xy[0] - origin_xy[0]
    dy = target_xy[1] - origin_xy[1]
    # Normalised image coordinates span roughly 60 degrees horizontally on a
    # typical phone camera at arm's length.
    return dx * 60.0, dy * 45.0


def looks_at(
    gaze: GazeVector | None,
    head: HeadPose | None,
    origin_xy: tuple[float, float],
    target_xy: tuple[float, float],
    tolerance_deg: float = GAZE_TARGET_TOLERANCE_DEG,
) -> bool:
    """Whether the child is looking at a target.

    Prefers the gaze vector; falls back to head orientation when gaze is
    unavailable, which is common at the frame rate and resolution parents record
    at. The fallback is widened, because head orientation is a coarser proxy and
    penalising a child for the camera's limitations would be exactly wrong.
    """
    target_yaw, target_pitch = direction_to(origin_xy, target_xy)

    if gaze is not None:
        return (
            abs(gaze.yaw - target_yaw) <= tolerance_deg
            and abs(gaze.pitch - target_pitch) <= tolerance_deg
        )
    if head is not None:
        widened = tolerance_deg * 1.5
        return abs(head.yaw - target_yaw) <= widened and abs(head.pitch - target_pitch) <= widened
    return False
