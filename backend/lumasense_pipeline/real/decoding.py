"""Video probing and frame decoding for real mode.

**Runs on the workspace PC only.** Every heavy import (`cv2`, `numpy`) is inside a
function, so importing this module on the dev laptop or in a web process costs
nothing. Build spec 1.2 forbids running any of this here; it is written to be
correct on first execution on the workspace PC.

Probing uses ``ffprobe`` rather than OpenCV, because OpenCV silently reports
plausible-looking metadata for a truncated file where ``ffprobe`` reports the
truth - and distinguishing a truncated upload from a short recording is exactly
what the QC integrity dimension exists to do.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..config import PipelineConfig
from ..contracts import UndecodableVideoError

if TYPE_CHECKING:  # pragma: no cover - typing only, never imported at runtime
    import numpy as np

#: Give ffprobe a hard ceiling: a malformed file must not hang a worker.
_PROBE_TIMEOUT_S = 60


@dataclass(frozen=True, slots=True)
class VideoMetadata:
    """Container metadata as reported by ffprobe."""

    duration_s: float
    width: int
    height: int
    fps: float
    has_audio: bool
    audio_sample_rate_hz: int | None
    codec: str
    frame_count: int | None
    is_truncated: bool

    @property
    def is_landscape(self) -> bool:
        """Whether the frame is wider than it is tall."""
        return self.width > self.height


def probe(path: Path, config: PipelineConfig) -> VideoMetadata:
    """Read container metadata without decoding the whole file.

    Args:
        path: the video file.
        config: supplies the ffprobe binary name.

    Returns:
        The parsed metadata.

    Raises:
        UndecodableVideoError: if the file is missing, or ffprobe cannot read it.
    """
    if not path.is_file():
        raise UndecodableVideoError(f"video file not found: {path}")
    if shutil.which(config.ffprobe_binary) is None:
        raise UndecodableVideoError(
            f"{config.ffprobe_binary} is not on PATH; install FFmpeg on the workspace PC"
        )

    command = [
        config.ffprobe_binary,
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_entries",
        "stream=index,codec_type,codec_name,width,height,avg_frame_rate,nb_frames,sample_rate",
        str(path),
    ]
    try:
        completed = subprocess.run(  # noqa: S603 - fixed argv, no shell, path is ours
            command,
            capture_output=True,
            text=True,
            check=True,
            timeout=_PROBE_TIMEOUT_S,
        )
    except subprocess.TimeoutExpired as exc:
        raise UndecodableVideoError(f"ffprobe timed out on {path}") from exc
    except subprocess.CalledProcessError as exc:
        raise UndecodableVideoError(f"ffprobe could not read {path}: {exc.stderr}") from exc

    payload: dict[str, Any] = json.loads(completed.stdout or "{}")
    streams: list[dict[str, Any]] = payload.get("streams", [])
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    if video_stream is None:
        raise UndecodableVideoError(f"{path} contains no video stream")

    duration_raw = payload.get("format", {}).get("duration")
    duration_s = float(duration_raw) if duration_raw is not None else 0.0
    frame_count = _optional_int(video_stream.get("nb_frames"))
    fps = _parse_frame_rate(video_stream.get("avg_frame_rate"))

    # A container whose declared duration and frame count disagree by more than a
    # second of video is very likely a truncated upload.
    is_truncated = duration_s <= 0.0
    if frame_count is not None and fps > 0 and duration_s > 0:
        implied = frame_count / fps
        is_truncated = is_truncated or abs(implied - duration_s) > max(1.0, 0.1 * duration_s)

    return VideoMetadata(
        duration_s=duration_s,
        width=int(video_stream.get("width", 0)),
        height=int(video_stream.get("height", 0)),
        fps=fps,
        has_audio=audio_stream is not None,
        audio_sample_rate_hz=_optional_int(
            audio_stream.get("sample_rate") if audio_stream else None
        ),
        codec=str(video_stream.get("codec_name", "unknown")),
        frame_count=frame_count,
        is_truncated=is_truncated,
    )


def _optional_int(value: Any) -> int | None:
    """Parse an optional integer field from ffprobe output."""
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _parse_frame_rate(value: Any) -> float:
    """Parse ffprobe's ``num/den`` frame-rate notation."""
    if not value or not isinstance(value, str) or "/" not in value:
        return 0.0
    numerator, _, denominator = value.partition("/")
    try:
        den = float(denominator)
        return float(numerator) / den if den else 0.0
    except ValueError:
        return 0.0


@dataclass(frozen=True, slots=True)
class SampledFrame:
    """One decoded frame, with the timestamp it was taken from."""

    index: int
    timestamp_s: float
    image: Any
    """BGR ``numpy.ndarray`` as produced by OpenCV. Typed loosely so this module
    imports no numpy at module scope."""


def iter_frames(
    path: Path,
    config: PipelineConfig,
    metadata: VideoMetadata,
) -> Iterator[SampledFrame]:
    """Yield frames at the configured sampling rate, downscaled.

    Decoding every frame of a three-minute 1080p recording wastes most of the GPU
    budget on redundant images. Sampling at 12 fps and 720p keeps every behaviour
    the protocol scores resolvable while cutting the work by roughly an order of
    magnitude.

    Args:
        path: the video file.
        config: supplies the sampling rate and maximum height.
        metadata: probed metadata, for the source frame rate.

    Yields:
        Sampled frames in presentation order.

    Raises:
        UndecodableVideoError: if OpenCV cannot open the file.
    """
    import cv2  # Heavy: real mode only.

    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise UndecodableVideoError(f"OpenCV could not open {path}")

    try:
        source_fps = metadata.fps if metadata.fps > 0 else config.sampling.vision_fps
        stride = max(1, int(round(source_fps / config.sampling.vision_fps)))
        max_height = config.sampling.vision_max_height

        source_index = 0
        emitted = 0
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if source_index % stride == 0:
                height, width = frame.shape[:2]
                if height > max_height:
                    scale = max_height / height
                    frame = cv2.resize(
                        frame,
                        (int(width * scale), max_height),
                        interpolation=cv2.INTER_AREA,
                    )
                yield SampledFrame(
                    index=emitted,
                    timestamp_s=source_index / source_fps,
                    image=frame,
                )
                emitted += 1
            source_index += 1
    finally:
        capture.release()


def extract_audio(path: Path, config: PipelineConfig) -> np.ndarray:
    """Decode the audio track to a mono float32 waveform.

    Args:
        path: the video file.
        config: supplies the ffmpeg binary and target sample rate.

    Returns:
        A 1-D float32 array in [-1, 1].

    Raises:
        UndecodableVideoError: if ffmpeg cannot produce audio.
    """
    import numpy as np  # Heavy: real mode only.

    sample_rate = config.sampling.audio_sample_rate_hz
    command = [
        config.ffmpeg_binary,
        "-nostdin",
        "-v",
        "error",
        "-i",
        str(path),
        "-f",
        "s16le",
        "-acodec",
        "pcm_s16le",
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "-",
    ]
    try:
        completed = subprocess.run(  # noqa: S603 - fixed argv, no shell, path is ours
            command,
            capture_output=True,
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        raise UndecodableVideoError(
            f"ffmpeg could not decode audio from {path}: {exc.stderr.decode('utf-8', 'replace')}"
        ) from exc

    if not completed.stdout:
        raise UndecodableVideoError(f"{path} produced an empty audio track")

    pcm = np.frombuffer(completed.stdout, dtype=np.int16).astype(np.float32)
    return pcm / 32768.0
