"""What the four stages do, and — more importantly — what they refuse to do.

These tests are about the worker's decisions, not the pipeline's measurements, so
the analysis provider is stubbed with reports the mock pipeline genuinely
produced. That keeps the fixtures honest while making the outcome deterministic:
a test that depended on which scenario a random video id happened to resolve to
would pass or fail for reasons unrelated to the code under test.
"""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from lumasense_api.db.models import FeatureVector, Notification, QcResult
from lumasense_pipeline import (
    AnalysisDiagnostics,
    AnalysisRequest,
    VideoRef,
    get_provider,
)
from lumasense_shared import RERECORD_MESSAGE
from lumasense_shared.generated.constants import (
    Activity,
    AnalysisMode,
    JobStage,
    JobStatus,
    NotificationType,
    VideoStatus,
)
from lumasense_shared.masking import CapabilityProfile
from lumasense_shared.schemas import BehaviouralFeatureSet, QcReport
from lumasense_worker.steps import detect as detect_step
from lumasense_worker.steps import qc as qc_step
from lumasense_worker.steps.base import StepError
from tests.worker.factories import make_guardian, make_participant, make_session, make_video

pytestmark = pytest.mark.laptop_safe


class _StubProvider:
    """An analysis provider that returns exactly what a test asked for."""

    def __init__(self, report: QcReport, features: BehaviouralFeatureSet | None = None) -> None:
        self._report = report
        self._features = features

    @property
    def mode(self) -> AnalysisMode:
        """Which implementation this is."""
        return AnalysisMode.MOCK

    def run_qc(self, request: AnalysisRequest) -> QcReport:
        """Return the prepared report."""
        del request
        return self._report

    def extract_features(self, request: AnalysisRequest) -> BehaviouralFeatureSet:
        """Return the prepared feature set."""
        del request
        assert self._features is not None, "this stub was not given features"
        return self._features

    def diagnostics(self) -> AnalysisDiagnostics:
        """Report non-clinical detail about the run."""
        return AnalysisDiagnostics(mode="mock", extractor_version="stub-v1")


def _fixture_request(scenario: str, activity: Activity = Activity.A1) -> AnalysisRequest:
    """Build a request the mock pipeline will answer with a known outcome.

    Args:
        scenario: the mock scenario to force.
        activity: which activity.

    Returns:
        The request.
    """
    return AnalysisRequest(
        video=VideoRef(
            video_id="00000000-0000-0000-0000-0000000000aa",
            participant_code="MUL-0001",
            activity=activity,
            duration_s=90.0,
            width=1920,
            height=1080,
            fps=30.0,
            has_audio=True,
        ),
        capabilities=CapabilityProfile.permissive(),
        scenario=scenario,
    )


def _report(scenario: str, activity: Activity = Activity.A1) -> QcReport:
    """Produce a genuine mock QC report for a scenario.

    Args:
        scenario: the mock scenario.
        activity: which activity.

    Returns:
        The report.
    """
    return get_provider().run_qc(_fixture_request(scenario, activity))


def _features(activity: Activity = Activity.A1) -> BehaviouralFeatureSet:
    """Produce a genuine mock feature set.

    Args:
        activity: which activity.

    Returns:
        The feature set.
    """
    return get_provider().extract_features(_fixture_request("typical", activity))


def _use(monkeypatch: pytest.MonkeyPatch, module: Any, provider: _StubProvider) -> None:
    """Point one stage at a stub provider.

    Args:
        monkeypatch: the patcher.
        module: the stage module to patch.
        provider: the stub.
    """
    monkeypatch.setattr(module, "analysis_provider", lambda: provider)


# --- quality control ---------------------------------------------------------


def test_a_passing_recording_is_recorded_and_left_processing(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A pass stores the report and does not mark the video finished."""
    participant = make_participant(db)
    recording_session = make_session(db, participant)
    video = make_video(db, recording_session)
    _use(monkeypatch, qc_step, _StubProvider(_report("typical")))

    outcome = qc_step.run_quality_control(db, video.id)

    assert outcome.status is JobStatus.SUCCEEDED
    assert outcome.payload["passed"] is True
    # Not PROCESSED: detection has not run, and telling a clinician the
    # recording is done before any features exist would be a lie.
    assert video.status is VideoStatus.PROCESSING
    assert video.rerecord_requested is False


def test_every_declared_dimension_is_stored(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A stored QC result covers all dimensions, not only the failures.

    A missing dimension reads as "not checked", which looks the same on a screen
    as "checked and fine" and means something very different.
    """
    participant = make_participant(db)
    video = make_video(db, make_session(db, participant))
    report = _report("typical")
    _use(monkeypatch, qc_step, _StubProvider(report))

    qc_step.run_quality_control(db, video.id)

    stored = db.scalars(select(QcResult).where(QcResult.video_id == video.id)).one()
    assert len(stored.dimensions) == len(report.dimensions)
    assert stored.overall_pass is True


def test_a_quality_failure_is_a_result_not_an_error(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed recording completes the stage and asks for another take."""
    participant = make_participant(db)
    video = make_video(db, make_session(db, participant))
    make_guardian(db, participant)
    _use(monkeypatch, qc_step, _StubProvider(_report("qc_failed_lighting")))

    outcome = qc_step.run_quality_control(db, video.id)

    # The stage did its job. What it found was that the footage is unusable.
    assert outcome.status is JobStatus.SUCCEEDED
    assert outcome.payload["passed"] is False
    assert video.status is VideoStatus.QC_FAILED
    assert video.rerecord_requested is True
    # The verbatim spec string, never reworded and never extended with anything
    # about the child (build spec 2.9).
    assert video.rerecord_reason == RERECORD_MESSAGE


def test_a_quality_failure_leaves_the_family_a_durable_notification(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Push may never arrive, so the in-app record has to exist."""
    participant = make_participant(db)
    video = make_video(db, make_session(db, participant))
    make_guardian(db, participant)
    _use(monkeypatch, qc_step, _StubProvider(_report("qc_failed_lighting")))

    qc_step.run_quality_control(db, video.id)

    notifications = db.scalars(select(Notification)).all()
    assert len(notifications) == 1
    assert notifications[0].type is NotificationType.RERECORD
    # Which activity to redo, and nothing else. No rating, no diagnosis, no name
    # — this payload backs a message that can appear on a lock screen.
    assert set(notifications[0].payload) == {"activity"}


def test_a_recording_with_nothing_uploaded_is_not_retried(db: Session) -> None:
    """Waiting on an upload is not a transient infrastructure failure."""
    participant = make_participant(db)
    recording_session = make_session(db, participant)
    video = make_video(db, recording_session, uploaded=False)
    video.object_key = None
    db.flush()

    with pytest.raises(StepError) as raised:
        qc_step.run_quality_control(db, video.id)

    assert raised.value.retryable is False


def test_a_participant_without_a_baseline_is_never_analysed(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No baseline means no capability flags, and no safe way to mask.

    Every flag defaults to "able", which is right for a fixture and exactly
    wrong for a child: it would unmask every domain and score them zero on
    behaviours they cannot physically perform (build spec 2.6).
    """
    participant = make_participant(db)
    db.delete(participant.baseline)
    db.flush()
    db.expire(participant)
    video = make_video(db, make_session(db, participant))
    _use(monkeypatch, qc_step, _StubProvider(_report("typical")))

    with pytest.raises(StepError) as raised:
        qc_step.run_quality_control(db, video.id)

    assert raised.value.retryable is False


# --- detection ---------------------------------------------------------------


def test_detection_refuses_a_recording_that_failed_quality_control(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The chain does not stop itself, so the stage has to.

    Celery chains signatures immutably: every later task still receives its
    video id and runs. Profiling footage a family has been asked to replace is
    exactly what the re-record request exists to prevent.
    """
    participant = make_participant(db)
    video = make_video(db, make_session(db, participant))
    make_guardian(db, participant)
    _use(monkeypatch, qc_step, _StubProvider(_report("qc_failed_lighting")))
    qc_step.run_quality_control(db, video.id)

    _use(monkeypatch, detect_step, _StubProvider(_report("typical"), _features()))
    outcome = detect_step.run_detection(db, video.id)

    assert outcome.status is JobStatus.CANCELLED
    assert outcome.stage is JobStage.DETECT
    assert db.scalars(select(FeatureVector)).all() == []


def test_detection_stores_a_versioned_feature_set(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Features are stored against the extractor version that produced them."""
    participant = make_participant(db)
    video = make_video(db, make_session(db, participant))
    _use(monkeypatch, qc_step, _StubProvider(_report("typical")))
    qc_step.run_quality_control(db, video.id)

    features = _features()
    _use(monkeypatch, detect_step, _StubProvider(_report("typical"), features))
    outcome = detect_step.run_detection(db, video.id)

    assert outcome.status is JobStatus.SUCCEEDED
    stored = db.scalars(select(FeatureVector)).one()
    assert stored.feature_set_version == features.schema_version
    assert video.status is VideoStatus.PROCESSED


def test_a_masked_feature_is_absent_not_zero(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The masking safeguard has to survive being written to a database.

    A zero is a measurement. A mask is the absence of one. If the stored row
    cannot tell them apart, everything downstream reads a child's inability to
    point as a score of nothing (build spec 2.6).
    """
    # A2 is the requesting activity, where reaching and pointing are what is
    # being measured. A1 has no such features, so masking there would prove
    # nothing about the safeguard.
    participant = make_participant(db, pointing_possible=False, reaching_possible=False)
    video = make_video(db, make_session(db, participant), activity=Activity.A2)
    _use(monkeypatch, qc_step, _StubProvider(_report("typical", Activity.A2)))
    qc_step.run_quality_control(db, video.id)

    features = get_provider().extract_features(
        AnalysisRequest(
            video=_fixture_request("typical", Activity.A2).video,
            capabilities=CapabilityProfile(pointing_possible=False, reaching_possible=False),
            scenario="typical",
        )
    )
    _use(monkeypatch, detect_step, _StubProvider(_report("typical", Activity.A2), features))
    detect_step.run_detection(db, video.id)

    stored = db.scalars(select(FeatureVector)).one()
    assert stored.masked_feature_keys, "the fixture masked nothing, so this proves nothing"
    for key in stored.masked_feature_keys:
        # Present and explicitly null. Not absent, which would be
        # indistinguishable from a feature nobody tried to measure, and above
        # all not a number.
        assert key in stored.values, f"{key} lost its declaration"
        assert stored.values[key] is None, f"{key} was masked but stored a value"


def test_re_running_detection_supersedes_rather_than_duplicates(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One feature vector per extractor version, however many times it runs."""
    participant = make_participant(db)
    video = make_video(db, make_session(db, participant))
    _use(monkeypatch, qc_step, _StubProvider(_report("typical")))
    qc_step.run_quality_control(db, video.id)

    _use(monkeypatch, detect_step, _StubProvider(_report("typical"), _features()))
    detect_step.run_detection(db, video.id)
    detect_step.run_detection(db, video.id)

    assert len(db.scalars(select(FeatureVector)).all()) == 1
