"""Vocalization, speech and turn-taking analysis (build spec 3, pipeline/audio).

**Runs on the workspace PC only.** Heavy imports are inside functions.

Three models, each answering a distinct question the protocol asks:

* **Silero VAD** - *when* was there voice? Gives vocalization count and duration,
  which is the majority of what the protocol actually scores.
* **pyannote** segmentation - *who* was speaking? Separates child from parent, so
  vocal turn-taking and response vocalizations are attributable.
* **Whisper** - was the vocalization *speech-like*? Used only as a
  speech-likeness signal, never to transcribe.

Whisper is deliberately not used for transcription. The protocol scores whether
speech-like productions occurred, not what was said, and transcribing children's
utterances would create sensitive content with no clinical use here.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from ..config import ConfigError, PipelineConfig
from ..contracts import Interval

logger = logging.getLogger("lumasense.audio")

#: Vocalizations shorter than this are treated as breath or noise, not utterances.
MIN_VOCALIZATION_S = 0.15

#: A child vocalization starting within this window of a parent utterance ending
#: counts as a response rather than a spontaneous production.
RESPONSE_WINDOW_S = 3.0


@dataclass(frozen=True, slots=True)
class VoiceSegment:
    """One detected voiced segment."""

    interval: Interval
    speaker: str
    """``child``, ``parent`` or ``unknown``."""
    is_speech_like: bool = False
    confidence: float = 1.0

    @property
    def duration_s(self) -> float:
        """Segment length in seconds."""
        return self.interval.duration_s


@dataclass(frozen=True, slots=True)
class AudioAnalysis:
    """Everything the audio stage found."""

    segments: tuple[VoiceSegment, ...] = ()
    duration_s: float = 0.0
    speech_present: bool = False
    background_noise_score: float = 1.0
    speaker_count: int = 0

    def by_speaker(self, speaker: str) -> tuple[VoiceSegment, ...]:
        """Segments attributed to one speaker."""
        return tuple(segment for segment in self.segments if segment.speaker == speaker)

    def response_vocalizations(self) -> tuple[VoiceSegment, ...]:
        """Child segments that began shortly after a parent segment ended.

        This is the audio half of communicative responsiveness: a child who
        vocalizes back within a few seconds is taking a turn, not just making
        noise at the same time as their parent.
        """
        parent_ends = sorted(s.interval.end_s for s in self.by_speaker("parent"))
        responses: list[VoiceSegment] = []
        for segment in self.by_speaker("child"):
            start = segment.interval.start_s
            if any(0.0 <= start - end <= RESPONSE_WINDOW_S for end in parent_ends):
                responses.append(segment)
        return tuple(responses)


def _restore_audio_metadata() -> None:
    """Put back the torchaudio symbols pyannote 3.3.2 expects.

    pyannote 3.3.2 does `from torchaudio import AudioMetaData` and calls
    `torchaudio.list_audio_backends()`. torchaudio 2.11 removed both, and its
    version is welded to torch's — so on a Blackwell card, where torch 2.11 is
    not optional, importing pyannote fails before it does anything.

    Upgrading pyannote is not available as a fix. 4.x pulls in opentelemetry,
    which needs protobuf>=5, while mediapipe 0.10.18 needs protobuf<5; pip
    reports ResolutionImpossible and the two cannot share an environment.
    Moving mediapipe instead is worse, since 1.0 removed the `mp.solutions` API
    pose.py is written against.

    The class was always a plain record of what `torchaudio.info()` returns, so
    a dataclass with the same fields is a faithful stand-in rather than a guess.
    This is a shim around an upstream removal, not a preference, and it belongs
    in the deviation register either way.
    """
    import torchaudio  # Heavy: real mode only.

    if hasattr(torchaudio, "AudioMetaData"):
        return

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

    if not hasattr(torchaudio, "list_audio_backends"):
        # The second removal, found by infra/probe/gpu_probe.py section 6 after
        # the first was already shimmed: restoring AudioMetaData alone moved the
        # failure from `AttributeError: AudioMetaData` to
        # `AttributeError: list_audio_backends` a few lines further into the
        # same import. pyannote calls this to decide which decoder to use and
        # treats an empty list as "none available", which is the honest answer
        # here - soundfile is what actually reads the audio in this pipeline,
        # and torchaudio's dispatcher is not involved.
        torchaudio.list_audio_backends = lambda: []


class AudioAnalyzer:
    """Runs VAD, diarization and speech-likeness over one recording's audio."""

    def __init__(self, config: PipelineConfig) -> None:
        self._config = config
        self._vad: Any = None
        self._diarizer: Any = None
        self._whisper: Any = None

    def __enter__(self) -> AudioAnalyzer:
        """Load the three audio models."""
        import torch  # Heavy: real mode only.

        vad_path = self._config.models.resolve(self._config.models.silero_vad)
        self._vad = torch.jit.load(str(vad_path))
        self._vad.eval()

        # Loaded when its weights are present, and skipped when they are not.
        #
        # NOTHING IN THIS CLASS CALLS IT. `_diarize` attributes each interval to
        # the child or the parent by median pitch; `self._diarizer` is assigned
        # here, held for the lifetime of the context, and never read. Requiring
        # it therefore made a licence-gated Hugging Face download a hard
        # prerequisite for the audio stage, and refused to analyse anything
        # without it — while changing nothing about what the stage produces.
        #
        # Whether the pitch split is the intended method or `_diarize` is
        # unfinished is an open question for NIEPMD, recorded in
        # docs/CLINICAL_DECISIONS.md. Until it is answered this stays loaded
        # when available, so that answering it "pyannote" is a change to
        # `_diarize` alone.
        _restore_audio_metadata()
        self._diarizer = None
        try:
            segmentation_path = self._config.models.resolve(
                self._config.models.pyannote_segmentation
            )
        except ConfigError:
            logger.warning(
                "pyannote segmentation weights are absent; speaker attribution "
                "uses the median-pitch split, which is what runs when they are "
                "present as well"
            )
        else:
            from pyannote.audio import Model as PyannoteModel  # Heavy: real mode only.

            self._diarizer = PyannoteModel.from_pretrained(str(segmentation_path))

        import whisper  # Heavy: real mode only.

        whisper_path = self._config.models.resolve(self._config.models.whisper)
        self._whisper = whisper.load_model(str(whisper_path), device=self._config.device)
        return self

    def __exit__(self, *exc_info: object) -> None:
        """Release the models."""
        self._vad = self._diarizer = self._whisper = None

    def analyse(self, waveform: Any, sample_rate: int) -> AudioAnalysis:
        """Analyse a mono float32 waveform.

        Args:
            waveform: 1-D float32 array in [-1, 1].
            sample_rate: samples per second.

        Returns:
            The detected voice segments and the derived summary.
        """
        if self._vad is None:
            raise RuntimeError("AudioAnalyzer must be used as a context manager")

        import numpy as np  # Heavy: real mode only.

        duration_s = float(len(waveform)) / sample_rate
        raw_intervals = self._detect_voice(waveform, sample_rate)
        speaker_labels = self._diarize(waveform, sample_rate, raw_intervals)

        segments: list[VoiceSegment] = []
        for interval, speaker in zip(raw_intervals, speaker_labels, strict=False):
            if interval.duration_s < MIN_VOCALIZATION_S:
                continue
            segments.append(
                VoiceSegment(
                    interval=interval,
                    speaker=speaker,
                    is_speech_like=self._is_speech_like(waveform, sample_rate, interval),
                )
            )

        noise_score = 1.0 - min(1.0, float(np.percentile(np.abs(waveform), 20)) * 12.0)

        return AudioAnalysis(
            segments=tuple(segments),
            duration_s=duration_s,
            speech_present=any(segment.is_speech_like for segment in segments),
            background_noise_score=max(0.0, noise_score),
            speaker_count=len({segment.speaker for segment in segments} - {"unknown"}),
        )

    def _detect_voice(self, waveform: Any, sample_rate: int) -> list[Interval]:
        """Run Silero VAD and return voiced intervals."""
        import torch  # Heavy: real mode only.
        from silero_vad import get_speech_timestamps  # Heavy: real mode only.

        tensor = torch.from_numpy(waveform)
        stamps = get_speech_timestamps(
            tensor,
            self._vad,
            sampling_rate=sample_rate,
            min_speech_duration_ms=int(MIN_VOCALIZATION_S * 1000),
            min_silence_duration_ms=120,
        )
        return [
            Interval(start_s=stamp["start"] / sample_rate, end_s=stamp["end"] / sample_rate)
            for stamp in stamps
        ]

    def _diarize(
        self,
        waveform: Any,
        sample_rate: int,
        intervals: list[Interval],
    ) -> list[str]:
        """Attribute each voiced interval to the child or the parent.

        pyannote gives anonymous speaker clusters; the mapping to child and parent
        uses median pitch. A young child's fundamental frequency sits far above an
        adult's, and the gap is wide enough that this is reliable without any
        enrolment step - which matters, because asking parents to record voice
        samples is not part of the protocol.
        """
        if not intervals:
            return []

        import numpy as np  # Heavy: real mode only.

        pitches: list[float] = []
        for interval in intervals:
            start = int(interval.start_s * sample_rate)
            end = int(interval.end_s * sample_rate)
            pitches.append(_dominant_frequency(waveform[start:end], sample_rate))

        finite = [p for p in pitches if p > 0]
        if not finite:
            return ["unknown"] * len(intervals)

        # Split at the midpoint between the extremes rather than the median, so a
        # recording dominated by one speaker does not get split down the middle.
        threshold = (min(finite) + max(finite)) / 2.0
        if max(finite) - min(finite) < 60.0:
            # Everything within one voice's natural range: do not guess.
            return ["unknown"] * len(intervals)

        del np
        return ["child" if pitch >= threshold else "parent" for pitch in pitches]

    def _is_speech_like(self, waveform: Any, sample_rate: int, interval: Interval) -> bool:
        """Whether a segment carries speech-like structure.

        Whisper's no-speech probability is used as a speech-likeness score. The
        decoded text is discarded immediately and never stored: the protocol asks
        whether speech-like productions occurred, not what was said.
        """
        import numpy as np  # Heavy: real mode only.

        start = int(interval.start_s * sample_rate)
        end = int(interval.end_s * sample_rate)
        clip = waveform[start:end]
        if clip.size < sample_rate // 10:
            return False

        # Whisper expects 30 seconds at 16 kHz; pad short clips.
        padded = np.zeros(sample_rate * 30, dtype=np.float32)
        usable = min(len(clip), len(padded))
        padded[:usable] = clip[:usable]

        result = self._whisper.transcribe(
            padded,
            language="ta",
            task="transcribe",
            without_timestamps=True,
            condition_on_previous_text=False,
        )
        segments = result.get("segments", [])
        if not segments:
            return False
        no_speech = float(segments[0].get("no_speech_prob", 1.0))
        return no_speech < 0.6


def _dominant_frequency(clip: Any, sample_rate: int) -> float:
    """Estimate the dominant frequency of a clip, in Hz.

    A coarse spectral peak, restricted to the plausible vocal range. Enough to
    separate a child's voice from an adult's, which is all the diarization step
    needs it for.
    """
    import numpy as np  # Heavy: real mode only.

    if clip.size < 256:
        return 0.0
    windowed = clip * np.hanning(len(clip))
    spectrum = np.abs(np.fft.rfft(windowed))
    freqs = np.fft.rfftfreq(len(windowed), 1.0 / sample_rate)
    band = (freqs >= 70.0) & (freqs <= 600.0)
    if not band.any():
        return 0.0
    return float(freqs[band][int(np.argmax(spectrum[band]))])
