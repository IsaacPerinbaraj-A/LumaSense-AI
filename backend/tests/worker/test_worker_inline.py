"""The analysis chain run without a broker.

Two things are under test. First, that the chain produces the *same* clinical
outcome as the Celery path — because the stages are the same functions, and the
queue only decides where they run. Second, *when* the thread starts, which is
the one thing this queue can get wrong that Celery cannot: with no broker
between the caller and the work, a chain released too early reads the caller's
rows before they are committed.

The clinical assertions drive the chain directly rather than through the
thread, so a failure is a readable assertion rather than a log line from a
thread that already exited.
"""

from __future__ import annotations

import threading
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from lumasense_api.db.models import ProfileResult
from lumasense_api.jobs.provider import QueueError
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


def test_enqueueing_returns_one_task_id_per_stage() -> None:
    """The API writes these onto the job rows.

    Without one per stage, a running stage cannot find its own row and the
    chain's progress is invisible.

    Nothing has to be stubbed: enqueueing prepares the chain and starts
    nothing, so this touches no database.
    """
    accepted = InlineJobQueue().enqueue_analysis(uuid.UUID("00000000-0000-0000-0000-0000000000aa"))

    assert len(accepted.task_ids) == len(accepted.stages) == 4
    assert len(set(accepted.task_ids)) == 4, "task ids must be distinct"
    assert accepted.correlation_id not in accepted.task_ids


def test_enqueueing_starts_no_thread_until_the_chain_is_dispatched(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The bug this queue was written around.

    The stages open their own database session. Started while the API's
    transaction is still open, they see a recording whose status has not
    changed and job rows that do not exist — so the thread must not run until
    the caller has committed and calls ``dispatch``.

    ``Thread.start`` is patched rather than timed: a thread that has not yet
    reached its target is indistinguishable from one that was never started,
    so a sleep-and-look test would prove nothing.
    """
    started: list[str] = []
    monkeypatch.setattr(threading.Thread, "start", lambda self: started.append(self.name))
    queue = InlineJobQueue()

    accepted = queue.enqueue_analysis(uuid.UUID("00000000-0000-0000-0000-0000000000bb"))

    assert started == [], "the chain ran before its caller had committed anything"

    queue.dispatch(accepted.correlation_id)

    assert len(started) == 1, "dispatch did not release the prepared chain"


def test_a_chain_that_is_never_dispatched_leaves_no_thread_running() -> None:
    """An accepted chain must not cost anything until it is released.

    Preparing the thread inside the caller's transaction is only safe if an
    abandoned chain — a request that fails after enqueueing — leaves nothing
    behind.
    """
    before = threading.active_count()
    queue = InlineJobQueue()

    accepted = queue.enqueue_analysis(uuid.UUID("00000000-0000-0000-0000-0000000000cc"))
    queue.cancel(accepted.correlation_id)

    assert threading.active_count() == before


def test_dispatching_a_chain_that_was_never_enqueued_is_an_error() -> None:
    """Silence here would leave a recording stuck at `processing`.

    Nobody would be running it, and nothing would say so.
    """
    queue = InlineJobQueue()

    with pytest.raises(QueueError):
        queue.dispatch("00000000-0000-0000-0000-00000000dead")


def test_a_chain_cannot_be_dispatched_twice(monkeypatch: pytest.MonkeyPatch) -> None:
    """Two dispatches would mean two threads analysing one recording.

    They would claim the same job rows and write over each other's results.
    """
    monkeypatch.setattr(threading.Thread, "start", lambda self: None)
    queue = InlineJobQueue()
    accepted = queue.enqueue_analysis(uuid.UUID("00000000-0000-0000-0000-0000000000dd"))
    queue.dispatch(accepted.correlation_id)

    with pytest.raises(QueueError):
        queue.dispatch(accepted.correlation_id)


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
