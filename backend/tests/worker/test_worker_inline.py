"""The analysis chain run without a broker.

The point of these is not that a thread starts. It is that the chain produces
the *same* clinical outcome as the Celery path — because the stages are the
same functions, and the queue only decides where they run.

The chain is driven directly rather than through the thread, so a failure is a
readable assertion rather than a log line from a thread that already exited.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from lumasense_api.db.models import ProfileResult
from lumasense_shared.generated.constants import DOMAIN_ORDER, JobStage, JobStatus
from lumasense_worker.inline import _STEPS, InlineJobQueue
from tests.worker.factories import make_participant, make_session, make_video
from tests.worker.test_worker_profile import _analyse

pytestmark = pytest.mark.laptop_safe


def test_the_queue_covers_every_stage_in_the_chain() -> None:
    """A stage with no mapping would be skipped silently.

    The chain would still report success, having quietly not run one of its
    four parts — which is the failure mode worth a test of its own.
    """
    assert set(_STEPS) == {
        JobStage.QC,
        JobStage.DETECT,
        JobStage.PROFILE,
        JobStage.REPORT_REFRESH,
    }


def test_it_reports_itself_as_inline() -> None:
    """The mode is written onto results and shown on the health endpoint.

    An operator has to be able to tell which queue produced a profile.
    """
    assert InlineJobQueue().mode == "inline"


def test_enqueueing_returns_one_task_id_per_stage(monkeypatch: pytest.MonkeyPatch) -> None:
    """The API writes these onto the job rows.

    Without one per stage, a running stage cannot find its own row and the
    chain's progress is invisible.

    The chain itself is stubbed out. Letting it start would reach for the
    process-wide database from a thread, which is neither what this asserts nor
    something a unit test should do.
    """
    queue = InlineJobQueue()
    monkeypatch.setattr(queue, "_run_chain", lambda *_args: None)

    accepted = queue.enqueue_analysis(uuid.UUID("00000000-0000-0000-0000-0000000000aa"))

    assert len(accepted.task_ids) == len(accepted.stages) == 4
    assert len(set(accepted.task_ids)) == 4, "task ids must be distinct"
    assert accepted.correlation_id not in accepted.task_ids


def test_the_chain_produces_a_real_profile_without_a_broker(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The whole point: genuine analysis on one machine.

    Mock-mode features, scored by the real ML models. No Redis, no Celery, no
    GPU — and a profile a clinician could read at the end of it.
    """
    from lumasense_worker.steps import profiling

    participant = make_participant(db)
    recording_session = make_session(db, participant)
    _analyse(db, recording_session, monkeypatch)

    outcome = profiling.run_profile(db, recording_session.videos[0].id)

    assert outcome.status is JobStatus.SUCCEEDED
    assert outcome.payload["profiled"] is True

    stored = db.scalars(select(ProfileResult)).one()
    assert len(stored.domains) == len(DOMAIN_ORDER)
    assert stored.disclaimer, "the verbatim disclaimer travels with the result"


def test_a_masked_child_is_still_protected_without_a_broker(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Changing where the stages run must not change what they refuse to do.

    This is the assertion that matters most about the inline path: the
    safeguard is a property of the stages, not of Celery, and moving the work
    into a thread leaves it intact.
    """
    from lumasense_worker.steps import profiling

    participant = make_participant(
        db,
        pointing_possible=False,
        reaching_possible=False,
        upper_limb_restricted=True,
    )
    recording_session = make_session(db, participant)
    _analyse(db, recording_session, monkeypatch)

    profiling.run_profile(db, recording_session.videos[0].id)

    stored = db.scalars(select(ProfileResult)).one()
    withheld = {row.domain: row.masked_feature_keys for row in stored.domains}
    assert any(withheld.values()), "no behaviour was withheld, so this proves nothing"

    for row in stored.domains:
        assert (row.rating is None) != (row.unrated_reason is None)


def test_a_recording_that_failed_quality_control_is_not_profiled(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each stage decides for itself whether to run, on either queue.

    Without that, footage a family has been asked to replace would still be
    profiled — the exact thing the re-record request exists to prevent.
    """
    from lumasense_worker.steps import detect as detect_step
    from lumasense_worker.steps import qc as qc_step
    from tests.worker.test_worker_steps import _features, _report, _StubProvider, _use

    participant = make_participant(db)
    recording_session = make_session(db, participant)
    video = make_video(db, recording_session)

    _use(monkeypatch, qc_step, _StubProvider(_report("qc_failed_lighting")))
    qc_step.run_quality_control(db, video.id)

    _use(monkeypatch, detect_step, _StubProvider(_report("typical"), _features()))
    outcome = detect_step.run_detection(db, video.id)

    assert outcome.status is JobStatus.CANCELLED
