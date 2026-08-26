"""Domain ratings and the overall communication level.

Two rules from the clinical model are enforced here rather than trusted:

**A behaviour that is not physically demonstrable is never scored.** If every
feature for a domain is masked by the participant's capability flags, a numeric
rating for it is rejected — including a zero, which is the version of this
mistake that looks entirely normal on screen.

**The overall level is not an average of the domains.** The API neither computes
it nor offers a default. It is a separate clinical judgement, submitted
separately, and a rationale is invited precisely because it cannot be read off
the six numbers above it.
"""

from __future__ import annotations

from datetime import UTC, datetime

import sqlalchemy as sa
from fastapi import APIRouter, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from lumasense_api.api.deps import ClinicalDep, ClinicianDep, SessionDep, client_ip
from lumasense_api.api.errors import ApiError
from lumasense_api.db.models import DomainRatingRecord, OverallLevelRecord, Participant
from lumasense_api.schemas.clinical import (
    DomainEvidenceInfo,
    DomainRatingEntry,
    OverallLevelEntry,
    OverallLevelIn,
    ParticipantRatings,
    RatingsAtTimepoint,
    RatingsSubmission,
)
from lumasense_api.services import audit
from lumasense_api.services.masking import evidence_for, profile_from_flags
from lumasense_shared import CapabilityFlag, Domain, RatingSource, Timepoint, UnratedReason
from lumasense_shared.generated.constants import AuditAction
from lumasense_shared.masking import describe_masked_flags

router = APIRouter(prefix="/participants", tags=["clinical"])


async def _participant(session: AsyncSession, code: str) -> Participant:
    """Load a participant with everything the rating views need.

    Args:
        session: database session.
        code: the participant code.

    Returns:
        The participant.

    Raises:
        ApiError: 404 if no participant has that code.
    """
    participant = (
        await session.execute(
            sa.select(Participant)
            .where(Participant.participant_code == code.upper())
            .options(
                selectinload(Participant.baseline),
                selectinload(Participant.domain_ratings).selectinload(DomainRatingRecord.rated_by),
                selectinload(Participant.overall_levels).selectinload(OverallLevelRecord.rated_by),
            )
        )
    ).scalar_one_or_none()
    if participant is None:
        raise ApiError(status_code=404, detail="participant_not_found")
    return participant


def _masking_flags(flags: dict[str, bool]) -> list[str]:
    """Return the capability flags currently causing masking.

    Args:
        flags: the participant's six flags.

    Returns:
        The flag names responsible. ``upper_limb_restricted`` masks when true;
        the rest mask when false; ``uses_aac`` never masks.
    """
    responsible: list[str] = []
    for flag in CapabilityFlag:
        if flag is CapabilityFlag.USES_AAC:
            continue
        value = flags.get(flag.value, True)
        masks = value if flag is CapabilityFlag.UPPER_LIMB_RESTRICTED else not value
        if masks:
            responsible.append(flag.value)
    return responsible


def _evidence(participant: Participant) -> list[DomainEvidenceInfo]:
    """Build the per-domain evidence view.

    Args:
        participant: the participant, with their baseline loaded.

    Returns:
        One entry per domain, in the spec's fixed order.
    """
    flags = participant.baseline.capability_flags() if participant.baseline else {}
    responsible = _masking_flags(flags)
    return [
        DomainEvidenceInfo(
            domain=item.domain,
            total_features=item.total_features,
            available_features=item.available_features,
            coverage=round(item.coverage, 4),
            fully_masked=item.fully_masked,
            sufficient_for_automatic_rating=item.sufficient_for_automatic_rating,
            would_be_unrated_as=item.unrated_reason,
            masked_by=responsible if item.masked_features else [],
        )
        for item in evidence_for(profile_from_flags(flags)).values()
    ]


def _entry(record: DomainRatingRecord) -> DomainRatingEntry:
    """Render a stored rating.

    Args:
        record: the database row.

    Returns:
        The response entry.
    """
    return DomainRatingEntry(
        domain=record.domain,
        rating=record.rating,
        unrated_reason=record.unrated_reason,
        source=record.source,
        rated_by=record.rated_by.name if record.rated_by else None,
        rated_at=record.rated_at,
        notes=record.notes,
    )


def _timepoint_view(participant: Participant, timepoint: Timepoint) -> RatingsAtTimepoint:
    """Assemble one timepoint's ratings and overall level.

    Args:
        participant: the participant.
        timepoint: which timepoint.

    Returns:
        The view for that timepoint.
    """
    records = [r for r in participant.domain_ratings if r.timepoint == timepoint]
    overall = next((o for o in participant.overall_levels if o.timepoint == timepoint), None)
    by_domain = {r.domain: r for r in records}
    return RatingsAtTimepoint(
        timepoint=timepoint,
        # Fixed domain order, always. A clinician comparing two participants
        # side by side must not have to check which row is which.
        ratings=[_entry(by_domain[d]) for d in Domain if d in by_domain],
        overall_level=overall.level if overall else None,
        overall_source=overall.source if overall else None,
        rated_at=max((r.rated_at for r in records if r.rated_at), default=None),
    )


@router.get("/{code}/ratings", response_model=ParticipantRatings)
async def get_ratings(code: str, actor: ClinicalDep, session: SessionDep) -> ParticipantRatings:
    """Return a participant's ratings across every timepoint.

    Args:
        code: the participant code.
        actor: the authenticated caller.
        session: database session.

    Returns:
        Ratings by timepoint, plus the masking context that explains any gaps.
    """
    del actor
    participant = await _participant(session, code)
    return ParticipantRatings(
        participant_code=participant.participant_code,
        timepoints=[_timepoint_view(participant, tp) for tp in Timepoint],
        evidence=_evidence(participant),
    )


@router.put("/{code}/ratings/{timepoint}", response_model=RatingsAtTimepoint)
async def submit_ratings(
    code: str,
    timepoint: Timepoint,
    payload: RatingsSubmission,
    actor: ClinicianDep,
    request: Request,
    session: SessionDep,
) -> RatingsAtTimepoint:
    """Record or replace an SLP's domain ratings for one timepoint.

    Args:
        code: the participant code.
        timepoint: baseline, m6 or m12.
        payload: the ratings.
        actor: the authenticated clinician.
        request: the incoming request.
        session: database session.

    Returns:
        The timepoint as it now stands.

    Raises:
        ApiError: 409 if a numeric rating is given for a domain that is not
            physically demonstrable for this child.
    """
    participant = await _participant(session, code)
    flags = participant.baseline.capability_flags() if participant.baseline else {}
    evidence = evidence_for(profile_from_flags(flags))

    for entry in payload.ratings:
        item = evidence[entry.domain]
        if entry.rating is not None and item.fully_masked:
            # The safeguard. Not physically demonstrable means not scoreable —
            # by a model or by a clinician, and a zero least of all.
            raise ApiError(
                status_code=409,
                detail="domain_not_demonstrable",
                code=entry.domain.value,
            )

    now = datetime.now(UTC)
    existing = {
        r.domain: r
        for r in participant.domain_ratings
        if r.timepoint == timepoint and r.source is RatingSource.SLP
    }

    for entry in payload.ratings:
        record = existing.get(entry.domain)
        if record is None:
            record = DomainRatingRecord(
                participant_id=participant.id,
                timepoint=timepoint,
                domain=entry.domain,
                source=RatingSource.SLP,
            )
            session.add(record)
            participant.domain_ratings.append(record)
        record.rating = entry.rating
        record.unrated_reason = entry.unrated_reason
        record.notes = entry.notes
        record.rated_by_id = actor.id
        record.rated_at = now

    await audit.record(
        session,
        action=AuditAction.RATING_EDIT if existing else AuditAction.RATING_CREATE,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="participant",
        entity_id=participant.participant_code,
        ip=client_ip(request),
        detail={
            "timepoint": timepoint.value,
            "domains": len(payload.ratings),
            "unrated": sum(1 for e in payload.ratings if e.rating is None),
        },
    )

    await session.flush()
    await session.refresh(participant)
    return _timepoint_view(await _participant(session, code), timepoint)


@router.put(
    "/{code}/overall-level/{timepoint}",
    response_model=OverallLevelEntry,
    status_code=status.HTTP_200_OK,
)
async def submit_overall_level(
    code: str,
    timepoint: Timepoint,
    payload: OverallLevelIn,
    actor: ClinicianDep,
    request: Request,
    session: SessionDep,
) -> OverallLevelEntry:
    """Record the overall communication level for one timepoint.

    Deliberately a separate endpoint from the domain ratings, and deliberately
    not derived from them. Submitting the six domains does not produce a level,
    and submitting a level does not require the six domains.

    Args:
        code: the participant code.
        timepoint: baseline, m6 or m12.
        payload: the level and its rationale.
        actor: the authenticated clinician.
        request: the incoming request.
        session: database session.

    Returns:
        The recorded level.
    """
    participant = await _participant(session, code)
    now = datetime.now(UTC)

    record = next(
        (
            o
            for o in participant.overall_levels
            if o.timepoint == timepoint and o.source is RatingSource.SLP
        ),
        None,
    )
    created = record is None
    if record is None:
        record = OverallLevelRecord(
            participant_id=participant.id,
            timepoint=timepoint,
            source=RatingSource.SLP,
            level=payload.level,
        )
        session.add(record)
    record.level = payload.level
    record.rationale = payload.rationale
    record.rated_by_id = actor.id
    record.rated_at = now

    await audit.record(
        session,
        action=(AuditAction.OVERALL_LEVEL_CREATE if created else AuditAction.OVERALL_LEVEL_EDIT),
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="participant",
        entity_id=participant.participant_code,
        ip=client_ip(request),
        detail={"timepoint": timepoint.value, "level": payload.level},
    )
    await session.flush()

    return OverallLevelEntry(
        level=record.level,
        source=record.source,
        rated_by=actor.user.name,
        rated_at=record.rated_at,
        rationale=record.rationale,
    )


@router.get("/{code}/masking", response_model=list[DomainEvidenceInfo])
async def get_masking(
    code: str, actor: ClinicalDep, session: SessionDep
) -> list[DomainEvidenceInfo]:
    """Explain what this participant's capability flags exclude, and why.

    Args:
        code: the participant code.
        actor: the authenticated caller.
        session: database session.

    Returns:
        Per-domain evidence, for the capability notice on the Profile tab.
    """
    del actor
    return _evidence(await _participant(session, code))


@router.get("/{code}/masking/explanation", response_model=dict[str, str])
async def get_masking_explanation(
    code: str, actor: ClinicalDep, session: SessionDep
) -> dict[str, str]:
    """Return the plain-language reason this participant has anything masked.

    Uses the spec's ``masked_reason`` wording, which states the physical
    limitation and never implies absent or reduced communication. The labels
    would read as a contradiction here — "Pointing is physically possible" as
    the reason something was excluded — so they are not used.

    Args:
        code: the participant code.
        actor: the authenticated caller.
        session: database session.

    Returns:
        A single ``reason`` entry, empty when nothing is masked.
    """
    del actor
    participant = await _participant(session, code)
    flags = participant.baseline.capability_flags() if participant.baseline else {}
    responsible = [CapabilityFlag(name) for name in _masking_flags(flags)]
    return {"reason": describe_masked_flags(responsible) if responsible else ""}


#: Re-exported so the router module reads as the full clinical surface.
__all__ = ["UnratedReason", "router"]
