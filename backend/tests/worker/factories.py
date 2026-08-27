"""Builders for worker tests.

Separate from ``conftest.py`` so that mypy can check them. Two ``conftest.py``
files in one monorepo resolve to the same module name (``tests.conftest``), and
mypy refuses to check either; a distinctly-named module has no such problem, and
the builders are where the type errors would actually be.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from lumasense_api.db.models import (
    ClinicalBaseline,
    Participant,
    ParticipantGuardian,
    RecordingSession,
    User,
    Video,
)
from lumasense_api.storage import get_storage
from lumasense_shared.generated.constants import (
    AacUseAccess,
    Activity,
    DevelopmentalLevel,
    HearingStatus,
    MotorStatus,
    ParticipantGroup,
    ParticipantStatus,
    Role,
    Timepoint,
    UploadedVia,
    UpperLimbFunctionalStatus,
    VideoStatus,
    VisionStatus,
)


def make_participant(
    db: Session,
    *,
    code: str = "MUL-0001",
    pointing_possible: bool = True,
    reaching_possible: bool = True,
    upper_limb_restricted: bool = False,
    vision_adequate: bool = True,
    hearing_adequate: bool = True,
    uses_aac: bool = False,
) -> Participant:
    """Create a participant with a complete clinical baseline.

    Args:
        db: the session.
        code: the participant code.
        pointing_possible: capability flag.
        reaching_possible: capability flag.
        upper_limb_restricted: capability flag, inverted polarity.
        vision_adequate: capability flag.
        hearing_adequate: capability flag.
        uses_aac: context flag, never masks.

    Returns:
        The participant, flushed so its id is available.
    """
    participant = Participant(
        participant_code=code,
        group=ParticipantGroup.G1,
        status=ParticipantStatus.ACTIVE,
        dob_month_year="2019-04",
        enrolled_on=date(2026, 1, 15),
    )
    db.add(participant)
    db.flush()

    db.add(
        ClinicalBaseline(
            participant_id=participant.id,
            age_months=60,
            diagnosis_group=ParticipantGroup.G1,
            developmental_level=DevelopmentalLevel.MODERATE,
            motor_status=MotorStatus.MODERATE_SUPPORT,
            upper_limb_functional_status=UpperLimbFunctionalStatus.FUNCTIONAL_ONE_HAND,
            hearing_status=HearingStatus.ADEQUATE,
            vision_status=VisionStatus.ADEQUATE,
            current_communication_mode=["eye_gaze", "vocalization"],
            aac_use_access=AacUseAccess.NONE,
            pointing_possible=pointing_possible,
            reaching_possible=reaching_possible,
            upper_limb_restricted=upper_limb_restricted,
            vision_adequate=vision_adequate,
            hearing_adequate=hearing_adequate,
            uses_aac=uses_aac,
            assessed_at=datetime(2026, 1, 20, tzinfo=UTC),
        )
    )
    db.flush()
    db.refresh(participant)
    return participant


def make_session(
    db: Session,
    participant: Participant,
    *,
    timepoint: Timepoint = Timepoint.BASELINE,
) -> RecordingSession:
    """Create a recording session.

    Args:
        db: the session.
        participant: whose session.
        timepoint: which timepoint.

    Returns:
        The recording session.
    """
    recording_session = RecordingSession(
        participant_id=participant.id,
        timepoint=timepoint,
        session_date=date(2026, 2, 1),
        uploaded_via=UploadedVia.MOBILE,
    )
    db.add(recording_session)
    db.flush()
    return recording_session


def make_video(
    db: Session,
    recording_session: RecordingSession,
    *,
    activity: Activity = Activity.A1,
    status: VideoStatus = VideoStatus.UPLOADED,
    uploaded: bool = True,
) -> Video:
    """Create a video, optionally with its object present in the store.

    Args:
        db: the session.
        recording_session: which session it belongs to.
        activity: which activity.
        status: the video's status.
        uploaded: whether bytes have arrived. True sets ``size_bytes`` and
            registers the object key with the mock store, as a completed upload
            would; False leaves the row as ``create_upload`` writes it — a
            reserved slot with a key and no recording behind it.

    Returns:
        The video.
    """
    video = Video(
        session_id=recording_session.id,
        activity=activity,
        status=status,
        object_key=f"videos/test/{uuid.uuid4()}.mp4",
        # The marker that separates a reserved slot from an arrived recording.
        # `status` cannot do it: create_upload writes UPLOADED before any bytes
        # exist, so a factory that left this None modelled every video as
        # reserved-but-empty and quietly hid the difference from every test.
        size_bytes=4_194_304 if uploaded else None,
        duration_s=90.0,
        resolution="1920x1080",
        fps=30.0,
    )
    db.add(video)
    db.flush()

    if uploaded:
        storage = get_storage()
        # MockStorage only. The real backend has no such method, and this is
        # what stands in for "the file finished uploading".
        storage.remember(video.object_key or "")  # type: ignore[attr-defined]
    return video


def make_guardian(db: Session, participant: Participant) -> User:
    """Attach a parent account to a participant.

    Args:
        db: the session.
        participant: the child.

    Returns:
        The guardian's user row.
    """
    user = User(
        email=f"parent-{uuid.uuid4().hex[:8]}@example.invalid",
        name="Test Guardian",
        role=Role.PARENT,
        # Never used to sign in: this fixture exists to be a notification
        # recipient, and no test authenticates as it.
        password_hash="argon2-placeholder",  # noqa: S106
    )
    db.add(user)
    db.flush()
    db.add(ParticipantGuardian(user_id=user.id, participant_id=participant.id))
    db.flush()
    return user
