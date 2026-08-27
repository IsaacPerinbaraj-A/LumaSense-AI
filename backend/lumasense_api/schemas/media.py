"""Recording sessions, videos, quality control, jobs and results."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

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


class LinkedChild(ApiModel):
    """One child a guardian may record for, and what is still owed.

    Everything here is either the family's own logistics or a code they already
    know from paper records. No rating, no profile, no prognosis: a guardian
    adds footage and hears the result from a clinician, which is why this shape
    is deliberately smaller than :class:`RecordingSession`.

    A withdrawn participant still appears, with ``withdrawn`` set. A family
    whose consent has been withdrawn needs to see *why* the app will not let
    them record; a child who silently vanished from the list would read as a
    fault in the app and prompt a phone call to the clinic.
    """

    participant_code: str
    relationship_to_child: str | None
    has_open_session: bool
    open_session_id: str | None
    open_session_timepoint: Timepoint | None
    #: Distinct activities in the open session whose bytes have actually
    #: arrived. A reserved slot with nothing in it does not count, or the app
    #: would tell a family they had finished a session they never uploaded.
    activities_recorded: int
    #: How many activities the protocol has, from the shared catalogue.
    activities_total: int
    #: Across every session this child has, not only the open one: a re-record
    #: asked for at baseline is still owed after the m6 session is opened.
    rerecord_requested: int
    withdrawn: bool


class UploadTicket(ApiModel):
    """Where to send a recording, and under what identity.

    The API creates the row and reserves the object key before any bytes move.
    Where a tus sidecar is deployed *and the caller asked for it* it hands back
    that endpoint, so a dropped mobile connection resumes instead of restarting
    a 90 MB upload. Otherwise — no sidecar, or a browser that ships no tus
    client — it hands back this API's own direct-upload route.

    The reserved key is provisional. It is minted before the client has chosen a
    container, so the direct route rewrites it from the media type that actually
    arrives; a recording served under the wrong suffix will not play.
    """

    video_id: str
    activity: Activity
    #: The tus sidecar's URL, or the direct route's path relative to the API
    #: base. Relative on purpose: the same value has to work behind nginx, in
    #: the dev server and under MSW, none of which share an absolute origin.
    upload_endpoint: str
    #: Which protocol ``upload_endpoint`` speaks. A client left to guess would
    #: either send a tus creation request to a plain PUT route or push 90 MB in
    #: one shot at a sidecar expecting resumable chunks — both fail late, on a
    #: parent's phone, after the recording is made.
    upload_mode: Literal["tus", "direct"]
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
