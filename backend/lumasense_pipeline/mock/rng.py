"""Deterministic pseudo-randomness for mock mode.

Two properties matter and are tested:

* **Determinism.** The same video id always produces the same output, on any
  machine, in any process, in any order. Seeds come from a SHA-256 of the
  identifying strings rather than from process state, so nothing depends on
  import order or on a global RNG.
* **Coherence.** A participant's five recordings share one latent ability, drawn
  from the participant code, so A1 through A5 describe the same child rather than
  five unrelated ones.

Standard library only.
"""

from __future__ import annotations

import hashlib
import math
import random
from dataclasses import dataclass

from lumasense_shared import DOMAIN_ORDER, Domain


def seed_from(*parts: str) -> int:
    """Derive a stable 64-bit seed from identifying strings.

    Uses SHA-256 rather than :func:`hash`, whose output is randomised per process
    unless ``PYTHONHASHSEED`` is fixed.
    """
    digest = hashlib.sha256("\x1f".join(parts).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


class DeterministicRng:
    """A small, stable random source.

    Wraps :class:`random.Random`, but exposes only ``random()``-derived helpers.
    The Mersenne Twister stream for a given integer seed is stable across CPython
    versions and platforms, and every helper here is a pure function of that
    stream, so mock output is reproducible.
    """

    def __init__(self, seed: int) -> None:
        # Not cryptographic by design: this generates reproducible clinical
        # fixtures, and reproducibility is the whole point.
        self._rng = random.Random(seed)  # noqa: S311

    def unit(self) -> float:
        """A float in [0, 1)."""
        return self._rng.random()

    def uniform(self, low: float, high: float) -> float:
        """A float in [low, high]."""
        return low + (high - low) * self.unit()

    def normal(self, mean: float = 0.0, sigma: float = 1.0) -> float:
        """A normal deviate, via Box-Muller on two uniforms."""
        u1 = max(self.unit(), 1e-12)
        u2 = self.unit()
        return mean + sigma * math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)

    def chance(self, probability: float) -> bool:
        """``True`` with the given probability."""
        return self.unit() < probability

    def choice(self, options: list[str]) -> str:
        """Pick one option.

        Raises:
            ValueError: if ``options`` is empty.
        """
        if not options:
            raise ValueError("cannot choose from an empty sequence")
        return options[min(int(self.unit() * len(options)), len(options) - 1)]

    def jitter(self, value: float, spread: float) -> float:
        """Perturb a value by a fraction of itself, never below zero."""
        return max(0.0, value * (1.0 + self.uniform(-spread, spread)))


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    """Constrain a value to a range."""
    return max(low, min(high, value))


@dataclass(frozen=True, slots=True)
class ChildProfile:
    """A synthetic child's latent communication ability.

    One latent value per domain, on 0-1. Feature values are derived from these
    rather than drawn independently, which is what makes the mock data
    clinically plausible: a child with strong requesting shows more reaches,
    shorter request latencies and lower prompt levels together, not at random.

    ``overall`` is deliberately **not** the mean of the domain abilities. Build
    spec 2.3 says the overall level is not an average of the domain scores, and
    mock data that contradicted that would teach the demo models the wrong shape.
    """

    abilities: dict[Domain, float]
    overall: float
    engagement: float

    @classmethod
    def for_participant(cls, participant_code: str) -> ChildProfile:
        """Derive a stable latent profile from a participant code."""
        rng = DeterministicRng(seed_from("child", participant_code))

        # A shared communicative core, plus per-domain deviation. Without the
        # shared term every child would look uniformly average across domains;
        # with it, children have recognisable strengths and weaknesses.
        core = rng.uniform(0.15, 0.85)
        abilities = {
            domain: clamp(core + rng.normal(0.0, 0.22), 0.02, 0.98) for domain in DOMAIN_ORDER
        }

        # The overall level tracks the profile's *pattern*, weighting the
        # symbolic and intentional domains more heavily than a flat mean would.
        weighted = (
            0.30 * abilities[Domain.INTENTIONALITY]
            + 0.20 * abilities[Domain.IMITATION]
            + 0.20 * abilities[Domain.SHARING]
            + 0.15 * abilities[Domain.RJA]
            + 0.10 * abilities[Domain.SOCIAL_ENGAGEMENT]
            + 0.05 * abilities[Domain.REQUESTING]
        )
        overall = clamp(weighted + rng.normal(0.0, 0.06), 0.02, 0.98)

        return cls(
            abilities=abilities,
            overall=overall,
            engagement=clamp(core + rng.normal(0.0, 0.15), 0.05, 0.98),
        )

    def ability_for(self, domains: tuple[Domain, ...]) -> float:
        """Mean latent ability across the domains a feature contributes to.

        Features that contribute to no domain - session metadata and probe counts
        - fall back to engagement, which drives how much there is to measure.
        """
        if not domains:
            return self.engagement
        return sum(self.abilities[domain] for domain in domains) / len(domains)


@dataclass(frozen=True, slots=True)
class RecordingQuality:
    """How well one particular recording was made.

    Independent of the child: a well-communicating child can still be filmed
    badly. Drives QC outcomes and how much of the behaviour the detectors are
    assumed to have caught.
    """

    lighting: float
    stability: float
    framing: float
    audio: float
    noise: float

    @classmethod
    def for_video(cls, video_id: str) -> RecordingQuality:
        """Derive a stable recording quality from a video id."""
        rng = DeterministicRng(seed_from("quality", video_id))
        # Most parent recordings are usable; the tail is what QC exists to catch.
        base = clamp(rng.uniform(0.45, 1.0) + rng.normal(0.0, 0.1), 0.05, 1.0)
        return cls(
            lighting=clamp(base + rng.normal(0.0, 0.12), 0.02, 1.0),
            stability=clamp(base + rng.normal(0.0, 0.12), 0.02, 1.0),
            framing=clamp(base + rng.normal(0.0, 0.12), 0.02, 1.0),
            audio=clamp(base + rng.normal(0.0, 0.12), 0.02, 1.0),
            noise=clamp(base + rng.normal(0.0, 0.15), 0.02, 1.0),
        )

    @property
    def overall(self) -> float:
        """A single usability score for the recording."""
        return (self.lighting + self.stability + self.framing + self.audio) / 4.0
