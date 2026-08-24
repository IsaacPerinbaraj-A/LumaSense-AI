"""Behaviour recognition from landmarks, tracks and gaze (pipeline/gesture).

**Runs on the workspace PC only**, though the geometry here is pure Python and is
unit-testable without a GPU.

This is the layer where perception becomes clinical observation. Everything
upstream reports geometry - a wrist at these coordinates, a gaze at this angle, a
toy in this box. Everything downstream reports behaviour - the child reached, the
child pointed, the child alternated gaze between the toy and their parent.

Two design decisions are load-bearing:

* **Reach and point are separated by hand shape, not by distance.** An extended
  index finger with curled fingers is a point; an open hand extended toward an
  object is a reach. The clinical framework treats them as different behaviours
  in different domains, so conflating them would corrupt the profile.
* **Events are debounced into intervals.** A behaviour spanning eight sampled
  frames is one reach, not eight. Counting frames rather than events would make
  every count meaningless.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise

from lumasense_shared import ActivityPart

from ..contracts import BehaviourEvent, Interval
from .gaze import GazeFrame, looks_at
from .objects import FrameDetections, Track
from .pose import PoseFrame, hand_extension_ratio, is_extended_index_finger

#: Arm extension, as a multiple of torso height, above which an arm is reaching.
REACH_EXTENSION_THRESHOLD = 0.85

#: Gap between two detections of the same behaviour that still counts as one event.
EVENT_MERGE_GAP_S = 0.6

#: Minimum duration for a behaviour to be counted at all.
MIN_EVENT_DURATION_S = 0.15

#: How close a hand must come to an object's box, relative to frame width, for the
#: reach to be object-directed rather than an undirected arm movement.
OBJECT_PROXIMITY = 0.12


@dataclass(frozen=True, slots=True)
class FrameObservation:
    """Everything known about one sampled frame, aligned by timestamp.

    ``frame_width`` and ``frame_height`` are carried because MediaPipe landmarks
    are normalised to 0-1 while detector boxes are in pixels. Comparing the two
    without the frame extent is a coordinate-space error that would silently
    misjudge every hand-to-object distance.
    """

    timestamp_s: float
    child_pose: PoseFrame | None
    child_gaze: GazeFrame | None
    detections: FrameDetections
    child_track: Track | None
    parent_track: Track | None
    frame_width: int
    frame_height: int


def recognise(
    observations: list[FrameObservation],
    part: ActivityPart | None = None,
) -> list[BehaviourEvent]:
    """Turn per-frame observations into a debounced behaviour timeline.

    Args:
        observations: frames in presentation order.
        part: the activity part these frames belong to, tagged onto every event.

    Returns:
        Behaviour events ordered by start time.
    """
    flags: dict[str, list[tuple[float, str | None]]] = {}

    for observation in observations:
        for kind, target in _classify_frame(observation):
            flags.setdefault(kind, []).append((observation.timestamp_s, target))

    events: list[BehaviourEvent] = []
    for kind, hits in flags.items():
        events.extend(_debounce(kind, hits, part))
    return sorted(events, key=lambda event: event.interval.start_s)


def _classify_frame(observation: FrameObservation) -> list[tuple[str, str | None]]:
    """Return the behaviours visible in a single frame."""
    found: list[tuple[str, str | None]] = []
    pose = observation.child_pose
    if pose is None:
        return found

    nearest_object = _nearest_object(observation)

    # --- manual behaviours -----------------------------------------------------
    for side, hand in (("left", pose.left_hand), ("right", pose.right_hand)):
        extension = hand_extension_ratio(pose, side)
        if extension is None or extension < REACH_EXTENSION_THRESHOLD:
            continue
        if is_extended_index_finger(hand):
            found.append(("point", nearest_object.label if nearest_object else None))
        elif nearest_object is not None and _hand_near_object(
            pose, side, nearest_object, observation.frame_width, observation.frame_height
        ):
            found.append(("reach", nearest_object.label))
        else:
            found.append(("reach", None))

    if _is_holding_up(pose, observation):
        found.append(("show", nearest_object.label if nearest_object else None))

    # --- gaze behaviours -------------------------------------------------------
    gaze = observation.child_gaze
    if gaze is not None and observation.child_track is not None:
        origin = observation.child_track.box.centre
        if observation.parent_track is not None and looks_at(
            gaze.gaze, gaze.head, origin, observation.parent_track.box.centre
        ):
            found.append(("gaze_to_parent", None))
        if nearest_object is not None and looks_at(
            gaze.gaze, gaze.head, origin, nearest_object.box.centre
        ):
            found.append(("gaze_to_object", nearest_object.label))

    return found


def _nearest_object(observation: FrameObservation) -> Track | None:
    """The tracked object closest to the child, if any."""
    objects = observation.detections.objects()
    if not objects or observation.child_track is None:
        return objects[0] if objects else None
    child_centre = observation.child_track.box.centre
    return min(
        objects,
        key=lambda track: _squared_distance(track.box.centre, child_centre),
    )


def _hand_near_object(
    pose: PoseFrame,
    side: str,
    target: Track,
    frame_width: int,
    frame_height: int,
) -> bool:
    """Whether the extended hand is close enough to the object to be reaching for it.

    Landmarks are normalised to 0-1; detector boxes are in pixels. The box centre
    is converted into the normalised frame using the actual frame extent, so the
    comparison is in one coordinate space.
    """
    from .pose import LEFT_WRIST, RIGHT_WRIST

    wrist = pose.body.get(LEFT_WRIST if side == "left" else RIGHT_WRIST)
    if wrist is None or frame_width <= 0 or frame_height <= 0:
        return False

    target_x, target_y = target.box.centre
    dx = wrist.x - target_x / frame_width
    dy = wrist.y - target_y / frame_height
    return bool((dx * dx + dy * dy) ** 0.5 < OBJECT_PROXIMITY)


def _is_holding_up(pose: PoseFrame, observation: FrameObservation) -> bool:
    """Whether the child is holding an object up toward the parent.

    Showing is the proto-declarative behaviour: the object is raised above the
    child's own shoulder line, toward the partner, without being handed over. It
    is scored separately from giving, which the framework treats as a distinct
    exchange.
    """
    from .pose import LEFT_SHOULDER, LEFT_WRIST, RIGHT_SHOULDER, RIGHT_WRIST

    if observation.parent_track is None:
        return False
    shoulder = pose.body.get(LEFT_SHOULDER) or pose.body.get(RIGHT_SHOULDER)
    if shoulder is None:
        return False
    for wrist_index in (LEFT_WRIST, RIGHT_WRIST):
        wrist = pose.body.get(wrist_index)
        # Image y grows downward, so a raised wrist has a *smaller* y.
        if wrist is not None and wrist.y < shoulder.y:
            return True
    return False


def _squared_distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Squared Euclidean distance between two points."""
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def _debounce(
    kind: str,
    hits: list[tuple[float, str | None]],
    part: ActivityPart | None,
) -> list[BehaviourEvent]:
    """Merge consecutive frame hits into discrete behaviour events."""
    if not hits:
        return []

    events: list[BehaviourEvent] = []
    start, target = hits[0]
    previous = start

    for timestamp, hit_target in hits[1:]:
        if timestamp - previous > EVENT_MERGE_GAP_S:
            events.append(_make_event(kind, start, previous, target, part))
            start, target = timestamp, hit_target
        previous = timestamp

    events.append(_make_event(kind, start, previous, target, part))
    return events


def _make_event(
    kind: str,
    start_s: float,
    end_s: float,
    target: str | None,
    part: ActivityPart | None,
) -> BehaviourEvent:
    """Build one behaviour event, giving instantaneous hits a minimum duration.

    A behaviour seen in exactly one sampled frame is real - at 12 fps a quick
    point occupies one frame - so it is given the minimum duration rather than
    being discarded as zero-length.
    """
    duration = max(end_s - start_s, MIN_EVENT_DURATION_S)
    return BehaviourEvent(
        kind=kind,
        interval=Interval(start_s=start_s, end_s=start_s + duration),
        actor="child",
        target=target,
        part=part,
    )


def detect_alternating_gaze(events: list[BehaviourEvent]) -> list[BehaviourEvent]:
    """Derive alternating-gaze events from gaze-to-object and gaze-to-parent.

    Alternating gaze - object, partner, object - is the behaviour that most
    distinguishes proto-declarative communication from simple object interest, so
    it is derived explicitly rather than left for the feature layer to infer.

    Args:
        events: a behaviour timeline containing gaze events.

    Returns:
        One ``gaze_alternating`` event per detected shift between targets.
    """
    gazes = sorted(
        (e for e in events if e.kind in {"gaze_to_object", "gaze_to_parent"}),
        key=lambda e: e.interval.start_s,
    )
    alternations: list[BehaviourEvent] = []
    for earlier, later in pairwise(gazes):
        if earlier.kind == later.kind:
            continue
        gap = later.interval.start_s - earlier.interval.end_s
        # A shift separated by more than three seconds is two separate looks,
        # not one alternation.
        if 0 <= gap <= 3.0:
            alternations.append(
                BehaviourEvent(
                    kind="gaze_alternating",
                    interval=Interval(
                        start_s=earlier.interval.start_s,
                        end_s=later.interval.end_s,
                    ),
                    actor="child",
                    part=earlier.part,
                )
            )
    return alternations
