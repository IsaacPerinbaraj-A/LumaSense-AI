"""Body, hand and face landmarks via MediaPipe (build spec 3, pipeline/pose).

**Runs on the workspace PC only.** All MediaPipe and numpy imports are inside
functions.

Landmarks are the substrate for most of the behavioural detection that follows:
reach and point come from arm and hand geometry, head orientation from the face
mesh, and the child/parent assignment from body size and position. Getting the
landmark layer right matters more than any single downstream detector.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..config import PipelineConfig

#: MediaPipe pose landmark indices used downstream. Named so the geometry code
#: below reads as anatomy rather than as magic numbers.
NOSE = 0
LEFT_SHOULDER = 11
RIGHT_SHOULDER = 12
LEFT_ELBOW = 13
RIGHT_ELBOW = 14
LEFT_WRIST = 15
RIGHT_WRIST = 16
LEFT_HIP = 23
RIGHT_HIP = 24

#: MediaPipe hand landmark indices.
WRIST = 0
INDEX_FINGER_TIP = 8
MIDDLE_FINGER_TIP = 12
RING_FINGER_TIP = 16
PINKY_TIP = 20
INDEX_FINGER_MCP = 5


@dataclass(frozen=True, slots=True)
class Point3:
    """A landmark in normalised image coordinates, with relative depth."""

    x: float
    y: float
    z: float
    visibility: float = 1.0


@dataclass(frozen=True, slots=True)
class PoseFrame:
    """Landmarks detected in one sampled frame, for one person."""

    timestamp_s: float
    body: dict[int, Point3] = field(default_factory=dict)
    left_hand: dict[int, Point3] = field(default_factory=dict)
    right_hand: dict[int, Point3] = field(default_factory=dict)
    face: dict[int, Point3] = field(default_factory=dict)

    @property
    def has_body(self) -> bool:
        """Whether a body pose was detected."""
        return bool(self.body)

    @property
    def has_hands(self) -> bool:
        """Whether at least one hand was detected."""
        return bool(self.left_hand or self.right_hand)

    @property
    def has_face(self) -> bool:
        """Whether a face mesh was detected."""
        return bool(self.face)

    def torso_height(self) -> float | None:
        """Shoulder-to-hip distance, used to normalise reach distances.

        Normalising by torso height makes a reach threshold work for a toddler
        close to the camera and an older child further away, without calibration.
        """
        shoulder = self.body.get(LEFT_SHOULDER) or self.body.get(RIGHT_SHOULDER)
        hip = self.body.get(LEFT_HIP) or self.body.get(RIGHT_HIP)
        if shoulder is None or hip is None:
            return None
        return abs(hip.y - shoulder.y) or None


class PoseEstimator:
    """Wraps MediaPipe Pose, Hands and Face Mesh.

    Constructed once per video and reused across frames: MediaPipe graph setup is
    expensive relative to a single inference, and rebuilding it per frame would
    dominate the runtime.
    """

    def __init__(self, config: PipelineConfig) -> None:
        self._config = config
        self._pose: Any = None
        self._hands: Any = None
        self._face: Any = None

    def __enter__(self) -> PoseEstimator:
        """Build the MediaPipe graphs."""
        import mediapipe as mp  # Heavy: real mode only.

        solutions = mp.solutions
        self._pose = solutions.pose.Pose(
            static_image_mode=False,
            model_complexity=1,
            smooth_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._hands = solutions.hands.Hands(
            static_image_mode=False,
            max_num_hands=4,  # child and parent, two hands each
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._face = solutions.face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=2,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        return self

    def __exit__(self, *exc_info: object) -> None:
        """Release the MediaPipe graphs."""
        for graph in (self._pose, self._hands, self._face):
            if graph is not None:
                graph.close()
        self._pose = self._hands = self._face = None

    def process(self, image: Any, timestamp_s: float) -> PoseFrame:
        """Run all three MediaPipe graphs on one BGR frame.

        Args:
            image: BGR frame as produced by OpenCV.
            timestamp_s: presentation timestamp of the frame.

        Returns:
            The landmarks found. Missing modalities come back empty rather than
            raising, because a frame where the child turns away is normal input,
            not an error.

        Raises:
            RuntimeError: if called outside the context manager.
        """
        if self._pose is None:
            raise RuntimeError("PoseEstimator must be used as a context manager")

        import cv2  # Heavy: real mode only.

        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False

        pose_result = self._pose.process(rgb)
        hands_result = self._hands.process(rgb)
        face_result = self._face.process(rgb)

        body = _landmarks_to_points(getattr(pose_result, "pose_landmarks", None))
        left_hand, right_hand = _split_hands(hands_result)
        face = _first_face(face_result)

        return PoseFrame(
            timestamp_s=timestamp_s,
            body=body,
            left_hand=left_hand,
            right_hand=right_hand,
            face=face,
        )


def _landmarks_to_points(landmarks: Any) -> dict[int, Point3]:
    """Convert a MediaPipe landmark list to indexed points."""
    if landmarks is None:
        return {}
    return {
        index: Point3(
            x=float(landmark.x),
            y=float(landmark.y),
            z=float(landmark.z),
            visibility=float(getattr(landmark, "visibility", 1.0)),
        )
        for index, landmark in enumerate(landmarks.landmark)
    }


def _split_hands(hands_result: Any) -> tuple[dict[int, Point3], dict[int, Point3]]:
    """Separate detected hands into left and right by MediaPipe's handedness."""
    left: dict[int, Point3] = {}
    right: dict[int, Point3] = {}
    landmark_sets = getattr(hands_result, "multi_hand_landmarks", None)
    handedness = getattr(hands_result, "multi_handedness", None)
    if not landmark_sets or not handedness:
        return left, right

    for landmarks, hand in zip(landmark_sets, handedness, strict=False):
        label = hand.classification[0].label if hand.classification else "Left"
        points = _landmarks_to_points(landmarks)
        # Keep the first hand seen per side: with two people in frame MediaPipe
        # may return up to four, and the child is resolved later by tracking.
        if label == "Left" and not left:
            left = points
        elif label == "Right" and not right:
            right = points
    return left, right


def _first_face(face_result: Any) -> dict[int, Point3]:
    """Return the first detected face mesh, or an empty mapping."""
    meshes = getattr(face_result, "multi_face_landmarks", None)
    if not meshes:
        return {}
    return _landmarks_to_points(meshes[0])


def is_extended_index_finger(hand: dict[int, Point3]) -> bool:
    """Whether the hand shows an index-finger point.

    A point is an extended index finger with the other fingers curled. Comparing
    each fingertip's distance from the wrist against the index finger's separates
    a point from an open-handed reach, which is the distinction between
    proto-imperative pointing and reaching in the clinical framework.
    """
    wrist = hand.get(WRIST)
    index_tip = hand.get(INDEX_FINGER_TIP)
    if wrist is None or index_tip is None:
        return False

    index_extent = _distance(wrist, index_tip)
    if index_extent <= 0:
        return False

    curled = 0
    for tip_index in (MIDDLE_FINGER_TIP, RING_FINGER_TIP, PINKY_TIP):
        tip = hand.get(tip_index)
        if tip is not None and _distance(wrist, tip) < index_extent * 0.75:
            curled += 1
    return curled >= 2


def hand_extension_ratio(pose: PoseFrame, side: str) -> float | None:
    """How far the arm is extended, normalised by torso height.

    Returns ``None`` when the required landmarks are missing. Values above about
    0.9 indicate a reach rather than a resting arm; the threshold itself lives in
    the gesture recogniser, not here.
    """
    shoulder_index = LEFT_SHOULDER if side == "left" else RIGHT_SHOULDER
    wrist_index = LEFT_WRIST if side == "left" else RIGHT_WRIST
    shoulder = pose.body.get(shoulder_index)
    wrist_point = pose.body.get(wrist_index)
    torso = pose.torso_height()
    if shoulder is None or wrist_point is None or torso is None:
        return None
    return _distance(shoulder, wrist_point) / torso


def _distance(a: Point3, b: Point3) -> float:
    """Euclidean distance in the image plane."""
    return float(((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5)
