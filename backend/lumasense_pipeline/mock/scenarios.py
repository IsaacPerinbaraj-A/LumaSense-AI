"""Named mock scenarios, so every edge state can be requested rather than hoped for.

Build spec 1.4 requires the frontend to be reviewable against fixtures covering
happy paths **and** edge states: QC failed, processing, re-record requested,
withdrawn participant, low-confidence prediction, empty states. The seed script
(P2) and the MSW fixtures (P8) both need to produce a specific state on demand,
not wait for a hash to land on one.

Passing ``scenario`` on an :class:`~lumasense_pipeline.contracts.AnalysisRequest`
forces one of these. Omitting it derives a scenario from the video id, so an
unseeded corpus still contains a realistic mix.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .rng import DeterministicRng, seed_from


@dataclass(frozen=True, slots=True)
class Scenario:
    """A forced mock outcome.

    Attributes:
        key: the name callers pass.
        label: human-readable description, for fixture documentation.
        failing_dimensions: QC dimension keys forced to ``fail``.
        warning_dimensions: QC dimension keys forced to ``warn``.
        ability_scale: multiplies the child's latent ability, for producing
            deliberately low- or high-functioning demo profiles.
        quality_scale: multiplies recording quality.
        quality_floor: raises every quality-derived dimension to at least this
            score. A scenario that promises "usable but noisy" has to guarantee
            the *unnamed* dimensions pass too, or a fixture asking for an advisory
            warning could still land on a blocking failure from the quality latent.
    """

    key: str
    label: str
    failing_dimensions: tuple[str, ...] = ()
    warning_dimensions: tuple[str, ...] = ()
    ability_scale: float = 1.0
    quality_scale: float = 1.0
    quality_floor: float = 0.0

    @property
    def fails_qc(self) -> bool:
        """Whether this scenario forces at least one QC failure."""
        return bool(self.failing_dimensions)


#: Every scenario the mock provider understands, keyed by name.
SCENARIOS: dict[str, Scenario] = {
    scenario.key: scenario
    for scenario in (
        Scenario(key="typical", label="A usable recording of a typical child"),
        Scenario(
            key="high_ability",
            label="A child communicating well across most domains",
            ability_scale=1.45,
            quality_floor=0.62,
        ),
        Scenario(
            key="low_ability",
            label="A child at an early, pre-intentional stage",
            ability_scale=0.35,
        ),
        Scenario(
            key="qc_failed_lighting",
            label="Too dark to analyse - blocking QC failure",
            failing_dimensions=("lighting",),
            quality_scale=0.3,
        ),
        Scenario(
            key="qc_failed_orientation",
            label="Recorded in portrait - blocking QC failure",
            failing_dimensions=("orientation",),
        ),
        Scenario(
            key="qc_failed_face",
            label="Child's face rarely visible - blocking QC failure",
            failing_dimensions=("face_visible",),
            quality_scale=0.4,
        ),
        Scenario(
            key="qc_failed_duration",
            label="Recording far too short - blocking QC failure",
            failing_dimensions=("duration",),
        ),
        Scenario(
            key="qc_failed_audio",
            label="No usable audio track - blocking QC failure",
            failing_dimensions=("audio_available",),
            quality_scale=0.5,
        ),
        Scenario(
            key="qc_warning_noise",
            label="Usable, but noisy - advisory warning only",
            warning_dimensions=("background_noise", "multiple_speakers"),
            quality_floor=0.75,
        ),
        Scenario(
            key="qc_warning_resolution",
            label="Usable 720p recording - advisory warning only",
            warning_dimensions=("resolution",),
            quality_floor=0.75,
        ),
    )
}

#: Scenarios drawn when the caller does not name one, with their relative weights.
#: Weighted so most recordings are usable and the failure tail is realistic
#: rather than uniform - QC has to be worth running, but not constantly firing.
_WEIGHTED_DEFAULTS: tuple[tuple[str, float], ...] = (
    ("typical", 0.52),
    ("high_ability", 0.10),
    ("low_ability", 0.10),
    ("qc_warning_noise", 0.10),
    ("qc_warning_resolution", 0.06),
    ("qc_failed_lighting", 0.04),
    ("qc_failed_face", 0.03),
    ("qc_failed_orientation", 0.02),
    ("qc_failed_duration", 0.02),
    ("qc_failed_audio", 0.01),
)


class UnknownScenarioError(KeyError):
    """A caller named a scenario the mock provider does not implement."""


def resolve_scenario(video_id: str, requested: str | None = None) -> Scenario:
    """Return the scenario for one recording.

    Args:
        video_id: used to derive a scenario deterministically when none is named.
        requested: an explicit scenario key, or ``None``.

    Returns:
        The resolved scenario.

    Raises:
        UnknownScenarioError: if ``requested`` names an unknown scenario. Failing
            loudly is deliberate: a typo in a fixture should not silently produce
            a healthy recording where an edge state was intended.
    """
    if requested is not None:
        try:
            return SCENARIOS[requested]
        except KeyError as exc:
            known = ", ".join(sorted(SCENARIOS))
            raise UnknownScenarioError(
                f"unknown mock scenario {requested!r}; known scenarios: {known}"
            ) from exc

    rng = DeterministicRng(seed_from("scenario", video_id))
    draw = rng.unit()
    cumulative = 0.0
    for key, weight in _WEIGHTED_DEFAULTS:
        cumulative += weight
        if draw < cumulative:
            return SCENARIOS[key]
    return SCENARIOS["typical"]


@dataclass(frozen=True, slots=True)
class ScenarioCatalogue:
    """The scenarios available to fixture authors, for documentation and tests."""

    keys: tuple[str, ...] = field(default_factory=lambda: tuple(sorted(SCENARIOS)))

    def describe(self) -> dict[str, str]:
        """Return ``{key: label}`` for every scenario."""
        return {key: SCENARIOS[key].label for key in sorted(SCENARIOS)}
