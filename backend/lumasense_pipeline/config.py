"""Pipeline configuration and the global mock/real switch (build spec 1.4).

``LUMASENSE_MODE`` decides which :class:`~lumasense_pipeline.provider.AnalysisProvider`
implementation is constructed. Nothing else in the system branches on it:

* ``mock`` - deterministic, realistic fixtures. Imports no heavy library, runs on
  any CPU-only machine, and still honours the capability-masking rule.
* ``real`` - the full GPU pipeline. Runs on the workspace PC only.

``MULCOM_MODE`` is accepted as a legacy alias, because the NIEPMD research
protocol names the switch that way.

This module imports nothing heavier than the standard library and
``lumasense_shared``, so importing it can never pull ``torch`` into a web process.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from lumasense_shared import AnalysisMode

#: Canonical environment variable for the mock/real switch.
MODE_ENV_VAR = "LUMASENSE_MODE"

#: Legacy alias from the research protocol. Read only if the canonical name is unset.
MODE_ENV_VAR_LEGACY = "MULCOM_MODE"

#: Where model weights land on the workspace PC (scripts/download_models.sh).
DEFAULT_MODEL_DIR = Path("models")

#: Sampling defaults from the build spec: vision 12 fps at 720p, audio full rate.
#: Named constants rather than class attributes because ``slots=True`` dataclasses
#: expose slot descriptors, not defaults, when read off the class.
DEFAULT_VISION_FPS = 12.0
DEFAULT_VISION_MAX_HEIGHT = 720
DEFAULT_AUDIO_SAMPLE_RATE_HZ = 16_000


class ConfigError(RuntimeError):
    """The pipeline configuration is invalid or incomplete."""


def resolve_mode(environ: Mapping[str, str] | None = None) -> AnalysisMode:
    """Read the analysis mode from the environment.

    Args:
        environ: environment mapping to read; defaults to ``os.environ``.

    Returns:
        The resolved mode. Defaults to ``mock``, so an unconfigured process can
        never accidentally try to load GPU models.

    Raises:
        ConfigError: if the variable is set to something other than mock or real.
    """
    env = os.environ if environ is None else environ
    raw = env.get(MODE_ENV_VAR) or env.get(MODE_ENV_VAR_LEGACY) or AnalysisMode.MOCK.value
    normalised = raw.strip().lower()
    try:
        return AnalysisMode(normalised)
    except ValueError as exc:
        valid = ", ".join(mode.value for mode in AnalysisMode)
        raise ConfigError(
            f"{MODE_ENV_VAR}={raw!r} is not a valid mode; expected one of: {valid}"
        ) from exc


@dataclass(frozen=True, slots=True)
class SamplingConfig:
    """How densely the pipeline samples a recording.

    Defaults follow the build spec: vision at 12 fps downscaled to 720p, audio at
    its full rate. Sampling below the source frame rate is what makes a 2-3 minute
    recording tractable on a single GPU; 12 fps still resolves a gaze shift or a
    reach, which are the fastest behaviours the protocol scores.
    """

    vision_fps: float = DEFAULT_VISION_FPS
    vision_max_height: int = DEFAULT_VISION_MAX_HEIGHT
    audio_sample_rate_hz: int = DEFAULT_AUDIO_SAMPLE_RATE_HZ
    audio_mono: bool = True

    def __post_init__(self) -> None:
        """Reject a sampling configuration that could not resolve the behaviours."""
        if self.vision_fps <= 0:
            raise ConfigError("sampling.vision_fps must be positive")
        if self.vision_fps < 6:
            raise ConfigError(
                f"sampling.vision_fps={self.vision_fps} is too low to resolve gaze shifts "
                "and reaches; the protocol needs at least 6 fps"
            )
        if self.vision_max_height < 240:
            raise ConfigError("sampling.vision_max_height must be at least 240")
        if self.audio_sample_rate_hz < 8_000:
            raise ConfigError("sampling.audio_sample_rate_hz must be at least 8000")


@dataclass(frozen=True, slots=True)
class ModelPaths:
    """Filesystem locations of the model weights, relative to ``model_dir``.

    Only read in ``real`` mode. ``scripts/download_models.sh`` populates them on
    the workspace PC with sha256 verification; weights are never committed.
    """

    model_dir: Path = DEFAULT_MODEL_DIR
    gaze_l2cs: str = "l2cs/l2cs_gaze360_resnet50.pkl"
    head_pose_sixdrepnet: str = "sixdrepnet/sixdrepnet_300wlp.pth"
    #: One file, where MMDetection needed a checkpoint and a Python config
    #: beside it. Ultralytics weights carry their own architecture.
    object_detector: str = "yolo/yolo11x.pt"
    whisper: str = "whisper/small.pt"
    silero_vad: str = "silero/silero_vad.jit"
    pyannote_segmentation: str = "pyannote/segmentation-3.0.bin"

    def resolve(self, relative: str) -> Path:
        """Return the absolute path of one weight file.

        Raises:
            ConfigError: if the weight file is missing. The message points at the
                download script rather than leaving a bare FileNotFoundError.
        """
        path = self.model_dir / relative
        if not path.is_file():
            raise ConfigError(
                f"model weights not found: {path}\n"
                "Run scripts/download_models.sh on the workspace PC first."
            )
        return path


@dataclass(frozen=True, slots=True)
class PipelineConfig:
    """Everything the pipeline needs to run one video.

    Attributes:
        mode: mock or real.
        sampling: frame and audio sampling rates.
        models: weight locations, used only in real mode.
        device: torch device string, used only in real mode.
        extractor_version: recorded on every feature set, so a stored result can
            always be traced back to the code that produced it.
        ffmpeg_binary: used for probing and decoding in real mode.
    """

    mode: AnalysisMode = AnalysisMode.MOCK
    sampling: SamplingConfig = field(default_factory=SamplingConfig)
    models: ModelPaths = field(default_factory=ModelPaths)
    device: str = "cuda"
    extractor_version: str = "detect-v1"
    ffmpeg_binary: str = "ffmpeg"
    ffprobe_binary: str = "ffprobe"

    @property
    def is_mock(self) -> bool:
        """Whether this configuration runs without any heavy library."""
        return self.mode is AnalysisMode.MOCK

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> PipelineConfig:
        """Build a configuration from environment variables.

        Recognised variables, all optional:
        ``LUMASENSE_MODE`` (or ``MULCOM_MODE``), ``LUMASENSE_MODEL_DIR``,
        ``LUMASENSE_DEVICE``, ``LUMASENSE_VISION_FPS``,
        ``LUMASENSE_VISION_MAX_HEIGHT``, ``LUMASENSE_EXTRACTOR_VERSION``.

        Raises:
            ConfigError: if a variable is present but unparseable.
        """
        env = os.environ if environ is None else environ
        mode = resolve_mode(env)

        sampling = SamplingConfig(
            vision_fps=_float_env(env, "LUMASENSE_VISION_FPS", DEFAULT_VISION_FPS),
            vision_max_height=_int_env(
                env, "LUMASENSE_VISION_MAX_HEIGHT", DEFAULT_VISION_MAX_HEIGHT
            ),
        )
        models = ModelPaths(model_dir=Path(env.get("LUMASENSE_MODEL_DIR", str(DEFAULT_MODEL_DIR))))

        return cls(
            mode=mode,
            sampling=sampling,
            models=models,
            device=env.get("LUMASENSE_DEVICE", "cuda"),
            extractor_version=env.get("LUMASENSE_EXTRACTOR_VERSION", "detect-v1"),
        )


def _float_env(environ: Mapping[str, str], name: str, default: float) -> float:
    """Read a float environment variable, or return the default."""
    raw = environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise ConfigError(f"{name}={raw!r} is not a number") from exc


def _int_env(environ: Mapping[str, str], name: str, default: int) -> int:
    """Read an integer environment variable, or return the default."""
    raw = environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name}={raw!r} is not an integer") from exc
