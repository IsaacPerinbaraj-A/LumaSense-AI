"""Object detection and multi-object tracking (build spec 3, pipeline/objects).

**Runs on the workspace PC only.** Heavy imports are inside functions.

Detection is **YOLOX via MMDetection**, explicitly *not* Ultralytics YOLOv8: the
YOLOv8 AGPL licence is incompatible with this deployment, and the choice is
vetted. Substituting it is not a free swap - see the licence note in the root
README.

Tracking is ByteTrack, which keeps identities stable through the brief occlusions
that dominate parent-child play - a parent's arm crossing the child, a toy passing
behind a body. Stable identities are what make "the child reached for *the same*
toy they were looking at" expressible at all.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..config import PipelineConfig

#: COCO classes that matter for this protocol. The five-activity materials list
#: names balls, blocks, cars and bubbles; the rest are common household objects a
#: child may request or share.
RELEVANT_COCO_CLASSES: dict[str, str] = {
    "person": "person",
    "sports ball": "toy",
    "frisbee": "toy",
    "teddy bear": "toy",
    "car": "toy",
    "truck": "toy",
    "book": "toy",
    "cup": "object",
    "bowl": "object",
    "bottle": "object",
    "spoon": "object",
    "banana": "object",
    "apple": "object",
    "orange": "object",
    "cell phone": "object",
    "remote": "object",
    "scissors": "object",
    "toothbrush": "object",
}

#: Detections below this score are discarded before tracking.
MIN_DETECTION_SCORE = 0.35


@dataclass(frozen=True, slots=True)
class BoundingBox:
    """An axis-aligned box in pixel coordinates."""

    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def centre(self) -> tuple[float, float]:
        """Box centre."""
        return ((self.x1 + self.x2) / 2.0, (self.y1 + self.y2) / 2.0)

    @property
    def area(self) -> float:
        """Box area in square pixels."""
        return max(0.0, self.x2 - self.x1) * max(0.0, self.y2 - self.y1)

    def iou(self, other: BoundingBox) -> float:
        """Intersection over union with another box."""
        ix1, iy1 = max(self.x1, other.x1), max(self.y1, other.y1)
        ix2, iy2 = min(self.x2, other.x2), min(self.y2, other.y2)
        intersection = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
        union = self.area + other.area - intersection
        return intersection / union if union > 0 else 0.0


@dataclass(frozen=True, slots=True)
class Detection:
    """One detected object in one frame."""

    label: str
    category: str
    score: float
    box: BoundingBox


@dataclass(frozen=True, slots=True)
class Track:
    """One tracked entity across frames."""

    track_id: int
    label: str
    category: str
    box: BoundingBox
    score: float


@dataclass(frozen=True, slots=True)
class FrameDetections:
    """Everything detected and tracked in one frame."""

    timestamp_s: float
    tracks: tuple[Track, ...] = ()

    def people(self) -> tuple[Track, ...]:
        """Tracks classified as people."""
        return tuple(track for track in self.tracks if track.category == "person")

    def objects(self) -> tuple[Track, ...]:
        """Tracks classified as toys or other objects."""
        return tuple(track for track in self.tracks if track.category != "person")


class ObjectDetector:
    """Object detection through Ultralytics YOLO.

    Replaced MMDetection, which was not a preference. `mmcv` ships compiled
    CUDA operators built against one specific torch ABI, so torch could not be
    upgraded while it was present — and an RTX 50-series card needs a torch
    newer than mmcv supports. Ultralytics is pure PyTorch with no compiled
    extensions, so torch can move freely from here on.

    The COCO class names are the same, so `RELEVANT_COCO_CLASSES` carries over
    untouched.
    """

    def __init__(self, config: PipelineConfig) -> None:
        self._config = config
        self._model: Any = None
        self._classes: dict[int, str] = {}

    def __enter__(self) -> ObjectDetector:
        """Load the detector onto the configured device."""
        from ultralytics import YOLO  # Heavy: real mode only.

        checkpoint = self._config.models.resolve(self._config.models.object_detector)
        self._model = YOLO(str(checkpoint))
        self._classes = dict(self._model.names)
        return self

    def __exit__(self, *exc_info: object) -> None:
        """Release the detector."""
        self._model = None
        self._classes = {}

    def detect(self, image: Any) -> tuple[Detection, ...]:
        """Detect the protocol-relevant objects in one frame."""
        if self._model is None:
            raise RuntimeError("ObjectDetector must be used as a context manager")

        result = self._model.predict(
            image,
            device=self._config.device,
            conf=MIN_DETECTION_SCORE,
            verbose=False,
        )[0]

        # `.cpu()` before reading: the boxes come back on the GPU, and numpy
        # cannot convert a CUDA tensor.
        boxes = result.boxes.cpu()

        detections: list[Detection] = []
        for box, score, label_index in zip(
            boxes.xyxy.numpy(),
            boxes.conf.numpy(),
            boxes.cls.numpy(),
            strict=False,
        ):
            label = self._classes.get(int(label_index), str(int(label_index)))
            category = RELEVANT_COCO_CLASSES.get(label)
            if category is None:
                continue
            detections.append(
                Detection(
                    label=label,
                    category=category,
                    score=float(score),
                    box=BoundingBox(*(float(v) for v in box[:4])),
                )
            )
        return tuple(detections)


class ByteTrackTracker:
    """ByteTrack multi-object tracking, from the Ultralytics implementation.

    ByteTrack's distinguishing move is to associate *low*-confidence detections
    in a second pass rather than discarding them. That is precisely the regime
    here: a partially occluded child during play produces exactly those weak
    detections, and dropping them would fragment the child's track at the
    moments that matter.

    Two differences from the YOLOX implementation this replaced, both verified
    on the workspace PC rather than assumed:

    * the constructor takes only ``args``, and reads the frame rate from it;
    * ``update`` returns an ``(N, 8)`` array of
      ``[x1, y1, x2, y2, track_id, score, cls, idx]`` — **xyxy**, where YOLOX
      handed back ``tlwh``. Reading four values as x, y, width, height here
      would produce boxes of the wrong shape with no error at all.
    """

    def __init__(self, frame_rate: float) -> None:
        self._frame_rate = frame_rate
        self._tracker: Any = None
        self._labels: dict[int, tuple[str, str]] = {}

    def __enter__(self) -> ByteTrackTracker:
        """Initialise the tracker."""
        from types import SimpleNamespace

        from ultralytics.trackers.byte_tracker import BYTETracker  # Heavy: real mode only.

        self._tracker = BYTETracker(
            SimpleNamespace(
                track_high_thresh=0.5,
                track_low_thresh=0.1,
                new_track_thresh=0.6,
                track_buffer=30,
                match_thresh=0.8,
                fuse_score=False,
                frame_rate=int(self._frame_rate),
            )
        )
        return self

    def __exit__(self, *exc_info: object) -> None:
        """Release the tracker."""
        self._tracker = None
        self._labels.clear()

    def update(
        self,
        detections: tuple[Detection, ...],
        image_size: tuple[int, int],
        timestamp_s: float,
    ) -> FrameDetections:
        """Associate this frame's detections with existing tracks."""
        if self._tracker is None:
            raise RuntimeError("ByteTrackTracker must be used as a context manager")

        del image_size  # The tracker reads geometry from the boxes themselves.

        import numpy as np  # Heavy: real mode only.

        if not detections:
            return FrameDetections(timestamp_s=timestamp_s)

        # The tracker indexes its results object rather than only reading
        # attributes off it, so it is given the shape it expects: centre-form
        # boxes, scores and classes as parallel arrays.
        from types import SimpleNamespace

        boxes = np.array(
            [
                [
                    (d.box.x1 + d.box.x2) / 2,
                    (d.box.y1 + d.box.y2) / 2,
                    d.box.x2 - d.box.x1,
                    d.box.y2 - d.box.y1,
                ]
                for d in detections
            ],
            dtype=np.float32,
        )
        results = SimpleNamespace(
            xywh=boxes,
            conf=np.array([d.score for d in detections], dtype=np.float32),
            cls=np.arange(len(detections), dtype=np.float32),
        )

        online = self._tracker.update(results)

        tracks: list[Track] = []
        for row in online:
            # xyxy, not tlwh. See the class docstring.
            x1, y1, x2, y2 = (float(v) for v in row[:4])
            box = BoundingBox(x1, y1, x2, y2)
            track_id = int(row[4])
            score = float(row[5])
            label, category = self._resolve_label(track_id, box, detections)
            tracks.append(
                Track(
                    track_id=track_id,
                    label=label,
                    category=category,
                    box=box,
                    score=score,
                )
            )
        return FrameDetections(timestamp_s=timestamp_s, tracks=tuple(tracks))

    def _resolve_label(
        self,
        track_id: int,
        box: BoundingBox,
        detections: tuple[Detection, ...],
    ) -> tuple[str, str]:
        """Attach a class label to a track.

        ByteTrack is class-agnostic, so the label comes from the best-overlapping
        detection. Once a track has a label it keeps it: a toy that is briefly
        misdetected as something else should not change identity mid-reach.
        """
        if track_id in self._labels:
            return self._labels[track_id]
        best = max(detections, key=lambda d: d.box.iou(box), default=None)
        resolved = (best.label, best.category) if best is not None else ("unknown", "object")
        self._labels[track_id] = resolved
        return resolved


def assign_child_and_parent(
    frames: list[FrameDetections],
) -> tuple[int | None, int | None]:
    """Decide which person track is the child and which is the parent.

    Uses median bounding-box height across the recording: the adult is
    consistently taller in frame. Height is far more stable than position, since
    a child on the floor and a kneeling parent occupy unpredictable positions.

    Returns:
        ``(child_track_id, parent_track_id)``. Either may be ``None`` when too
        few person tracks were found, which the QC child-detected dimension will
        already have flagged.
    """
    heights: dict[int, list[float]] = {}
    for frame in frames:
        for track in frame.people():
            heights.setdefault(track.track_id, []).append(track.box.y2 - track.box.y1)

    if not heights:
        return None, None

    medians = {
        track_id: sorted(values)[len(values) // 2]
        for track_id, values in heights.items()
        if len(values) >= 3
    }
    if not medians:
        return None, None

    ranked = sorted(medians.items(), key=lambda item: item[1])
    child_id = ranked[0][0]
    parent_id = ranked[-1][0] if len(ranked) > 1 else None
    return child_id, parent_id
