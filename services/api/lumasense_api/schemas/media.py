"""Recording sessions, videos, quality control, jobs and results."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import Field

from lumasense_api.schemas.common import ApiModel
from lumasense_shared import (
    Activity,
    AnalysisMode,
    Domain,
    PredictionHorizon,
    Timepoint,
    UnratedReason,
    VideoStatus,
)
from lumasense_shared.generated.constants import (
    JobStage,
    JobStatus,
    QcDimension,
    QcOutcome,
    UploadedVia,
)


class SessionCreate(ApiModel):
    """A new recording session."""

    timepoint: Timepoint
    session_date: date | None = None
    uploaded_via: UploadedVia = UploadedVia.MOBILE
    notes: str | None = Field(default=None, max_length=2000)


class VideoSummary(ApiModel):
    """One activity recording.

    Carries an object **key**, never a URL. A stored URL outlives its signature,
    is copied into logs and exports, and turns a row into a link to a child's
    face. Playback is requested per view and expires.
    """

    id: str
    session_id: str
    activity: Activity
    status: VideoStatus
    rerecord_requested: bool
    rerecord_reason: str | None
    duration_s: float | None
    resolution: str | None
    fps: float | None
    uploaded_at: datetime
    qc_available: bool


class RecordingSession(ApiModel):
    """One visit's recordings."""

    id: str
    participant_code: str
    timepoint: Timepoint
    session_date: date
    uploaded_via: UploadedVia
    notes: str | None
    videos: list[VideoSummary]


class UploadTicket(ApiModel):
    """Where to send a recording, and under what identity.

    The API never proxies video bytes. It creates the row, reserves the object
    key, and hands back the tus endpoint — so a dropped mobile connection
    resumes against the sidecar instead of restarting a 90 MB upload.
    """

    video_id: str
    activity: Activity
    #: tus endpoint. Empty in mock mode, where no sidecar exists.
    upload_endpoint: str
    #: Echoed back by tusd on completion so the hook can find the row.
    upload_metadata: dict[str, str]
    expires_at: datetime


class TusHookPayload(ApiModel):
    """What the tusd sidecar posts when an upload finishes.

    Authenticated by a shared secret, not by a user: tusd is a service, and the
    parent whose upload it was has already gone.
    """

    video_id: str
    size_bytes: int = Field(ge=1)
    checksum_sha256: str | None = Field(default=None, min_length=64, max_length=64)
    duration_s: float | None = Field(default=None, gt=0)
    resolution: str | None = Field(default=None, max_length=16)
    fps: float | None = Field(default=None, gt=0)


class PlaybackUrl(ApiModel):
    """A short-lived URL for viewing one recording."""

    url: str
    expires_at: datetime


class RerecordRequest(ApiModel):
    """Asking a family to record an activity again.

    The reason is required and is shown to a parent, so it must describe what to
    do differently — not what the child failed to do.
    """

    reason: str = Field(min_length=1, max_length=500)


class QcDimensionResult(ApiModel):
    """One quality-control dimension."""

    dimension: QcDimension
    outcome: QcOutcome
    measured_value: float | bool | None
    detail: str | None


class QcResult(ApiModel):
    """Quality control for one recording.

    Every declared dimension appears, including those that passed and those that
    did not apply. A missing dimension reads as "not checked", which looks the
    same as "checked and fine" and means something very different to a clinician
    deciding whether to ask a family to record again.
    """

    video_id: str
    activity: Activity
    overall_pass: bool
    dimensions: list[QcDimensionResult]
    failure_reasons: list[str]
    parent_hints: list[str]
    mode: AnalysisMode
    analysed_at: datetime | None


class AnalysisJob(ApiModel):
    """One stage of processing."""

    id: str
    video_id: str | None
    stage: JobStage
    status: JobStatus
    attempts: int
    queued_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    error: str | None


class AnalysisAccepted(ApiModel):
    """The response to requesting analysis."""

    video_id: str
    correlation_id: str
    stages: list[JobStage]
    mode: str


class ExplanationFactor(ApiModel):
    """One plain-language contributor to a rating."""

    feature_key: str
    plain_language: str
    direction: str
    magnitude: float


class DomainProfileResult(ApiModel):
    """One domain's inferred rating."""

    domain: Domain
    rating: int | None
    confidence: float | None
    unrated_reason: UnratedReason | None
    masked_by: list[str]
    masked_feature_keys: list[str]
    explanation: list[ExplanationFactor]


class ProfileResult(ApiModel):
    """A LumaSense Profile run."""

    participant_code: str
    session_id: str | None
    domains: list[DomainProfileResult]
    overall_level: int | None
    overall_confidence: float | None
    overall_uncertainty_band: list[int] | None
    capability_flags: dict[str, bool]
    model_version: str
    mode: AnalysisMode
    #: Verbatim, from the clinical spec. Rendered exactly as received.
    disclaimer: str
    created_at: datetime


class DomainImprovementProbability(ApiModel):
    """One domain's probability of improving."""

    domain: Domain
    probability: float | None
    lower: float | None
    upper: float | None
    masked_by: list[str]
    #: Already at the top of the scale, so "will it improve" has no meaning.
    #: Distinct from masked, and distinct from a low probability.
    at_ceiling: bool


class PredictionResult(ApiModel):
    """A LumaSense Predict run."""

    participant_code: str
    horizon: PredictionHorizon
    p_improve_overall: float | None
    overall_lower: float | None
    overall_upper: float | None
    domains: list[DomainImprovementProbability]
    model_version: str
    mode: AnalysisMode
    disclaimer: str
    created_at: datetime


class ReportSummary(ApiModel):
    """A generated report."""

    id: str
    participant_code: str
    generated_by: str | None
    locale: str
    created_at: datetime
    pdf_available: bool


class ReportRequest(ApiModel):
    """Asking for a report."""

    participant_code: str
    locale: str = Field(default="en", pattern="^(en|ta)$")


class RetentionJobEntry(ApiModel):
    """A scheduled purge following consent withdrawal."""

    id: str
    participant_code: str
    scheduled_purge_at: datetime
    executed_at: datetime | None
    overdue: bool
    note: str | None
