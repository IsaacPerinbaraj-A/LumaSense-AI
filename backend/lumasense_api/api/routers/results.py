"""Model outputs and reports.

Every payload leaving this module carries the verbatim disclaimer, taken from
the row it was stored on rather than from the current spec. A clinician's record
of what they were shown must not change when the wording is revised.

Masked domains come back with no rating and no confidence, and name the flags
responsible. A domain that says only "unrated" is not explainable, and an
explanation a clinician cannot give a family is not much use.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from lumasense_api.api.deps import AdminDep, ClinicalDep, ClinicianDep, SessionDep, client_ip
from lumasense_api.api.errors import ApiError
from lumasense_api.db.models import (
    Participant,
    PredictionResult,
    ProfileResult,
    Report,
    RetentionJob,
)
from lumasense_api.schemas.common import PageParams, Paginated
from lumasense_api.schemas.media import (
    DomainImprovementProbability,
    DomainProfileResult,
    ExplanationFactor,
    PlaybackUrl,
    ReportRequest,
    ReportSummary,
    RetentionJobEntry,
)
from lumasense_api.schemas.media import PredictionResult as PredictionSchema
from lumasense_api.schemas.media import ProfileResult as ProfileSchema
from lumasense_api.services import as_utc, audit
from lumasense_api.storage import get_storage
from lumasense_shared import Domain, PredictionHorizon
from lumasense_shared.generated.constants import AuditAction

router = APIRouter(tags=["results"])


async def _participant_id(session: AsyncSession, code: str) -> uuid.UUID:
    """Resolve a participant code to an id.

    Args:
        session: database session.
        code: the participant code.

    Returns:
        The participant's id.

    Raises:
        ApiError: 404 if unknown.
    """
    value = (
        await session.execute(
            sa.select(Participant.id).where(Participant.participant_code == code.upper())
        )
    ).scalar_one_or_none()
    if value is None:
        raise ApiError(status_code=404, detail="participant_not_found")
    return value


@router.get("/results/profile/{code}", response_model=ProfileSchema)
async def get_profile(code: str, actor: ClinicalDep, session: SessionDep) -> ProfileSchema:
    """Return the most recent LumaSense Profile run.

    Args:
        code: the participant code.
        actor: the authenticated caller.
        session: database session.

    Returns:
        The latest profile.

    Raises:
        ApiError: 409 if the participant has no profile yet — distinct from 404,
            which would say the participant does not exist.
    """
    del actor
    participant_id = await _participant_id(session, code)
    result = (
        await session.execute(
            sa.select(ProfileResult)
            .where(ProfileResult.participant_id == participant_id)
            .order_by(ProfileResult.created_at.desc())
            .limit(1)
            .options(selectinload(ProfileResult.domains))
        )
    ).scalar_one_or_none()
    if result is None:
        raise ApiError(status_code=409, detail="profile_not_available")

    by_domain = {d.domain: d for d in result.domains}
    return ProfileSchema(
        participant_code=code.upper(),
        session_id=str(result.session_id) if result.session_id else None,
        # Fixed domain order, always.
        domains=[
            DomainProfileResult(
                domain=domain,
                rating=by_domain[domain].rating,
                confidence=by_domain[domain].confidence,
                unrated_reason=by_domain[domain].unrated_reason,
                masked_by=list(by_domain[domain].masked_by),
                masked_feature_keys=list(by_domain[domain].masked_feature_keys),
                explanation=[
                    ExplanationFactor.model_validate(factor)
                    for factor in by_domain[domain].explanation
                ],
            )
            for domain in Domain
            if domain in by_domain
        ],
        overall_level=result.overall_level,
        overall_confidence=result.overall_confidence,
        overall_uncertainty_band=(
            [result.overall_lower, result.overall_upper]
            if result.overall_lower is not None and result.overall_upper is not None
            else None
        ),
        capability_flags=dict(result.capability_flags),
        model_version=result.model_version,
        mode=result.mode,
        # From the row, not the current spec: the record of what a clinician was
        # shown must not change when the wording is revised.
        disclaimer=result.disclaimer,
        created_at=result.created_at,
    )


@router.get("/results/prediction/{code}", response_model=PredictionSchema)
async def get_prediction(
    code: str,
    actor: ClinicalDep,
    session: SessionDep,
    horizon: PredictionHorizon = PredictionHorizon.M6,
) -> PredictionSchema:
    """Return the most recent LumaSense Predict run at a horizon.

    Args:
        code: the participant code.
        actor: the authenticated caller.
        session: database session.
        horizon: m6 or m12.

    Returns:
        The latest prediction.

    Raises:
        ApiError: 409 if there is no prediction at that horizon.
    """
    del actor
    participant_id = await _participant_id(session, code)
    result = (
        await session.execute(
            sa.select(PredictionResult)
            .where(
                PredictionResult.participant_id == participant_id,
                PredictionResult.horizon == horizon,
            )
            .order_by(PredictionResult.created_at.desc())
            .limit(1)
            .options(selectinload(PredictionResult.domains))
        )
    ).scalar_one_or_none()
    if result is None:
        raise ApiError(status_code=409, detail="prediction_not_available")

    by_domain = {d.domain: d for d in result.domains}
    return PredictionSchema(
        participant_code=code.upper(),
        horizon=PredictionHorizon(result.horizon),
        p_improve_overall=result.p_improve_overall,
        overall_lower=result.overall_lower,
        overall_upper=result.overall_upper,
        domains=[
            DomainImprovementProbability(
                domain=domain,
                probability=by_domain[domain].probability,
                lower=by_domain[domain].lower,
                upper=by_domain[domain].upper,
                masked_by=list(by_domain[domain].masked_by),
                at_ceiling=by_domain[domain].at_ceiling,
            )
            for domain in Domain
            if domain in by_domain
        ],
        model_version=result.model_version,
        mode=result.mode,
        disclaimer=result.disclaimer,
        created_at=result.created_at,
    )


# --- reports -----------------------------------------------------------------


@router.get("/reports", response_model=Paginated[ReportSummary])
async def list_reports(
    actor: ClinicalDep,
    session: SessionDep,
    page: Annotated[PageParams, Depends()],
    participant_code: Annotated[str | None, Query(max_length=12)] = None,
) -> Paginated[ReportSummary]:
    """List generated reports, newest first.

    Args:
        actor: the authenticated caller.
        session: database session.
        page: pagination parameters.
        participant_code: restrict to one participant.

    Returns:
        One page of reports.
    """
    del actor
    query = sa.select(Report, Participant.participant_code).join(
        Participant, Participant.id == Report.participant_id
    )
    if participant_code:
        query = query.where(Participant.participant_code == participant_code.upper())

    total = (
        await session.execute(sa.select(sa.func.count()).select_from(query.subquery()))
    ).scalar_one()
    rows = (
        await session.execute(
            query.order_by(Report.created_at.desc()).offset(page.offset).limit(page.page_size)
        )
    ).all()

    return Paginated[ReportSummary](
        items=[
            ReportSummary(
                id=str(report.id),
                participant_code=code,
                generated_by=None,
                locale=report.locale,
                created_at=report.created_at,
                # Whether a file exists, not where it is. The object key names a
                # participant and a timepoint.
                pdf_available=bool(report.object_key),
            )
            for report, code in rows
        ],
        total=int(total),
        page=page.page,
        page_size=page.page_size,
    )


@router.post("/reports", response_model=ReportSummary, status_code=status.HTTP_202_ACCEPTED)
async def request_report(
    payload: ReportRequest,
    actor: ClinicianDep,
    request: Request,
    session: SessionDep,
) -> ReportSummary:
    """Request a report for a participant.

    202, not 201: the row exists but the PDF does not. Rendering happens on the
    worker (P12 wires WeasyPrint), and ``pdf_available`` stays false until it
    does — so a clinician is never offered a download that would 404.

    Args:
        payload: which participant, and in which language.
        actor: the authenticated clinician.
        request: the incoming request.
        session: database session.

    Returns:
        The report row.
    """
    participant_id = await _participant_id(session, payload.participant_code)
    report = Report(
        participant_id=participant_id,
        generated_by_id=actor.id,
        locale=payload.locale,
        object_key=None,
    )
    session.add(report)

    await audit.record(
        session,
        action=AuditAction.REPORT_GENERATE,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="participant",
        entity_id=payload.participant_code.upper(),
        ip=client_ip(request),
        detail={"locale": payload.locale},
    )
    await session.flush()

    return ReportSummary(
        id=str(report.id),
        participant_code=payload.participant_code.upper(),
        generated_by=actor.user.name,
        locale=report.locale,
        created_at=report.created_at,
        pdf_available=False,
    )


@router.post("/reports/{report_id}/download-url", response_model=PlaybackUrl)
async def report_download_url(
    report_id: str,
    actor: ClinicalDep,
    request: Request,
    session: SessionDep,
) -> PlaybackUrl:
    """Issue a short-lived URL for one generated report.

    A POST rather than a GET, for the same reason playback is: it mints a
    credential and writes an audit entry, and a GET would be cached, prefetched
    and left in browser history as a working link to a child's clinical profile.

    Args:
        report_id: the report.
        actor: the authenticated caller.
        request: the incoming request.
        session: database session.

    Returns:
        The URL and its expiry.

    Raises:
        ApiError: 404 if unknown; 409 if the report has been requested but not
            yet produced — which is a normal state, not an error, and is the
            reason it is not a 404.
    """
    try:
        parsed = uuid.UUID(report_id)
    except ValueError as error:
        raise ApiError(status_code=404, detail="report_not_found") from error

    row = (
        await session.execute(
            sa.select(Report, Participant.participant_code)
            .join(Participant, Participant.id == Report.participant_id)
            .where(Report.id == parsed)
        )
    ).one_or_none()
    if row is None:
        raise ApiError(status_code=404, detail="report_not_found")

    report, code = row
    if not report.object_key:
        raise ApiError(status_code=409, detail="report_not_ready")

    signed = get_storage().playback_url(report.object_key)

    await audit.record(
        session,
        action=AuditAction.REPORT_VIEW,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="report",
        entity_id=code,
        ip=client_ip(request),
        detail={"locale": report.locale},
    )
    await session.flush()

    return PlaybackUrl(url=signed.url, expires_at=signed.expires_at)


# --- retention ---------------------------------------------------------------


@router.get("/admin/retention", response_model=Paginated[RetentionJobEntry])
async def list_retention_jobs(
    actor: AdminDep,
    session: SessionDep,
    page: Annotated[PageParams, Depends()],
    pending_only: bool = True,
) -> Paginated[RetentionJobEntry]:
    """List scheduled data purges.

    Executed jobs are kept, not deleted. The evidence that data *was* destroyed
    on time is itself something the ethics committee will ask to see, so the
    record outlives what it removed.

    Args:
        actor: the authenticated administrator.
        session: database session.
        page: pagination parameters.
        pending_only: hide jobs already carried out.

    Returns:
        One page of retention jobs.
    """
    del actor
    query = sa.select(RetentionJob, Participant.participant_code).join(
        Participant, Participant.id == RetentionJob.participant_id
    )
    if pending_only:
        query = query.where(RetentionJob.executed_at.is_(None))

    total = (
        await session.execute(sa.select(sa.func.count()).select_from(query.subquery()))
    ).scalar_one()
    rows = (
        await session.execute(
            query.order_by(RetentionJob.scheduled_purge_at)
            .offset(page.offset)
            .limit(page.page_size)
        )
    ).all()

    now = datetime.now(UTC)
    return Paginated[RetentionJobEntry](
        items=[
            RetentionJobEntry(
                id=str(job.id),
                participant_code=code,
                scheduled_purge_at=job.scheduled_purge_at,
                executed_at=job.executed_at,
                # A purge past its date and not yet run is a compliance failure,
                # not a backlog item.
                overdue=job.executed_at is None and as_utc(job.scheduled_purge_at) < now,
                note=job.note,
            )
            for job, code in rows
        ],
        total=int(total),
        page=page.page,
        page_size=page.page_size,
    )
