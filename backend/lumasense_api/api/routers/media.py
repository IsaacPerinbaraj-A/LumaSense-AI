"""Recording sessions, uploads, quality control, playback and analysis.

The most sensitive surface in the system. Three rules run through it:

**A researcher never receives a playback URL.** They read pseudonymised
aggregate data; video identifies a child however it is stored. The guard is a
dependency, so the route cannot forget it.

**Playback URLs are issued per view and expire.** Never stored, never returned
in a list, and every issue is audited — because a URL that outlives its
signature is a link to a child's face sitting in a log.

**The API never touches video bytes.** Uploads go to the tus sidecar, which
resumes a dropped mobile connection instead of restarting a 90 MB transfer.
This service creates the row, reserves the key, and records what arrived.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, Header, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from lumasense_api.api.deps import (
    ClinicalDep,
    ClinicianDep,
    MediaDep,
    RecordingDep,
    SessionDep,
    SessionViewDep,
    assert_may_reach_participant,
    client_ip,
)
from lumasense_api.api.errors import ApiError
from lumasense_api.db.models import (
    AnalysisJob,
    Participant,
    QcResult,
    RecordingSession,
    Video,
)
from lumasense_api.jobs import get_queue
from lumasense_api.push import MESSAGE_KEYS, PushMessage, get_push_sender
from lumasense_api.schemas.media import (
    AnalysisAccepted,
    PlaybackUrl,
    RerecordRequest,
    SessionCreate,
    TusHookPayload,
    UploadTicket,
    VideoSummary,
)
from lumasense_api.schemas.media import AnalysisJob as AnalysisJobSchema
from lumasense_api.schemas.media import QcDimensionResult as QcDimensionSchema
from lumasense_api.schemas.media import QcResult as QcResultSchema
from lumasense_api.schemas.media import RecordingSession as SessionSchema
from lumasense_api.services import audit
from lumasense_api.settings import get_settings
from lumasense_api.storage import UPLOAD_URL_TTL, expiry, get_storage, object_key
from lumasense_shared import Activity, NotificationType, VideoStatus
from lumasense_shared.generated.constants import AuditAction

router = APIRouter(tags=["media"])


async def _load_participant(session: AsyncSession, code: str) -> Participant:
    """Load a participant by code.

    Args:
        session: database session.
        code: the participant code.

    Returns:
        The participant.

    Raises:
        ApiError: 404 if unknown.
    """
    participant = (
        await session.execute(
            sa.select(Participant).where(Participant.participant_code == code.upper())
        )
    ).scalar_one_or_none()
    if participant is None:
        raise ApiError(status_code=404, detail="participant_not_found")
    return participant


async def _load_video(session: AsyncSession, video_id: str) -> tuple[Video, str]:
    """Load a video and its participant's code.

    Args:
        session: database session.
        video_id: the video's id.

    Returns:
        The video and the participant code it belongs to.

    Raises:
        ApiError: 404 if the id is malformed or unknown — the same response
            either way, so a caller probing with nonsense learns nothing.
    """
    try:
        parsed = uuid.UUID(video_id)
    except ValueError as error:
        raise ApiError(status_code=404, detail="video_not_found") from error

    row = (
        await session.execute(
            sa.select(Video, Participant.participant_code)
            .join(RecordingSession, RecordingSession.id == Video.session_id)
            .join(Participant, Participant.id == RecordingSession.participant_id)
            .where(Video.id == parsed)
            .options(selectinload(Video.qc_result))
        )
    ).one_or_none()
    if row is None:
        raise ApiError(status_code=404, detail="video_not_found")
    return row[0], row[1]


def _video_summary(video: Video) -> VideoSummary:
    """Render a video row.

    Args:
        video: the database row.

    Returns:
        The summary. Contains no URL.
    """
    return VideoSummary(
        id=str(video.id),
        session_id=str(video.session_id),
        activity=Activity(video.activity),
        status=VideoStatus(video.status),
        rerecord_requested=video.rerecord_requested,
        rerecord_reason=video.rerecord_reason,
        duration_s=video.duration_s,
        resolution=video.resolution,
        fps=video.fps,
        uploaded_at=video.uploaded_at,
        qc_available=video.qc_result is not None,
    )


# --- sessions ----------------------------------------------------------------


@router.get("/participants/{code}/sessions", response_model=list[SessionSchema])
async def list_sessions(
    code: str,
    actor: SessionViewDep,
    session: SessionDep,
) -> list[SessionSchema]:
    """List a participant's recording sessions.

    Available to researchers as well: knowing that five recordings exist and
    what state they are in is metadata, not media. Available to a guardian for
    their own child, because the app cannot show a family what to record next
    without it.

    Args:
        code: the participant code.
        actor: the authenticated caller.
        session: database session.

    Returns:
        The sessions, newest first.

    Raises:
        ApiError: 404 if unknown, or if a parent is not this child's guardian.
    """
    participant = await _load_participant(session, code)
    await assert_may_reach_participant(session, actor, participant.id)
    rows = (
        (
            await session.execute(
                sa.select(RecordingSession)
                .where(RecordingSession.participant_id == participant.id)
                .order_by(RecordingSession.session_date.desc())
                .options(selectinload(RecordingSession.videos).selectinload(Video.qc_result))
            )
        )
        .scalars()
        .all()
    )
    return [
        SessionSchema(
            id=str(row.id),
            participant_code=participant.participant_code,
            timepoint=row.timepoint,
            session_date=row.session_date,
            uploaded_via=row.uploaded_via,
            notes=row.notes,
            videos=[_video_summary(v) for v in sorted(row.videos, key=lambda v: v.activity)],
        )
        for row in rows
    ]


@router.post(
    "/participants/{code}/sessions",
    response_model=SessionSchema,
    status_code=status.HTTP_201_CREATED,
)
async def create_session(
    code: str,
    payload: SessionCreate,
    actor: ClinicianDep,
    session: SessionDep,
) -> SessionSchema:
    """Open a recording session for a participant.

    Args:
        code: the participant code.
        payload: the session details.
        actor: the authenticated clinician.
        session: database session.

    Returns:
        The created session, with no videos yet.

    Raises:
        ApiError: 409 if the participant has withdrawn — a withdrawn family must
            not have new recordings collected from them.
    """
    participant = await _load_participant(session, code)
    if participant.status.value == "withdrawn":
        raise ApiError(status_code=409, detail="participant_withdrawn")

    row = RecordingSession(
        participant_id=participant.id,
        timepoint=payload.timepoint,
        session_date=payload.session_date or date.today(),  # noqa: DTZ011
        uploaded_via=payload.uploaded_via,
        notes=payload.notes,
        created_by_id=actor.id,
    )
    session.add(row)
    await session.flush()

    return SessionSchema(
        id=str(row.id),
        participant_code=participant.participant_code,
        timepoint=row.timepoint,
        session_date=row.session_date,
        uploaded_via=row.uploaded_via,
        notes=row.notes,
        videos=[],
    )


# --- uploads -----------------------------------------------------------------


@router.post(
    "/sessions/{session_id}/uploads",
    response_model=UploadTicket,
    status_code=status.HTTP_201_CREATED,
)
async def create_upload(
    session_id: str,
    activity: Activity,
    actor: RecordingDep,
    session: SessionDep,
) -> UploadTicket:
    """Reserve a slot for one activity recording.

    Creates the row and the object key before any bytes move, so a completed
    upload always has somewhere to land and an abandoned one leaves a visible
    row rather than a silent gap.

    Args:
        session_id: the recording session.
        activity: which activity, a1-a5.
        actor: the authenticated caller - staff, or the child's guardian.
        session: database session.

    Returns:
        Where to upload, and the metadata tusd echoes back.

    Raises:
        ApiError: 404 if the session is unknown, or if a parent is not this
            child's guardian.
    """
    try:
        parsed = uuid.UUID(session_id)
    except ValueError as error:
        raise ApiError(status_code=404, detail="session_not_found") from error

    row = (
        await session.execute(
            sa.select(RecordingSession, Participant.participant_code)
            .join(Participant, Participant.id == RecordingSession.participant_id)
            .where(RecordingSession.id == parsed)
        )
    ).one_or_none()
    if row is None:
        raise ApiError(status_code=404, detail="session_not_found")
    recording, participant_code = row

    # After the row is found, not before: the guardian check needs the
    # participant id, and an unknown session is a 404 for everyone anyway.
    await assert_may_reach_participant(session, actor, recording.participant_id)

    video = Video(
        id=uuid.uuid4(),
        session_id=recording.id,
        activity=activity,
        status=VideoStatus.UPLOADED,
    )
    video.object_key = object_key(
        participant_code, str(recording.timepoint), str(activity), str(video.id)
    )
    session.add(video)
    await session.flush()

    settings = get_settings()
    return UploadTicket(
        video_id=str(video.id),
        activity=activity,
        upload_endpoint=settings.tus_endpoint,
        # tusd echoes these back on completion so the hook can find the row
        # without trusting anything the client says about which video it is.
        upload_metadata={"video_id": str(video.id), "object_key": video.object_key},
        expires_at=expiry(UPLOAD_URL_TTL),
    )


@router.post("/internal/tus-hook", status_code=status.HTTP_204_NO_CONTENT)
async def tus_hook(
    payload: TusHookPayload,
    session: SessionDep,
    x_tus_secret: Annotated[str | None, Header()] = None,
) -> None:
    """Record a completed upload.

    Called by the tusd sidecar, not by a person: the parent whose upload it was
    has already gone. Authenticated by a shared secret, which is the one place
    in this system a static credential is the right answer.

    Args:
        payload: what tusd reports about the finished upload.
        session: database session.
        x_tus_secret: the shared secret tusd presents.

    Raises:
        ApiError: 401 if the secret is missing or wrong; 404 if the video is
            unknown; 503 if no secret is configured, since accepting unsigned
            writes would let anyone mark a recording complete.
    """
    settings = get_settings()
    expected = settings.tus_hook_secret
    if expected is None or not expected.get_secret_value():
        raise ApiError(status_code=503, detail="tus_hook_not_configured")

    import hmac

    # Constant-time: a secret compared with == leaks its prefix through timing.
    if x_tus_secret is None or not hmac.compare_digest(x_tus_secret, expected.get_secret_value()):
        raise ApiError(status_code=401, detail="invalid_hook_secret")

    video, _code = await _load_video(session, payload.video_id)
    video.size_bytes = payload.size_bytes
    video.checksum_sha256 = payload.checksum_sha256
    video.duration_s = payload.duration_s
    video.resolution = payload.resolution
    video.fps = payload.fps
    video.uploaded_at = datetime.now(UTC)
    video.status = VideoStatus.QC_PENDING


# --- playback ----------------------------------------------------------------


@router.post("/videos/{video_id}/playback-url", response_model=PlaybackUrl)
async def playback_url(
    video_id: str,
    actor: MediaDep,
    request: Request,
    session: SessionDep,
) -> PlaybackUrl:
    """Issue a short-lived URL for viewing one recording.

    A POST rather than a GET: this has a side effect — it mints a credential and
    writes an audit entry — and a GET would be cached, prefetched and put in
    browser history.

    Args:
        video_id: the recording.
        actor: the authenticated caller. Researchers are excluded by the guard.
        request: the incoming request.
        session: database session.

    Returns:
        The URL and its expiry.

    Raises:
        ApiError: 404 if unknown; 409 if no file has been uploaded yet.
    """
    video, code = await _load_video(session, video_id)
    if not video.object_key:
        raise ApiError(status_code=409, detail="video_not_uploaded")

    signed = get_storage().playback_url(video.object_key)

    await audit.record(
        session,
        action=AuditAction.VIDEO_VIEW,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="video",
        entity_id=code,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        # The activity and expiry, never the URL: an audit entry holding a
        # signed URL would be a second, weaker copy of the credential.
        detail={"activity": str(video.activity), "expires_at": signed.expires_at.isoformat()},
    )

    return PlaybackUrl(url=signed.url, expires_at=signed.expires_at)


# --- quality control ---------------------------------------------------------


@router.get("/videos/{video_id}/qc", response_model=QcResultSchema)
async def get_qc(video_id: str, actor: ClinicalDep, session: SessionDep) -> QcResultSchema:
    """Return quality control for one recording.

    Args:
        video_id: the recording.
        actor: the authenticated caller.
        session: database session.

    Returns:
        Every declared QC dimension, including those that passed.

    Raises:
        ApiError: 404 if the video is unknown; 409 if QC has not run.
    """
    del actor
    video, _code = await _load_video(session, video_id)
    result = (
        await session.execute(sa.select(QcResult).where(QcResult.video_id == video.id))
    ).scalar_one_or_none()
    if result is None:
        raise ApiError(status_code=409, detail="qc_not_available")

    return QcResultSchema(
        video_id=str(video.id),
        activity=Activity(video.activity),
        overall_pass=result.overall_pass,
        dimensions=[QcDimensionSchema.model_validate(entry) for entry in result.dimensions],
        failure_reasons=list(result.failure_reasons),
        parent_hints=list(result.parent_hints),
        mode=result.mode,
        analysed_at=result.analysed_at,
    )


@router.post("/videos/{video_id}/rerecord", response_model=VideoSummary)
async def request_rerecord(
    video_id: str,
    payload: RerecordRequest,
    actor: ClinicianDep,
    request: Request,
    session: SessionDep,
) -> VideoSummary:
    """Ask the family to record this activity again.

    Args:
        video_id: the recording.
        payload: the reason, which a parent will read.
        actor: the authenticated clinician.
        request: the incoming request.
        session: database session.

    Returns:
        The updated video.
    """
    video, code = await _load_video(session, video_id)
    video.rerecord_requested = True
    video.rerecord_reason = payload.reason

    await audit.record(
        session,
        action=AuditAction.RERECORD_REQUEST,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="video",
        entity_id=code,
        ip=client_ip(request),
        detail={"activity": str(video.activity)},
    )

    # A nudge toward the in-app notification, carrying no clinical content:
    # this text can land on a lock screen.
    get_push_sender().send(
        PushMessage(
            device_token="",
            message_key=MESSAGE_KEYS[NotificationType.RERECORD],
            params={"activity": str(video.activity)},
        )
    )

    await session.flush()
    return _video_summary(video)


# --- analysis ----------------------------------------------------------------


@router.post(
    "/videos/{video_id}/analyse",
    response_model=AnalysisAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
async def request_analysis(
    video_id: str,
    actor: ClinicianDep,
    request: Request,
    session: SessionDep,
) -> AnalysisAccepted:
    """Queue the analysis chain for one recording.

    202, not 200: nothing has been analysed when this returns. The job rows are
    written in the same transaction, so a broker that loses the message still
    leaves a record that work was owed.

    Args:
        video_id: the recording.
        actor: the authenticated clinician.
        request: the incoming request.
        session: database session.

    Returns:
        What was queued.

    Raises:
        ApiError: 409 if nothing has been uploaded, or a chain is already running.
    """
    video, code = await _load_video(session, video_id)
    if not video.object_key:
        raise ApiError(status_code=409, detail="video_not_uploaded")

    running = (
        await session.execute(
            sa.select(sa.func.count())
            .select_from(AnalysisJob)
            .where(
                AnalysisJob.video_id == video.id,
                AnalysisJob.status.in_(["queued", "running"]),
            )
        )
    ).scalar_one()
    if running:
        raise ApiError(status_code=409, detail="analysis_already_running")

    queue = get_queue()
    chain = queue.enqueue_analysis(video.id)

    now = datetime.now(UTC)
    for stage, task_id in zip(chain.stages, chain.task_ids, strict=False):
        session.add(
            AnalysisJob(
                video_id=video.id,
                stage=stage,
                status="queued",
                celery_task_id=task_id,
                queued_at=now,
            )
        )
    video.status = VideoStatus.PROCESSING

    await audit.record(
        session,
        action=AuditAction.ANALYSIS_TRIGGER,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="video",
        entity_id=code,
        ip=client_ip(request),
        detail={"stages": [s.value for s in chain.stages], "mode": queue.mode},
    )
    await session.flush()

    return AnalysisAccepted(
        video_id=str(video.id),
        correlation_id=chain.correlation_id,
        stages=list(chain.stages),
        mode=queue.mode,
    )


@router.get("/videos/{video_id}/jobs", response_model=list[AnalysisJobSchema])
async def list_jobs(
    video_id: str, actor: ClinicalDep, session: SessionDep
) -> list[AnalysisJobSchema]:
    """Return the processing history for one recording.

    Args:
        video_id: the recording.
        actor: the authenticated caller.
        session: database session.

    Returns:
        Jobs, oldest first, so the chain reads in the order it ran.
    """
    del actor
    video, _code = await _load_video(session, video_id)
    rows = (
        (
            await session.execute(
                sa.select(AnalysisJob)
                .where(AnalysisJob.video_id == video.id)
                .order_by(AnalysisJob.queued_at)
            )
        )
        .scalars()
        .all()
    )
    return [
        AnalysisJobSchema(
            id=str(row.id),
            video_id=str(row.video_id) if row.video_id else None,
            stage=row.stage,
            status=row.status,
            attempts=row.attempts,
            queued_at=row.queued_at,
            started_at=row.started_at,
            finished_at=row.finished_at,
            error=row.error,
        )
        for row in rows
    ]
