"""Seed the demo dataset.

    python backend/scripts/seed_demo_data.py --reset

Twelve participants across G1-G3, each putting a **different state** on screen.
A demo database where everything succeeded is worse than useless: it hides
exactly the paths that need review — masking, QC failure, thin evidence, an
overdue follow-up, a withdrawal.

The participants, codes and states mirror the MSW fixtures in ``apps/web``
one-for-one, so a screen reviewed against mock data looks the same once it is
pointed at the real API.

**Everything here is synthetic.** Twelve fictional children, generated from a
fixed seed, with no correspondence to any real person. Until NIEPMD's ethics
committee rules on where real participant data may live
(``docs/DATABASE_DECISION.md``), synthetic is the only thing this database holds.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

# Run directly — `python backend/scripts/seed_demo_data.py` — and Python puts only
# this script's own directory on the path. Add the package root so the script
# works without a task runner setting PYTHONPATH first. Mirrors conftest.py.
#
# These paths were left pointing at the pre-restructure layout, so the fallback
# quietly stopped working: it added two directories that do not exist, and the
# script kept running only because `pip install -e backend` and the repo-root
# conftest each happen to cover it. A safety net nothing exercises is not one.
#
# backend/scripts/seed_demo_data.py -> backend/scripts -> backend -> repo root.
_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND = _REPO_ROOT / "backend"
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from random import Random

import sqlalchemy as sa
from argon2 import PasswordHasher
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from lumasense_api.db.base import Base
from lumasense_api.db.models import (
    AnalysisJob,
    AuditLogEntry,
    ClinicalBaseline,
    Consent,
    DomainRatingRecord,
    FeatureVector,
    FollowUp,
    IdentityVault,
    Notification,
    OverallLevelRecord,
    Participant,
    ParticipantGuardian,
    PredictionDomainResult,
    PredictionResult,
    ProfileDomainResult,
    ProfileResult,
    QcResult,
    RecordingSession,
    Report,
    RetentionJob,
    User,
    Video,
)
from lumasense_api.db.session import dispose_engine, session_scope
from lumasense_api.settings import get_settings
from lumasense_shared import (
    DISCLAIMER,
    MASKABLE_FEATURE_KEYS,
    Activity,
    AnalysisMode,
    CapabilityProfile,
    Domain,
    NotificationType,
    ParticipantGroup,
    ParticipantStatus,
    PredictionHorizon,
    RatingSource,
    Role,
    Timepoint,
    UnratedReason,
    VideoStatus,
    apply_masking,
)
from lumasense_shared.generated.constants import (
    AacUseAccess,
    AuditAction,
    DevelopmentalLevel,
    HearingStatus,
    JobStage,
    JobStatus,
    MotorStatus,
    QcOutcome,
    UploadedVia,
    UpperLimbFunctionalStatus,
    VisionStatus,
)

#: Fixed, so two runs produce identical data and a screenshot stays comparable.
SEED = 20260825

#: Demo accounts only. Real accounts are provisioned by an administrator (P3),
#: and this password is never a default for one.
DEMO_PASSWORD = "LumaSense#Demo2026"  # noqa: S105

#: Anchor for relative dates. Read once so a single run is internally
#: consistent, and taken from the clock so "overdue" is genuinely overdue.
NOW = datetime.now(UTC)
TODAY = NOW.date()

CONSENT_VERSION = "niepmd-2026.1"
FEATURE_SET_VERSION = "features_v1"
PROFILE_MODEL_VERSION = "lumasense-profile-0.3.0"
PREDICT_MODEL_VERSION = "lumasense-predict-0.3.0"

#: The five-activity protocol, in order.
ACTIVITIES = list(Activity)


@dataclass(frozen=True)
class Scenario:
    """One demo participant and the state their screen should show."""

    code: str
    group: ParticipantGroup
    child_name: str
    guardian_name: str
    age_months: int
    developmental_level: DevelopmentalLevel
    motor_status: MotorStatus
    upper_limb: UpperLimbFunctionalStatus
    hearing: HearingStatus
    vision: VisionStatus
    aac: AacUseAccess
    communication_modes: list[str]
    flags: dict[str, bool]
    #: What this participant exists to demonstrate.
    note: str
    video_statuses: list[VideoStatus] = field(default_factory=list)
    baseline_ratings: dict[Domain, int | None] = field(default_factory=dict)
    unrated: dict[Domain, UnratedReason] = field(default_factory=dict)
    overall_level: int | None = None
    has_profile: bool = False
    has_prediction: bool = False
    prediction_confidence: str = "normal"
    has_report: bool = False
    followup_offset_days: int | None = None
    withdrawn: bool = False
    guardian_index: int = 0


def _flags(
    *,
    pointing: bool = True,
    reaching: bool = True,
    upper_limb_restricted: bool = False,
    vision: bool = True,
    hearing: bool = True,
    aac: bool = False,
) -> dict[str, bool]:
    """Build a capability-flag mapping.

    Args:
        pointing: whether pointing is physically possible.
        reaching: whether reaching is physically possible.
        upper_limb_restricted: **inverted polarity** — masks when true.
        vision: whether vision is adequate for the visual tasks.
        hearing: whether hearing is adequate for the auditory tasks.
        aac: whether the child uses AAC. Context only; never masks.

    Returns:
        The six flags, keyed by their spec names.
    """
    return {
        "pointing_possible": pointing,
        "reaching_possible": reaching,
        "upper_limb_restricted": upper_limb_restricted,
        "vision_adequate": vision,
        "hearing_adequate": hearing,
        "uses_aac": aac,
    }


ALL_OK = [VideoStatus.PROCESSED] * 5

SCENARIOS: list[Scenario] = [
    Scenario(
        code="MUL-0001",
        group=ParticipantGroup.G1,
        child_name="Aarav Krishnan",
        guardian_name="Meena Krishnan",
        age_months=54,
        developmental_level=DevelopmentalLevel.MODERATE,
        motor_status=MotorStatus.MINIMAL_SUPPORT,
        upper_limb=UpperLimbFunctionalStatus.FUNCTIONAL_BOTH_HANDS,
        hearing=HearingStatus.ADEQUATE,
        vision=VisionStatus.ADEQUATE,
        aac=AacUseAccess.PROVIDED_NOT_USED,
        communication_modes=["eye_gaze", "reaching", "vocalization"],
        flags=_flags(),
        note="Complete: profile, prognosis and report all present",
        video_statuses=ALL_OK,
        baseline_ratings={
            Domain.REQUESTING: 2,
            Domain.SHARING: 1,
            Domain.RJA: 1,
            Domain.INTENTIONALITY: 2,
            Domain.IMITATION: 2,
            Domain.SOCIAL_ENGAGEMENT: 2,
        },
        overall_level=3,
        has_profile=True,
        has_prediction=True,
        has_report=True,
        followup_offset_days=95,
    ),
    Scenario(
        code="MUL-0002",
        group=ParticipantGroup.G1,
        child_name="Divya Raman",
        guardian_name="Lakshmi Raman",
        age_months=61,
        developmental_level=DevelopmentalLevel.SEVERE,
        motor_status=MotorStatus.DEPENDENT,
        upper_limb=UpperLimbFunctionalStatus.NO_FUNCTIONAL_USE,
        hearing=HearingStatus.ADEQUATE,
        vision=VisionStatus.ADEQUATE,
        aac=AacUseAccess.IN_ACTIVE_USE,
        communication_modes=["eye_gaze", "body_movement", "aac_high_tech"],
        flags=_flags(pointing=False, reaching=False, upper_limb_restricted=True, aac=True),
        note="Cannot point or reach: the masked-domain path",
        video_statuses=ALL_OK,
        baseline_ratings={
            Domain.SHARING: 1,
            Domain.INTENTIONALITY: 2,
            Domain.SOCIAL_ENGAGEMENT: 2,
        },
        unrated={
            Domain.REQUESTING: UnratedReason.MASKED,
            Domain.RJA: UnratedReason.MASKED,
            Domain.IMITATION: UnratedReason.MASKED,
        },
        overall_level=2,
        has_profile=True,
        has_prediction=True,
        followup_offset_days=140,
        guardian_index=1,
    ),
    Scenario(
        code="MUL-0003",
        group=ParticipantGroup.G2,
        child_name="Karthik Venkatesh",
        guardian_name="Priya Venkatesh",
        age_months=48,
        developmental_level=DevelopmentalLevel.MODERATE,
        motor_status=MotorStatus.INDEPENDENT,
        upper_limb=UpperLimbFunctionalStatus.FUNCTIONAL_BOTH_HANDS,
        hearing=HearingStatus.ADEQUATE,
        vision=VisionStatus.ADEQUATE,
        aac=AacUseAccess.NONE,
        communication_modes=["gestures", "vocalization", "single_words"],
        flags=_flags(),
        note="QC failure, re-record requested, one domain short of evidence",
        video_statuses=[
            VideoStatus.PROCESSED,
            VideoStatus.QC_FAILED,
            VideoStatus.PROCESSED,
            VideoStatus.QC_FAILED,
            VideoStatus.PROCESSED,
        ],
        baseline_ratings={
            Domain.REQUESTING: 2,
            Domain.SHARING: 2,
            Domain.INTENTIONALITY: 3,
            Domain.IMITATION: 1,
            Domain.SOCIAL_ENGAGEMENT: 2,
        },
        unrated={Domain.RJA: UnratedReason.INSUFFICIENT_EVIDENCE},
        overall_level=3,
        has_profile=True,
        followup_offset_days=200,
    ),
    Scenario(
        code="MUL-0004",
        group=ParticipantGroup.G2,
        child_name="Ananya Suresh",
        guardian_name="Revathi Suresh",
        age_months=66,
        developmental_level=DevelopmentalLevel.MILD,
        motor_status=MotorStatus.INDEPENDENT,
        upper_limb=UpperLimbFunctionalStatus.FUNCTIONAL_BOTH_HANDS,
        hearing=HearingStatus.ADEQUATE,
        vision=VisionStatus.ADEQUATE,
        aac=AacUseAccess.NONE,
        communication_modes=["pointing", "gestures", "single_words", "word_combinations"],
        flags=_flags(),
        note="Complete, higher functioning",
        video_statuses=ALL_OK,
        baseline_ratings={
            Domain.REQUESTING: 3,
            Domain.SHARING: 2,
            Domain.RJA: 3,
            Domain.INTENTIONALITY: 3,
            Domain.IMITATION: 3,
            Domain.SOCIAL_ENGAGEMENT: 3,
        },
        overall_level=4,
        has_profile=True,
        has_prediction=True,
        has_report=True,
        followup_offset_days=110,
        guardian_index=2,
    ),
    Scenario(
        code="MUL-0005",
        group=ParticipantGroup.G3,
        child_name="Rohan Pillai",
        guardian_name="Sneha Pillai",
        age_months=57,
        developmental_level=DevelopmentalLevel.MODERATE,
        motor_status=MotorStatus.MINIMAL_SUPPORT,
        upper_limb=UpperLimbFunctionalStatus.FUNCTIONAL_ONE_HAND,
        hearing=HearingStatus.IMPAIRED_AIDED,
        vision=VisionStatus.ADEQUATE,
        aac=AacUseAccess.ASSESSED_NOT_PROVIDED,
        communication_modes=["reaching", "vocalization", "showing_giving"],
        flags=_flags(),
        note="Session still processing: the in-flight state",
        video_statuses=[VideoStatus.PROCESSING] * 3 + [VideoStatus.UPLOADED] * 2,
        baseline_ratings={},
        followup_offset_days=175,
    ),
    Scenario(
        code="MUL-0006",
        group=ParticipantGroup.G1,
        child_name="Ishaan Kumar",
        guardian_name="Deepa Kumar",
        age_months=72,
        developmental_level=DevelopmentalLevel.SEVERE,
        motor_status=MotorStatus.MODERATE_SUPPORT,
        upper_limb=UpperLimbFunctionalStatus.LIMITED_FUNCTION,
        hearing=HearingStatus.ADEQUATE,
        vision=VisionStatus.IMPAIRED_CORRECTED,
        aac=AacUseAccess.IN_ACTIVE_USE,
        communication_modes=["eye_gaze", "body_movement", "aac_low_tech"],
        flags=_flags(pointing=False, aac=True),
        note="Follow-up due",
        video_statuses=ALL_OK,
        baseline_ratings={
            Domain.SHARING: 1,
            Domain.RJA: 1,
            Domain.INTENTIONALITY: 1,
            Domain.IMITATION: 0,
            Domain.SOCIAL_ENGAGEMENT: 1,
        },
        unrated={Domain.REQUESTING: UnratedReason.MASKED},
        overall_level=2,
        has_profile=True,
        followup_offset_days=5,
    ),
    Scenario(
        code="MUL-0007",
        group=ParticipantGroup.G2,
        child_name="Nithya Balan",
        guardian_name="Geetha Balan",
        age_months=50,
        developmental_level=DevelopmentalLevel.MODERATE,
        motor_status=MotorStatus.INDEPENDENT,
        upper_limb=UpperLimbFunctionalStatus.FUNCTIONAL_BOTH_HANDS,
        hearing=HearingStatus.ADEQUATE,
        vision=VisionStatus.ADEQUATE,
        aac=AacUseAccess.NONE,
        communication_modes=["gestures", "vocalization"],
        flags=_flags(),
        note="Low-confidence prognosis: the wide-interval path",
        video_statuses=ALL_OK,
        baseline_ratings={
            Domain.REQUESTING: 1,
            Domain.SHARING: 1,
            Domain.RJA: 2,
            Domain.INTENTIONALITY: 2,
            Domain.IMITATION: 1,
            Domain.SOCIAL_ENGAGEMENT: 1,
        },
        overall_level=2,
        has_profile=True,
        has_prediction=True,
        prediction_confidence="low",
        followup_offset_days=160,
    ),
    Scenario(
        code="MUL-0008",
        group=ParticipantGroup.G3,
        child_name="Sanjana Iyer",
        guardian_name="Anitha Iyer",
        age_months=63,
        developmental_level=DevelopmentalLevel.MILD,
        motor_status=MotorStatus.INDEPENDENT,
        upper_limb=UpperLimbFunctionalStatus.FUNCTIONAL_BOTH_HANDS,
        hearing=HearingStatus.ADEQUATE,
        vision=VisionStatus.ADEQUATE,
        aac=AacUseAccess.NONE,
        communication_modes=["pointing", "showing_giving", "single_words"],
        flags=_flags(),
        note="Complete, with a report",
        video_statuses=ALL_OK,
        baseline_ratings={
            Domain.REQUESTING: 3,
            Domain.SHARING: 3,
            Domain.RJA: 2,
            Domain.INTENTIONALITY: 3,
            Domain.IMITATION: 2,
            Domain.SOCIAL_ENGAGEMENT: 3,
        },
        overall_level=4,
        has_profile=True,
        has_prediction=True,
        has_report=True,
        followup_offset_days=120,
    ),
    Scenario(
        code="MUL-0009",
        group=ParticipantGroup.G1,
        child_name="Vikram Nair",
        guardian_name="Shalini Nair",
        age_months=68,
        developmental_level=DevelopmentalLevel.SEVERE,
        motor_status=MotorStatus.MODERATE_SUPPORT,
        upper_limb=UpperLimbFunctionalStatus.LIMITED_FUNCTION,
        hearing=HearingStatus.ADEQUATE,
        vision=VisionStatus.PROFOUND_LOSS,
        aac=AacUseAccess.PROVIDED_NOT_USED,
        communication_modes=["body_movement", "vocalization"],
        flags=_flags(vision=False),
        note="Visual impairment: gaze-dependent domains masked",
        video_statuses=ALL_OK,
        baseline_ratings={
            Domain.REQUESTING: 1,
            Domain.INTENTIONALITY: 1,
            Domain.SOCIAL_ENGAGEMENT: 2,
        },
        unrated={
            Domain.SHARING: UnratedReason.MASKED,
            Domain.RJA: UnratedReason.MASKED,
            Domain.IMITATION: UnratedReason.MASKED,
        },
        overall_level=2,
        has_profile=True,
        followup_offset_days=210,
        guardian_index=1,
    ),
    Scenario(
        code="MUL-0010",
        group=ParticipantGroup.G2,
        child_name="Meera Ganesh",
        guardian_name="Kavitha Ganesh",
        age_months=59,
        developmental_level=DevelopmentalLevel.MODERATE,
        motor_status=MotorStatus.INDEPENDENT,
        upper_limb=UpperLimbFunctionalStatus.FUNCTIONAL_BOTH_HANDS,
        hearing=HearingStatus.ADEQUATE,
        vision=VisionStatus.ADEQUATE,
        aac=AacUseAccess.NONE,
        communication_modes=["gestures", "vocalization", "single_words"],
        flags=_flags(),
        note="Follow-up OVERDUE: the escalation path",
        video_statuses=ALL_OK,
        baseline_ratings={
            Domain.REQUESTING: 2,
            Domain.SHARING: 2,
            Domain.RJA: 1,
            Domain.INTENTIONALITY: 2,
            Domain.IMITATION: 2,
            Domain.SOCIAL_ENGAGEMENT: 2,
        },
        overall_level=3,
        has_profile=True,
        # Past the 30-day tolerance window in services.followups, so this is
        # genuinely overdue rather than merely late.
        followup_offset_days=-45,
    ),
    Scenario(
        code="MUL-0011",
        group=ParticipantGroup.G3,
        child_name="Aditya Menon",
        guardian_name="Rekha Menon",
        age_months=45,
        developmental_level=DevelopmentalLevel.NOT_ASSESSED,
        motor_status=MotorStatus.NOT_ASSESSED,
        upper_limb=UpperLimbFunctionalStatus.NOT_ASSESSED,
        hearing=HearingStatus.NOT_ASSESSED,
        vision=VisionStatus.NOT_ASSESSED,
        aac=AacUseAccess.NOT_ASSESSED,
        communication_modes=["pre_intentional_behaviour"],
        flags=_flags(),
        note="Enrolled, no recordings yet: the empty state",
        video_statuses=[],
        followup_offset_days=None,
        guardian_index=2,
    ),
    Scenario(
        code="MUL-0012",
        group=ParticipantGroup.G1,
        child_name="Lakshmi Prasad",
        guardian_name="Sudha Prasad",
        age_months=70,
        developmental_level=DevelopmentalLevel.SEVERE,
        motor_status=MotorStatus.DEPENDENT,
        upper_limb=UpperLimbFunctionalStatus.NO_FUNCTIONAL_USE,
        hearing=HearingStatus.IMPAIRED_UNAIDED,
        vision=VisionStatus.ADEQUATE,
        aac=AacUseAccess.NONE,
        communication_modes=["pre_intentional_behaviour", "body_movement"],
        flags=_flags(pointing=False, reaching=False, upper_limb_restricted=True, hearing=False),
        note="Consent withdrawn, retention job scheduled",
        video_statuses=[VideoStatus.PROCESSED, VideoStatus.PROCESSED],
        baseline_ratings={Domain.INTENTIONALITY: 1, Domain.SOCIAL_ENGAGEMENT: 1},
        unrated={
            Domain.REQUESTING: UnratedReason.MASKED,
            Domain.SHARING: UnratedReason.MASKED,
            Domain.RJA: UnratedReason.MASKED,
            Domain.IMITATION: UnratedReason.MASKED,
        },
        withdrawn=True,
    ),
]

STAFF = [
    ("slp1@niepmd.example", "Dr. Anitha Rajan", Role.SLP),
    ("slp2@niepmd.example", "Dr. Vinod Sharma", Role.SLP),
    ("researcher@niepmd.example", "Dr. Priya Menon", Role.RESEARCHER),
    ("admin@niepmd.example", "S. Ramesh", Role.ADMIN),
]

PARENTS = [
    ("parent1@example.com", "Meena Krishnan"),
    ("parent2@example.com", "Lakshmi Raman"),
    ("parent3@example.com", "Revathi Suresh"),
]


def _phone(rng: Random) -> str:
    """Return a synthetic Indian mobile number.

    Uses the 999-prefixed range, which is not allocated to subscribers, so a
    demo record cannot dial a real person.

    Args:
        rng: seeded generator.

    Returns:
        A phone number string.
    """
    return f"+91 999{rng.randint(1000000, 9999999)}"


async def _existing_row_count(session: AsyncSession) -> int:
    """Count participants already present.

    Args:
        session: an open session.

    Returns:
        The number of participant rows.
    """
    result = await session.execute(sa.select(sa.func.count()).select_from(Participant))
    return int(result.scalar_one())


async def _reset(session: AsyncSession) -> None:
    """Delete every row this script creates.

    Deletes in reverse dependency order rather than truncating, so it works the
    same on SQLite and needs no elevated privilege on a hosted database.

    Args:
        session: an open session.
    """
    for table in reversed(Base.metadata.sorted_tables):
        await session.execute(sa.delete(table))


def _qc_dimensions(passed: bool) -> list[dict[str, object]]:
    """Build a QC payload.

    Every declared dimension appears, including the ones that passed. A missing
    dimension reads as "not checked", which looks the same as "fine" and is not.

    Args:
        passed: whether the video passed overall.

    Returns:
        One entry per QC dimension.
    """
    from lumasense_shared.generated.constants import QcDimension

    outcomes: list[dict[str, object]] = []
    for index, dimension in enumerate(QcDimension):
        failing = not passed and index in {5, 10}
        outcomes.append(
            {
                "dimension": str(dimension),
                "outcome": str(QcOutcome.FAIL if failing else QcOutcome.PASS),
                "measured_value": None,
                "detail": None,
            }
        )
    return outcomes


def _build_users(hasher: PasswordHasher) -> tuple[list[User], list[User]]:
    """Create the staff and parent accounts.

    Args:
        hasher: the Argon2 hasher.

    Returns:
        A ``(staff, parents)`` pair.
    """
    digest = hasher.hash(DEMO_PASSWORD)
    staff = [
        User(email=email, name=name, role=role, password_hash=digest, active=True)
        for email, name, role in STAFF
    ]
    parents = [
        User(email=email, name=name, role=Role.PARENT, password_hash=digest, active=True)
        for email, name in PARENTS
    ]
    return staff, parents


def _build_baseline(scenario: Scenario, slp: User) -> ClinicalBaseline:
    """Create the clinical baseline for one participant.

    Args:
        scenario: the demo scenario.
        slp: the assessing clinician.

    Returns:
        The baseline, unattached.
    """
    return ClinicalBaseline(
        age_months=scenario.age_months,
        diagnosis_group=scenario.group,
        developmental_level=scenario.developmental_level,
        motor_status=scenario.motor_status,
        upper_limb_functional_status=scenario.upper_limb,
        hearing_status=scenario.hearing,
        vision_status=scenario.vision,
        current_communication_mode=scenario.communication_modes,
        aac_use_access=scenario.aac,
        assessed_by=slp,
        assessed_at=NOW - timedelta(days=180),
        **scenario.flags,
    )


def _build_session(scenario: Scenario, slp: User, rng: Random) -> RecordingSession | None:
    """Create the baseline recording session and its videos.

    Args:
        scenario: the demo scenario.
        slp: the clinician who logged the session.
        rng: seeded generator.

    Returns:
        The session, or ``None`` when the scenario has no recordings.
    """
    if not scenario.video_statuses:
        return None

    session_date = TODAY - timedelta(days=175)
    recording = RecordingSession(
        timepoint=Timepoint.BASELINE,
        session_date=session_date,
        uploaded_via=UploadedVia.MOBILE if rng.random() < 0.7 else UploadedVia.WEB,
        notes=None,
        created_by=slp,
    )

    for index, status in enumerate(scenario.video_statuses):
        failed = status is VideoStatus.QC_FAILED
        analysed = status in {VideoStatus.PROCESSED, VideoStatus.QC_FAILED}
        video = Video(
            activity=ACTIVITIES[index % len(ACTIVITIES)],
            status=status,
            rerecord_requested=failed,
            rerecord_reason="Child not visible for most of the activity" if failed else None,
            object_key=f"videos/{scenario.code}/baseline/{ACTIVITIES[index % 5]}.mp4",
            checksum_sha256=f"{rng.getrandbits(256):064x}",
            size_bytes=rng.randint(18_000_000, 90_000_000),
            duration_s=round(rng.uniform(95.0, 190.0), 1),
            resolution="1280x720",
            fps=30.0,
            uploaded_at=NOW - timedelta(days=175, hours=index),
        )

        if analysed:
            video.qc_result = QcResult(
                overall_pass=not failed,
                dimensions=_qc_dimensions(passed=not failed),
                failure_reasons=["child_not_detected", "poor_lighting"] if failed else [],
                parent_hints=(
                    [
                        "Record in a brighter room, with light in front of the child.",
                        "Keep the child's face and hands inside the frame throughout.",
                    ]
                    if failed
                    else []
                ),
                mode=AnalysisMode.MOCK,
                analysed_at=NOW - timedelta(days=174, hours=index),
            )
            video.features = [
                FeatureVectorFactory.build(scenario, rng, video.activity),
            ]

        video.jobs = [
            AnalysisJob(
                stage=JobStage.QC,
                status=JobStatus.SUCCEEDED if analysed else JobStatus.RUNNING,
                queued_at=NOW - timedelta(days=175, hours=index),
                started_at=NOW - timedelta(days=175, hours=index) + timedelta(minutes=1),
                finished_at=(NOW - timedelta(days=174, hours=index) if analysed else None),
                attempts=1,
            )
        ]
        recording.videos.append(video)

    return recording


class FeatureVectorFactory:
    """Builds synthetic feature vectors that honour capability masking."""

    @staticmethod
    def build(scenario: Scenario, rng: Random, activity: Activity) -> FeatureVector:
        """Create one feature vector.

        Masked feature keys are **omitted**, not zeroed. A zero would enter the
        model as evidence that a behaviour was absent, which is precisely the
        error the capability flags exist to prevent.

        Args:
            scenario: the demo scenario, for its capability flags.
            rng: seeded generator.
            activity: the activity the features came from.

        Returns:
            The feature vector, unattached.
        """
        del activity
        raw = {key: round(rng.uniform(0.0, 1.0), 4) for key in sorted(MASKABLE_FEATURE_KEYS)}
        masked = apply_masking(raw, CapabilityProfile.from_mapping(scenario.flags))
        withheld = sorted(masked.masked_keys)
        values = {key: value for key, value in masked.values.items() if value is not None}
        return FeatureVector(
            feature_set_version=FEATURE_SET_VERSION,
            values=values,
            masked_feature_keys=withheld,
            mode=AnalysisMode.MOCK,
            computed_at=NOW - timedelta(days=174),
        )


def _build_ratings(scenario: Scenario, slp: User) -> list[DomainRatingRecord]:
    """Create the SLP's baseline domain ratings.

    Args:
        scenario: the demo scenario.
        slp: the rating clinician.

    Returns:
        One record per domain the scenario covers.
    """
    records: list[DomainRatingRecord] = []
    for domain in Domain:
        if domain in scenario.baseline_ratings:
            records.append(
                DomainRatingRecord(
                    timepoint=Timepoint.BASELINE,
                    domain=domain,
                    rating=scenario.baseline_ratings[domain],
                    unrated_reason=None,
                    source=RatingSource.SLP,
                    rated_by=slp,
                    rated_at=NOW - timedelta(days=170),
                )
            )
        elif domain in scenario.unrated:
            records.append(
                DomainRatingRecord(
                    timepoint=Timepoint.BASELINE,
                    domain=domain,
                    rating=None,
                    unrated_reason=scenario.unrated[domain],
                    source=RatingSource.SLP,
                    rated_by=slp,
                    rated_at=NOW - timedelta(days=170),
                )
            )
    return records


def _build_profile(scenario: Scenario, rng: Random) -> ProfileResult:
    """Create a LumaSense Profile result.

    Args:
        scenario: the demo scenario.
        rng: seeded generator.

    Returns:
        The profile result with one row per domain.
    """
    profile = ProfileResult(
        overall_level=scenario.overall_level,
        overall_confidence=round(rng.uniform(0.62, 0.86), 3),
        overall_lower=max(1, (scenario.overall_level or 3) - 1),
        overall_upper=min(5, (scenario.overall_level or 3) + 1),
        capability_flags=scenario.flags,
        model_version=PROFILE_MODEL_VERSION,
        mode=AnalysisMode.MOCK,
        disclaimer=DISCLAIMER,
    )

    for domain in Domain:
        if domain in scenario.unrated:
            reason = scenario.unrated[domain]
            masked_by = (
                [flag for flag, ok in scenario.flags.items() if _masks(flag, ok)]
                if reason is UnratedReason.MASKED
                else []
            )
            profile.domains.append(
                ProfileDomainResult(
                    domain=domain,
                    rating=None,
                    confidence=None,
                    unrated_reason=reason,
                    masked_by=masked_by,
                    masked_feature_keys=[],
                    explanation=[],
                )
            )
            continue

        rating = scenario.baseline_ratings.get(domain)
        if rating is None:
            continue
        profile.domains.append(
            ProfileDomainResult(
                domain=domain,
                rating=rating,
                confidence=round(rng.uniform(0.55, 0.92), 3),
                unrated_reason=None,
                masked_by=[],
                masked_feature_keys=[],
                explanation=[
                    {
                        "feature_key": "gesture_rate_per_min",
                        "plain_language": "Frequent communicative gestures during play",
                        "direction": "increases",
                        "magnitude": round(rng.uniform(0.2, 0.6), 3),
                    }
                ],
            )
        )
    return profile


def _masks(flag: str, value: bool) -> bool:
    """Whether a flag setting causes masking.

    ``upper_limb_restricted`` has inverted polarity: it masks when **true**,
    where every other flag masks when false. ``uses_aac`` never masks — it is
    context for interpretation only.

    Args:
        flag: the capability-flag key.
        value: its setting.

    Returns:
        True if this setting masks behaviours.
    """
    if flag == "uses_aac":
        return False
    if flag == "upper_limb_restricted":
        return value
    return not value


def _build_prediction(scenario: Scenario, rng: Random) -> PredictionResult:
    """Create a LumaSense Predict result.

    Args:
        scenario: the demo scenario.
        rng: seeded generator.

    Returns:
        The prediction with one row per domain.
    """
    low = scenario.prediction_confidence == "low"
    centre = rng.uniform(0.35, 0.65)
    spread = 0.34 if low else 0.12

    prediction = PredictionResult(
        horizon=PredictionHorizon.M6,
        p_improve_overall=round(centre, 3),
        overall_lower=round(max(0.0, centre - spread), 3),
        overall_upper=round(min(1.0, centre + spread), 3),
        model_version=PREDICT_MODEL_VERSION,
        mode=AnalysisMode.MOCK,
        disclaimer=DISCLAIMER,
    )

    for domain in Domain:
        if domain in scenario.unrated and scenario.unrated[domain] is UnratedReason.MASKED:
            prediction.domains.append(
                PredictionDomainResult(
                    domain=domain,
                    probability=None,
                    lower=None,
                    upper=None,
                    masked_by=[flag for flag, ok in scenario.flags.items() if _masks(flag, ok)],
                    at_ceiling=False,
                )
            )
            continue

        rating = scenario.baseline_ratings.get(domain)
        at_ceiling = rating == 3
        point = None if at_ceiling else round(rng.uniform(0.3, 0.75), 3)
        prediction.domains.append(
            PredictionDomainResult(
                domain=domain,
                probability=point,
                lower=None if point is None else round(max(0.0, point - spread), 3),
                upper=None if point is None else round(min(1.0, point + spread), 3),
                masked_by=[],
                at_ceiling=at_ceiling,
            )
        )
    return prediction


async def seed(session: AsyncSession) -> dict[str, int]:
    """Populate the database with the demo dataset.

    Args:
        session: an open session inside a transaction.

    Returns:
        Row counts by entity, for the run summary.
    """
    # Reproducibility is the point: two runs must produce identical demo data.
    # Nothing here is a secret — the one value that must be unguessable, the
    # password hash, comes from Argon2 with its own CSPRNG salt.
    rng = Random(SEED)  # noqa: S311
    hasher = PasswordHasher()
    staff, parents = _build_users(hasher)
    session.add_all([*staff, *parents])

    slp_a, slp_b, _researcher, admin = staff
    counts = {"users": len(staff) + len(parents), "participants": 0, "videos": 0}

    for index, scenario in enumerate(SCENARIOS):
        slp = slp_a if index % 2 == 0 else slp_b
        enrolled = TODAY - timedelta(days=185)

        participant = Participant(
            participant_code=scenario.code,
            group=scenario.group,
            status=ParticipantStatus.WITHDRAWN if scenario.withdrawn else ParticipantStatus.ACTIVE,
            dob_month_year=f"{2020 - scenario.age_months // 24:04d}-{(index % 12) + 1:02d}",
            enrolled_on=enrolled,
            withdrawn_at=NOW - timedelta(days=20) if scenario.withdrawn else None,
        )

        participant.identity = IdentityVault(
            child_name=scenario.child_name,
            guardian_name=scenario.guardian_name,
            guardian_phone=_phone(rng),
            guardian_email=None,
            date_of_birth=f"{2020 - scenario.age_months // 24:04d}-0{(index % 9) + 1}-14",
            address="NIEPMD catchment, Chennai, Tamil Nadu",
        )

        participant.baseline = _build_baseline(scenario, slp)

        participant.consents = [
            Consent(
                consent_version=CONSENT_VERSION,
                given_by=scenario.guardian_name,
                given_at=NOW - timedelta(days=186),
                withdrawn_at=NOW - timedelta(days=20) if scenario.withdrawn else None,
                withdrawal_reason=(
                    "Family relocated out of the catchment area" if scenario.withdrawn else None
                ),
            )
        ]

        recording = _build_session(scenario, slp, rng)
        if recording is not None:
            participant.sessions = [recording]
            counts["videos"] += len(recording.videos)

        participant.domain_ratings = _build_ratings(scenario, slp)

        if scenario.overall_level is not None:
            participant.overall_levels = [
                OverallLevelRecord(
                    timepoint=Timepoint.BASELINE,
                    level=scenario.overall_level,
                    source=RatingSource.SLP,
                    rated_by=slp,
                    rated_at=NOW - timedelta(days=170),
                    rationale=None,
                )
            ]

        if scenario.followup_offset_days is not None:
            participant.follow_ups = [
                FollowUp(
                    timepoint=Timepoint.M6,
                    due_on=TODAY + timedelta(days=scenario.followup_offset_days),
                    completed_at=None,
                    notified_at=(
                        NOW - timedelta(days=3) if scenario.followup_offset_days < 14 else None
                    ),
                )
            ]

        session.add(participant)
        await session.flush()

        if scenario.has_profile:
            profile = _build_profile(scenario, rng)
            profile.participant_id = participant.id
            if recording is not None:
                profile.session_id = recording.id
            session.add(profile)

        if scenario.has_prediction:
            prediction = _build_prediction(scenario, rng)
            prediction.participant_id = participant.id
            session.add(prediction)

        if scenario.has_report:
            session.add(
                Report(
                    participant_id=participant.id,
                    generated_by=slp,
                    object_key=f"reports/{scenario.code}/baseline-en.pdf",
                    locale="en",
                    content_digest=f"{rng.getrandbits(256):064x}",
                )
            )

        if scenario.withdrawn:
            session.add(
                RetentionJob(
                    participant_id=participant.id,
                    scheduled_purge_at=NOW + timedelta(days=get_settings().retention_days - 20),
                    executed_at=None,
                    note="Scheduled automatically on consent withdrawal",
                )
            )

        if scenario.guardian_index < len(parents):
            session.add(
                ParticipantGuardian(
                    user=parents[scenario.guardian_index],
                    participant=participant,
                    relationship_to_child="mother",
                )
            )

        counts["participants"] += 1

    # A handful of notifications and audit entries, so the header badge and the
    # admin screens have something real to render.
    session.add_all(
        [
            Notification(
                user=slp_a,
                type=NotificationType.FOLLOWUP_DUE,
                payload={"participant_code": "MUL-0006", "timepoint": "m6"},
            ),
            Notification(
                user=slp_a,
                type=NotificationType.RERECORD,
                payload={"participant_code": "MUL-0003", "activity": "a2"},
            ),
            Notification(
                user=slp_b,
                type=NotificationType.REPORT_READY,
                payload={"participant_code": "MUL-0004"},
            ),
            Notification(
                user=slp_b,
                type=NotificationType.UPLOAD_RECEIVED,
                payload={"participant_code": "MUL-0005"},
                read_at=NOW - timedelta(hours=6),
            ),
        ]
    )

    session.add_all(
        [
            AuditLogEntry(
                user=admin,
                user_email=admin.email,
                action=AuditAction.LOGIN,
                entity_type="session",
                entity_id=None,
                ip="10.0.0.11",
                detail={"result": "success"},
            ),
            AuditLogEntry(
                user=admin,
                user_email=admin.email,
                action=AuditAction.IDENTITY_READ,
                entity_type="participant",
                entity_id="MUL-0001",
                ip="10.0.0.11",
                # Context, never the identifiers themselves.
                detail={"reason": "follow-up scheduling"},
            ),
            AuditLogEntry(
                user=slp_a,
                user_email=slp_a.email,
                action=AuditAction.RATING_CREATE,
                entity_type="participant",
                entity_id="MUL-0007",
                ip="10.0.0.24",
                detail={"timepoint": "baseline", "domains": 6},
            ),
        ]
    )

    return counts


async def main(reset: bool) -> int:
    """Run the seed.

    Args:
        reset: delete existing rows first.

    Returns:
        A process exit code.
    """
    settings = get_settings()
    if settings.identity_vault_key is None:
        sys.stderr.write(
            "LUMASENSE_IDENTITY_VAULT_KEY is not set. The identity vault is "
            "encrypted at the application layer and cannot be written without "
            "it.\n\nGenerate one:\n"
            '  python -c "from lumasense_api.db.crypto import generate_key; '
            'print(generate_key())"\n'
        )
        return 2

    try:
        async with session_scope() as session:
            try:
                existing = await _existing_row_count(session)
            except (ProgrammingError, OperationalError):
                sys.stderr.write(
                    "The schema is not there yet. Apply the migrations first:\n"
                    "  alembic -c backend/alembic.ini upgrade head\n"
                )
                return 3
            if existing and not reset:
                sys.stderr.write(
                    f"Refusing to seed: {existing} participants already present. "
                    "Re-run with --reset to replace them.\n"
                )
                return 1
            if reset:
                await _reset(session)
            counts = await seed(session)
    finally:
        await dispose_engine()

    sys.stdout.write(
        "Seeded the demo dataset (synthetic).\n"
        f"  users        {counts['users']:3d}\n"
        f"  participants {counts['participants']:3d}  across G1-G3\n"
        f"  videos       {counts['videos']:3d}\n\n"
        f"Sign in with any account and the password: {DEMO_PASSWORD}\n"
    )
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed the LumaSense demo dataset.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="delete existing rows before seeding",
    )
    raise SystemExit(asyncio.run(main(parser.parse_args().reset)))
