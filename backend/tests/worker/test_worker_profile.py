"""Profiling a session: when it happens, and what it refuses to state.

The two rules under test are the ones that stop a profile being produced from
evidence that cannot support it — waiting for the whole session, and refusing
rather than thinning out. Both are easy to regress into something that looks
more responsive and is quietly worse.
"""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from lumasense_api.db.models import ProfileResult, RecordingSession
from lumasense_shared.generated.constants import (
    DOMAIN_ORDER,
    Activity,
    Domain,
    JobStatus,
    UnratedReason,
    VideoStatus,
)
from lumasense_worker.steps import detect as detect_step
from lumasense_worker.steps import profiling as profile_step
from lumasense_worker.steps import qc as qc_step
from tests.worker.factories import make_participant, make_session, make_video
from tests.worker.test_worker_steps import _features, _report, _StubProvider, _use

pytestmark = pytest.mark.laptop_safe

#: Enough activities to satisfy the model's minimum. One usable recording cannot
#: support a six-domain profile, and the model says so rather than trying.
ANALYSED_ACTIVITIES = (Activity.A1, Activity.A2, Activity.A3)


def _analyse(
    db: Session,
    recording_session: RecordingSession,
    monkeypatch: pytest.MonkeyPatch,
    activities: tuple[Activity, ...] = ANALYSED_ACTIVITIES,
) -> None:
    """Take several recordings all the way through quality control and detection.

    Args:
        db: the session.
        recording_session: the session to fill.
        monkeypatch: the patcher.
        activities: which activities to record and analyse.
    """
    for activity in activities:
        video = make_video(db, recording_session, activity=activity)
        _use(monkeypatch, qc_step, _StubProvider(_report("typical", activity)))
        qc_step.run_quality_control(db, video.id)
        _use(
            monkeypatch,
            detect_step,
            _StubProvider(_report("typical", activity), _features(activity)),
        )
        detect_step.run_detection(db, video.id)


def test_profiling_waits_for_the_rest_of_the_session(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A profile is not produced while other activities are still processing.

    Profiling after the first recording would report the untouched domains as
    unsupported by evidence — true at that instant, wrong minutes later, and
    visible to a clinician in between.
    """
    participant = make_participant(db)
    recording_session = make_session(db, participant)
    _analyse(db, recording_session, monkeypatch, (Activity.A1, Activity.A2))
    # A third recording arrived and has not been analysed yet.
    make_video(db, recording_session, activity=Activity.A3)

    outcome = profile_step.run_profile(db, recording_session.videos[0].id)

    assert outcome.status is JobStatus.CANCELLED
    assert outcome.detail == "waiting_for_other_activities"
    assert db.scalars(select(ProfileResult)).all() == []


def test_a_reserved_slot_nobody_filled_does_not_block_profiling(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An abandoned upload must not hold a session open forever.

    ``create_upload`` writes the row with status UPLOADED before a single byte
    arrives, so a family who opened an activity and walked away leaves a slot
    that looks identical to one still being processed. Counting it as in flight
    means the profile waits for a recording that will never come, and the
    session is never profiled at all.
    """
    participant = make_participant(db)
    recording_session = make_session(db, participant)
    _analyse(db, recording_session, monkeypatch)
    # Reserved and abandoned: a key, no bytes.
    make_video(db, recording_session, activity=Activity.A3, uploaded=False)

    outcome = profile_step.run_profile(db, recording_session.videos[0].id)

    assert outcome.status is not JobStatus.CANCELLED, outcome.detail
    assert db.scalars(select(ProfileResult)).all() != []


def test_a_complete_session_is_profiled(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Once every recording is terminal, the session is profiled."""
    participant = make_participant(db)
    recording_session = make_session(db, participant)
    _analyse(db, recording_session, monkeypatch)

    outcome = profile_step.run_profile(db, recording_session.videos[0].id)

    assert outcome.status is JobStatus.SUCCEEDED
    assert outcome.payload["profiled"] is True
    stored = db.scalars(select(ProfileResult)).one()
    # All six domains, always. A profile missing a domain is not a shorter
    # profile — it is one a clinician cannot interpret.
    assert len(stored.domains) == len(DOMAIN_ORDER)
    assert stored.disclaimer, "the verbatim disclaimer travels with the result"


def test_a_recording_that_failed_quality_control_does_not_block_the_session(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed activity is terminal: it means less evidence, not no profile.

    If it blocked, a family who never re-records would leave the session
    unprofiled forever with nothing on screen explaining why.
    """
    participant = make_participant(db)
    recording_session = make_session(db, participant)
    _analyse(db, recording_session, monkeypatch)

    failed = make_video(db, recording_session, activity=Activity.A4)
    _use(monkeypatch, qc_step, _StubProvider(_report("qc_failed_lighting", Activity.A4)))
    qc_step.run_quality_control(db, failed.id)
    assert failed.status is VideoStatus.QC_FAILED

    outcome = profile_step.run_profile(db, recording_session.videos[0].id)

    assert outcome.status is JobStatus.SUCCEEDED
    assert outcome.payload["profiled"] is True


def test_masking_is_recorded_on_the_row_a_clinician_reads(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A child who cannot point has those features withheld, not scored zero.

    Masking is applied per behaviour, not per domain (build spec 2.6). A domain
    keeps its rating when other evidence remains — a child who cannot reach may
    still request vocally — but the withheld behaviours are recorded against the
    domain, so the rating is never read as though it covered them.

    Whole-domain masking is reserved for a domain with no scoreable evidence at
    all, which no combination of flags reaches with the current feature set.
    """
    participant = make_participant(
        db,
        pointing_possible=False,
        reaching_possible=False,
        upper_limb_restricted=True,
    )
    recording_session = make_session(db, participant)
    _analyse(db, recording_session, monkeypatch)

    profile_step.run_profile(db, recording_session.videos[0].id)

    stored = db.scalars(select(ProfileResult)).one()
    withheld = {row.domain: row.masked_feature_keys for row in stored.domains}
    assert any(withheld.values()), "the fixture masked nothing, so this proves nothing"

    # Requesting is measured largely through reaching and pointing, so a child
    # who can do neither must have behaviours withheld from it.
    assert withheld[Domain.REQUESTING], "requesting recorded no withheld behaviour"

    # And the snapshot of the flags this was computed against travels with the
    # result, so a baseline revised later cannot change what it meant.
    assert stored.capability_flags["pointing_possible"] is False


def test_an_unrated_domain_carries_no_number(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Whatever the reason a domain is unrated, nothing can read a score off it.

    The database enforces the exclusive-or; this checks the worker writes rows
    that satisfy it, including the confidence, which is the field most likely to
    be filled in by accident.
    """
    participant = make_participant(db, pointing_possible=False)
    recording_session = make_session(db, participant)
    _analyse(db, recording_session, monkeypatch)

    profile_step.run_profile(db, recording_session.videos[0].id)

    stored = db.scalars(select(ProfileResult)).one()
    unrated = [row for row in stored.domains if row.unrated_reason is not None]
    assert unrated, "no domain was unrated, so this proves nothing"
    for row in unrated:
        assert row.rating is None
        assert row.confidence is None
        assert row.unrated_reason in {
            UnratedReason.MASKED,
            UnratedReason.INSUFFICIENT_EVIDENCE,
        }


def test_every_domain_is_rated_or_carries_a_reason(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """There is no third state. A blank cell would be unreadable."""
    participant = make_participant(db, pointing_possible=False)
    recording_session = make_session(db, participant)
    _analyse(db, recording_session, monkeypatch)

    profile_step.run_profile(db, recording_session.videos[0].id)

    stored = db.scalars(select(ProfileResult)).one()
    for row in stored.domains:
        assert (row.rating is None) != (
            row.unrated_reason is None
        ), f"{row.domain} is neither rated nor explained"


def test_re_profiling_supersedes_the_previous_result(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One current profile per session.

    Two answers to the same question with nothing to say which is current is
    worse than one answer that is out of date.
    """
    participant = make_participant(db)
    recording_session = make_session(db, participant)
    _analyse(db, recording_session, monkeypatch)

    profile_step.run_profile(db, recording_session.videos[0].id)
    profile_step.run_profile(db, recording_session.videos[0].id)

    assert len(db.scalars(select(ProfileResult)).all()) == 1


def test_a_session_with_too_little_evidence_is_not_profiled(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Refusing is the correct output, not an error.

    A profile built from one recording renders identically to one built from
    five, and nothing on the screen tells a clinician the difference.
    """
    participant = make_participant(db)
    recording_session = make_session(db, participant)
    _analyse(db, recording_session, monkeypatch, (Activity.A1,))

    outcome = profile_step.run_profile(db, recording_session.videos[0].id)

    assert outcome.status is JobStatus.SUCCEEDED
    assert outcome.payload["profiled"] is False
    assert db.scalars(select(ProfileResult)).all() == []
