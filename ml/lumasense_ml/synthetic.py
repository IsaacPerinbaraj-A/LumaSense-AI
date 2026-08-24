"""Synthetic cohort generation, for fitting demo models and for evaluation.

Reuses the *same* latent-ability model the pipeline's mock provider uses, imported
rather than reimplemented. That matters more than it looks: if the synthetic SLP
ratings were drawn independently of the synthetic behavioural features, the demo
models would learn a relationship that does not exist, and the seeded workspace
would show an AI profile contradicting the SLP ratings sitting next to it. Sharing
the latent makes the demo internally consistent - the AI agrees with the SLP
roughly as often as a decent model should, and disagrees in the places a real one
would.

Capability flags are honoured throughout (build spec 2.6). A synthetic child who
cannot point has their pointing features masked, exactly as a real one would, so
the demo models are fitted on masked data and the masking correction is exercised
rather than merely asserted.

Standard library only: the generator produces plain dicts, and the pure-Python
models fit from them.
"""

from __future__ import annotations

from dataclasses import dataclass

from lumasense_pipeline.mock.rng import ChildProfile, DeterministicRng, RecordingQuality, seed_from
from lumasense_pipeline.mock.scenarios import SCENARIOS
from lumasense_shared import (
    DOMAIN_ORDER,
    Activity,
    Domain,
    DomainRating,
    OverallLevel,
    ParticipantGroup,
    PredictionHorizon,
)
from lumasense_shared.generated.constants import (
    AacUseAccess,
    CurrentCommunicationMode,
    DevelopmentalLevel,
    HearingStatus,
    MotorStatus,
    Timepoint,
    UpperLimbFunctionalStatus,
    VisionStatus,
)
from lumasense_shared.masking import CapabilityProfile
from lumasense_shared.schemas import (
    BehaviouralFeatureSet,
    CapabilityFlagSet,
    ClinicalBaseline,
    DomainRatingEntry,
    DomainRatingSet,
)

from .contracts import TrainingExample
from .engineering import build_feature_vector
from .profile.overall import ClinicalDecisionRule

#: Share of synthetic children given a motor limitation, roughly reflecting that
#: group G1 is one of three groups and not every child in it cannot point.
_MOTOR_LIMITED_SHARE = 0.22

#: Share given a sensory limitation.
_VISION_LIMITED_SHARE = 0.08
_HEARING_LIMITED_SHARE = 0.07


@dataclass(frozen=True, slots=True)
class SyntheticParticipant:
    """One synthetic child, complete enough to train and evaluate on."""

    participant_code: str
    baseline: ClinicalBaseline
    feature_sets: tuple[BehaviouralFeatureSet, ...]
    domain_ratings: DomainRatingSet
    overall_level: OverallLevel
    followup_ratings: dict[PredictionHorizon, dict[Domain, DomainRating]]
    followup_overall: dict[PredictionHorizon, OverallLevel]
    child: ChildProfile


def generate_cohort(
    size: int,
    seed_prefix: str = "synthetic",
    code_prefix: str = "SYN",
) -> list[SyntheticParticipant]:
    """Generate a deterministic synthetic cohort.

    Args:
        size: how many participants.
        seed_prefix: namespaces the seeds, so two cohorts can differ.
        code_prefix: participant-code prefix. Deliberately not ``MUL``, so
            synthetic participants can never be confused with real ones.

    Returns:
        The cohort, in a stable order.
    """
    return [
        _generate_one(f"{code_prefix}-{index:04d}", seed_prefix) for index in range(1, size + 1)
    ]


def _generate_one(participant_code: str, seed_prefix: str) -> SyntheticParticipant:
    """Generate one synthetic participant with baseline and two follow-ups."""
    rng = DeterministicRng(seed_from(seed_prefix, participant_code))
    child = ChildProfile.for_participant(participant_code)

    capabilities, baseline = _clinical_baseline(rng, child, participant_code)
    profile = capabilities.to_profile()

    feature_sets = _feature_sets(participant_code, child, profile, rng)
    ratings = _domain_ratings(child, profile)
    overall = _overall_level(ratings, feature_sets, baseline)

    followup_ratings: dict[PredictionHorizon, dict[Domain, DomainRating]] = {}
    followup_overall: dict[PredictionHorizon, OverallLevel] = {}
    current = dict(ratings)
    current_overall = overall

    for horizon in (PredictionHorizon.M6, PredictionHorizon.M12):
        current = _advance(current, child, rng, profile)
        followup_ratings[horizon] = dict(current)
        current_overall = _advance_overall(current_overall, current, child, rng, baseline)
        followup_overall[horizon] = current_overall

    return SyntheticParticipant(
        participant_code=participant_code,
        baseline=baseline,
        feature_sets=feature_sets,
        domain_ratings=DomainRatingSet(
            timepoint=Timepoint.BASELINE,
            ratings=tuple(
                DomainRatingEntry(domain=domain, rating=ratings[domain]) for domain in DOMAIN_ORDER
            ),
        ),
        overall_level=overall,
        followup_ratings=followup_ratings,
        followup_overall=followup_overall,
        child=child,
    )


def _clinical_baseline(
    rng: DeterministicRng,
    child: ChildProfile,
    participant_code: str,
) -> tuple[CapabilityFlagSet, ClinicalBaseline]:
    """Draw a clinical baseline, with limitations correlated to the group.

    Motor limitations are concentrated in G1 (cerebral palsy), which is what makes
    the synthetic cohort a genuine test of the masking rule rather than a uniform
    sprinkle of missing values.
    """
    group = [ParticipantGroup.G1, ParticipantGroup.G2, ParticipantGroup.G3][
        min(int(rng.unit() * 3), 2)
    ]

    motor_limited = group is ParticipantGroup.G1 and rng.chance(_MOTOR_LIMITED_SHARE * 3)
    vision_limited = rng.chance(_VISION_LIMITED_SHARE)
    hearing_limited = rng.chance(_HEARING_LIMITED_SHARE)

    capabilities = CapabilityFlagSet(
        pointing_possible=not motor_limited,
        reaching_possible=not motor_limited or rng.chance(0.4),
        upper_limb_restricted=motor_limited,
        vision_adequate=not vision_limited,
        hearing_adequate=not hearing_limited,
        uses_aac=rng.chance(0.18),
    )

    severity = 1.0 - child.overall
    developmental = [
        DevelopmentalLevel.MILD,
        DevelopmentalLevel.MODERATE,
        DevelopmentalLevel.SEVERE,
        DevelopmentalLevel.PROFOUND,
    ][min(int(severity * 4), 3)]

    modes: list[CurrentCommunicationMode] = [CurrentCommunicationMode.EYE_GAZE]
    if child.abilities[Domain.REQUESTING] > 0.35 and capabilities.reaching_possible:
        modes.append(CurrentCommunicationMode.REACHING)
    if child.abilities[Domain.REQUESTING] > 0.55 and capabilities.pointing_possible:
        modes.append(CurrentCommunicationMode.POINTING)
    if child.abilities[Domain.INTENTIONALITY] > 0.3:
        modes.append(CurrentCommunicationMode.VOCALIZATION)
    if capabilities.uses_aac:
        modes.append(CurrentCommunicationMode.AAC_LOW_TECH)
    if child.overall > 0.75:
        modes.append(CurrentCommunicationMode.SINGLE_WORDS)

    baseline = ClinicalBaseline(
        age_months=int(rng.uniform(30, 96)),
        diagnosis_group=group,
        developmental_level=developmental,
        motor_status=(MotorStatus.DEPENDENT if motor_limited else MotorStatus.INDEPENDENT),
        upper_limb_functional_status=(
            UpperLimbFunctionalStatus.NO_FUNCTIONAL_USE
            if motor_limited
            else UpperLimbFunctionalStatus.FUNCTIONAL_BOTH_HANDS
        ),
        hearing_status=(HearingStatus.PROFOUND_LOSS if hearing_limited else HearingStatus.ADEQUATE),
        vision_status=(VisionStatus.PROFOUND_LOSS if vision_limited else VisionStatus.ADEQUATE),
        current_communication_mode=tuple(dict.fromkeys(modes)),
        aac_use_access=(AacUseAccess.IN_ACTIVE_USE if capabilities.uses_aac else AacUseAccess.NONE),
        capability_flags=capabilities,
    )
    del participant_code
    return capabilities, baseline


def _feature_sets(
    participant_code: str,
    child: ChildProfile,
    capabilities: CapabilityProfile,
    rng: DeterministicRng,
) -> tuple[BehaviouralFeatureSet, ...]:
    """Generate the five activities' features through the pipeline's mock path.

    Uses the real mock generator, not a reimplementation, so the demo models are
    fitted on exactly the feature distribution the seeded workspace will show.
    """
    from lumasense_pipeline.mock.generator import generate_raw_features
    from lumasense_shared import ACTIVITIES

    sets: list[BehaviouralFeatureSet] = []
    for activity in Activity:
        # A minority of synthetic recordings fail QC and produce no features, so
        # the models are fitted on incomplete sessions as well as complete ones.
        if rng.chance(0.08):
            continue
        video_id = f"{participant_code}-{activity.value}"
        raw = generate_raw_features(
            activity=activity,
            child=child,
            quality=RecordingQuality.for_video(video_id),
            scenario=SCENARIOS["typical"],
            video_id=video_id,
            analysed_duration_s=float(ACTIVITIES[activity].target_duration_s),
        )
        sets.append(
            BehaviouralFeatureSet.from_raw(
                activity=activity,
                raw_values=raw,
                profile=capabilities,
                mode="mock",
            )
        )
    return tuple(sets)


def _domain_ratings(
    child: ChildProfile,
    capabilities: CapabilityProfile,
) -> dict[Domain, DomainRating]:
    """Map latent ability onto SLP domain ratings.

    The SLP rates what they observe, so a masked domain is still rated - a
    clinician assesses a child who cannot point through other modalities. Only the
    *behavioural features* are masked; the ground-truth rating is not.
    """
    del capabilities
    ratings: dict[Domain, DomainRating] = {}
    for domain in DOMAIN_ORDER:
        ability = child.abilities[domain]
        if ability < 0.25:
            rating = DomainRating.NOT_OBSERVED
        elif ability < 0.45:
            rating = DomainRating.EMERGING
        elif ability < 0.70:
            rating = DomainRating.DEVELOPING
        else:
            rating = DomainRating.ESTABLISHED
        ratings[domain] = rating
    return ratings


def _overall_level(
    ratings: dict[Domain, DomainRating],
    feature_sets: tuple[BehaviouralFeatureSet, ...],
    baseline: ClinicalBaseline,
) -> OverallLevel:
    """Derive the ground-truth overall level from the *pattern* of ratings.

    Uses the clinical decision rule, so the synthetic ground truth is generated by
    a rule that is not an average - matching build spec 2.3. Generating it as a
    mean would teach any model fitted on this cohort exactly the thing the
    protocol forbids.
    """
    rule = ClinicalDecisionRule(uses_aac=baseline.capability_flags.uses_aac)
    vector = build_feature_vector(feature_sets, baseline)
    decision = rule.decide({d: ratings[d] for d in DOMAIN_ORDER}, vector)
    return decision.level if decision.level is not None else OverallLevel.PRE_INTENTIONAL


def _advance(
    ratings: dict[Domain, DomainRating],
    child: ChildProfile,
    rng: DeterministicRng,
    capabilities: CapabilityProfile,
) -> dict[Domain, DomainRating]:
    """Advance the ratings by one follow-up interval.

    Improvement probability rises with the child's engagement and falls as a
    domain approaches its ceiling, which gives the prognostic models a real signal
    to learn rather than noise.
    """
    del capabilities
    advanced: dict[Domain, DomainRating] = {}
    for domain, rating in ratings.items():
        current = int(rating)
        if current >= 3:
            advanced[domain] = rating
            continue
        headroom = (3 - current) / 3
        probability = 0.12 + 0.45 * child.engagement * headroom + 0.15 * child.abilities[domain]
        advanced[domain] = DomainRating(current + 1) if rng.chance(probability) else rating
    return advanced


def _advance_overall(
    current: OverallLevel,
    ratings: dict[Domain, DomainRating],
    child: ChildProfile,
    rng: DeterministicRng,
    baseline: ClinicalBaseline,
) -> OverallLevel:
    """Advance the overall level, consistently with the advanced domain ratings."""
    rule = ClinicalDecisionRule(uses_aac=baseline.capability_flags.uses_aac)
    from .contracts import FeatureVector

    implied = rule.decide(
        {d: ratings[d] for d in DOMAIN_ORDER},
        FeatureVector(values={}, coverage=0.8),
    ).level
    if implied is None:
        return current
    # The level tracks the rule, but never regresses and never jumps two levels:
    # both would be clinically implausible over six months.
    target = max(int(current), min(int(implied), int(current) + 1))
    if target > int(current) and not rng.chance(0.85):
        target = int(current)
    return OverallLevel(target)


def to_training_examples(cohort: list[SyntheticParticipant]) -> list[TrainingExample]:
    """Convert a synthetic cohort into labelled training examples."""
    examples: list[TrainingExample] = []
    for participant in cohort:
        vector = build_feature_vector(participant.feature_sets, participant.baseline)
        examples.append(
            TrainingExample(
                participant_code=participant.participant_code,
                features=vector,
                domain_ratings=participant.domain_ratings.as_mapping(),
                overall_level=participant.overall_level,
                capabilities=participant.baseline.capability_flags.to_profile(),
                followup_domain_ratings=participant.followup_ratings,
                followup_overall_level=participant.followup_overall,
            )
        )
    return examples
