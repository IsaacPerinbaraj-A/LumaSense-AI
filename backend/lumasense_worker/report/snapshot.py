"""Assembling what a Communication Report contains.

Separated from rendering on purpose. Everything clinical is decided here, in
plain Python over stored rows, and can be tested on a laptop with no PDF engine
installed. ``render.py`` only turns this into pages.

The snapshot is stored alongside the PDF, so a report can be re-rendered exactly
as it was issued even after ratings are edited or a model is retrained. What a
family was handed stays reconstructable.

.. warning::

   The rule that sorts domains into strengths, areas requiring support and
   intervention priorities is **provisional** — the build spec names the three
   lists and the verbatim heading above them, but not the thresholds. The values
   here are conservative placeholders recorded as an open question in
   ``docs/CLINICAL_DECISIONS.md``; NIEPMD must confirm them before any report
   reaches a family.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Session

from lumasense_api.db.models import (
    DomainRatingRecord,
    OverallLevelRecord,
    Participant,
    PredictionResult,
    ProfileDomainResult,
    ProfileResult,
    RecordingSession,
)
from lumasense_shared.generated.constants import (
    DOMAIN_ORDER,
    CapabilityFlag,
    Domain,
    DomainRating,
    OverallLevel,
    RatingSource,
    Timepoint,
)
from lumasense_shared.schemas import (
    CapabilityFlagSet,
    DomainProfileResult,
    DomainRatingEntry,
    DomainRatingSet,
    ExplanationFactor,
    OverallLevelEntry,
    ReportSnapshot,
)
from lumasense_shared.schemas.results import (
    DomainImprovementProbability,
)
from lumasense_shared.schemas.results import (
    PredictionResult as PredictionPayload,
)
from lumasense_shared.schemas.results import (
    ProfileResult as ProfilePayload,
)

#: At or above this rating a domain is reported as a strength. PROVISIONAL —
#: see the module warning. Set at the top of the 0-3 scale rather than the
#: middle: calling a 2 a strength on a report a family keeps is a claim the
#: evidence does not obviously support.
STRENGTH_MIN_RATING = 3

#: At or below this rating a domain is reported as requiring support.
#: PROVISIONAL. A rating of 2 is deliberately in neither list.
SUPPORT_MAX_RATING = 1


class SnapshotUnavailableError(RuntimeError):
    """There is not enough stored material to render a report."""


def build_snapshot(session: Session, participant_id: uuid.UUID) -> ReportSnapshot:
    """Assemble the report content for a participant's latest profile.

    Args:
        session: the open transaction.
        participant_id: whose report.

    Returns:
        The snapshot.

    Raises:
        SnapshotUnavailableError: if the participant has no profile yet. A
            report with no findings is not a shorter report, it is a misleading
            one.
    """
    participant = session.get(Participant, participant_id)
    if participant is None:
        message = "the participant no longer exists"
        raise SnapshotUnavailableError(message)

    profile = session.scalars(
        sa.select(ProfileResult)
        .where(ProfileResult.participant_id == participant_id)
        .order_by(ProfileResult.created_at.desc())
        .limit(1)
    ).first()
    if profile is None:
        message = "the participant has no profile to report"
        raise SnapshotUnavailableError(message)

    timepoint = _timepoint_of(session, profile)
    payload = _profile_payload(participant.participant_code, profile)

    strengths, areas = _sort_domains(payload.domains)

    return ReportSnapshot(
        participant_code=participant.participant_code,
        generated_at=datetime.now(UTC),
        timepoint=timepoint,
        slp_ratings=_slp_ratings(session, participant_id, timepoint),
        slp_overall_level=_slp_overall(session, participant_id, timepoint),
        profile=payload,
        predictions=_predictions(session, participant.participant_code, participant_id),
        strengths=strengths,
        areas_requiring_support=areas,
        # The same domains as the areas requiring support, under the verbatim
        # heading. Deliberately not a different, cleverer list: the heading says
        # these are for SLP review, and inventing a separate ranking would make
        # the report look more prescriptive than it is entitled to be.
        intervention_priorities=areas,
    )


def _sort_domains(
    domains: tuple[DomainProfileResult, ...],
) -> tuple[tuple[Domain, ...], tuple[Domain, ...]]:
    """Split rated domains into strengths and areas requiring support.

    A domain with no rating appears in **neither** list, whatever the reason it
    was not rated. Masking means the child could not physically demonstrate the
    behaviour, and listing that as an area requiring support would turn a
    safeguard into a deficit on a document a family keeps (build spec 2.6).
    Insufficient evidence means nobody knows yet, which is also not a finding.

    Args:
        domains: the profile's six domain results.

    Returns:
        ``(strengths, areas_requiring_support)``, both in canonical domain order.
    """
    strengths: list[Domain] = []
    areas: list[Domain] = []
    by_domain = {result.domain: result for result in domains}

    for domain in DOMAIN_ORDER:
        result = by_domain.get(domain)
        if result is None or result.rating is None:
            continue
        if result.rating >= STRENGTH_MIN_RATING:
            strengths.append(domain)
        elif result.rating <= SUPPORT_MAX_RATING:
            areas.append(domain)

    return tuple(strengths), tuple(areas)


def _timepoint_of(session: Session, profile: ProfileResult) -> Timepoint:
    """Which timepoint a profile describes.

    Args:
        session: the open transaction.
        profile: the stored profile.

    Returns:
        The recording session's timepoint, defaulting to baseline when the
        profile is not linked to one.
    """
    if profile.session_id is None:
        return Timepoint.BASELINE
    recording_session = session.get(RecordingSession, profile.session_id)
    return recording_session.timepoint if recording_session else Timepoint.BASELINE


def _profile_payload(participant_code: str, profile: ProfileResult) -> ProfilePayload:
    """Rebuild the validated profile payload from stored rows.

    Args:
        participant_code: the pseudonymous code.
        profile: the stored profile with its domain rows loaded.

    Returns:
        The payload.
    """
    # Stored as plain integers; the payload requires the validated scale. The
    # conversion is the check: a level outside 1-5 raises here rather than
    # reaching a report as a number nobody can interpret.
    band: tuple[OverallLevel, OverallLevel] | None = None
    if profile.overall_lower is not None and profile.overall_upper is not None:
        band = (OverallLevel(profile.overall_lower), OverallLevel(profile.overall_upper))

    by_domain = {row.domain: row for row in profile.domains}
    domains = tuple(
        _domain_payload(by_domain[domain]) for domain in DOMAIN_ORDER if domain in by_domain
    )

    return ProfilePayload(
        participant_code=participant_code,
        domains=domains,
        overall_level=(
            None if profile.overall_level is None else OverallLevel(profile.overall_level)
        ),
        overall_confidence=profile.overall_confidence,
        overall_uncertainty_band=band,
        capability_flags=CapabilityFlagSet.model_validate(profile.capability_flags),
        model_version=profile.model_version,
        mode=str(profile.mode),
        created_at=profile.created_at,
    )


def _domain_payload(row: ProfileDomainResult) -> DomainProfileResult:
    """Convert one stored domain row into its validated payload.

    Args:
        row: the stored row.

    Returns:
        The payload. A stored rating is converted to the 0-3 scale rather than
        passed through as an integer, so a value outside it raises here instead
        of reaching a report as a number nobody can interpret.
    """
    return DomainProfileResult(
        domain=row.domain,
        rating=None if row.rating is None else DomainRating(row.rating),
        confidence=row.confidence,
        unrated_reason=row.unrated_reason,
        masked_by=tuple(CapabilityFlag(flag) for flag in row.masked_by),
        masked_feature_keys=tuple(row.masked_feature_keys),
        explanation=tuple(ExplanationFactor.model_validate(f) for f in row.explanation),
    )


def _slp_ratings(
    session: Session,
    participant_id: uuid.UUID,
    timepoint: Timepoint,
) -> DomainRatingSet | None:
    """The clinician's own ratings, when all six exist.

    A partial set is reported as no set at all. ``DomainRatingSet`` requires all
    six domains by construction, and showing five next to an AI profile covering
    six invites reading the gap as agreement.

    Args:
        session: the open transaction.
        participant_id: whose ratings.
        timepoint: which timepoint.

    Returns:
        The complete set, or ``None``.
    """
    rows = session.scalars(
        sa.select(DomainRatingRecord).where(
            DomainRatingRecord.participant_id == participant_id,
            DomainRatingRecord.timepoint == timepoint,
            DomainRatingRecord.source == RatingSource.SLP,
        )
    ).all()

    by_domain = {row.domain: row for row in rows}
    if any(domain not in by_domain or by_domain[domain].rating is None for domain in DOMAIN_ORDER):
        return None

    return DomainRatingSet(
        timepoint=timepoint,
        ratings=tuple(
            DomainRatingEntry(
                domain=domain,
                # Checked non-null immediately above; a masked domain would have
                # sent us down the `None` branch already.
                rating=by_domain[domain].rating,  # type: ignore[arg-type]
                source=RatingSource.SLP,
                rated_at=by_domain[domain].rated_at,
            )
            for domain in DOMAIN_ORDER
        ),
    )


def _slp_overall(
    session: Session,
    participant_id: uuid.UUID,
    timepoint: Timepoint,
) -> OverallLevelEntry | None:
    """The clinician's overall communication level, if recorded.

    Args:
        session: the open transaction.
        participant_id: whose level.
        timepoint: which timepoint.

    Returns:
        The entry, or ``None``.
    """
    row = session.scalars(
        sa.select(OverallLevelRecord)
        .where(
            OverallLevelRecord.participant_id == participant_id,
            OverallLevelRecord.timepoint == timepoint,
            OverallLevelRecord.source == RatingSource.SLP,
        )
        .order_by(OverallLevelRecord.created_at.desc())
        .limit(1)
    ).first()
    if row is None:
        return None
    return OverallLevelEntry(
        timepoint=timepoint,
        level=OverallLevel(row.level),
        source=RatingSource.SLP,
        rated_at=row.rated_at,
    )


def _predictions(
    session: Session,
    participant_code: str,
    participant_id: uuid.UUID,
) -> tuple[PredictionPayload, ...]:
    """The most recent prognosis at each horizon.

    Args:
        session: the open transaction.
        participant_code: the pseudonymous code.
        participant_id: whose predictions.

    Returns:
        One payload per horizon that has been computed, newest first per horizon.
    """
    rows = session.scalars(
        sa.select(PredictionResult)
        .where(PredictionResult.participant_id == participant_id)
        .order_by(PredictionResult.horizon, PredictionResult.created_at.desc())
    ).all()

    seen: set[str] = set()
    payloads: list[PredictionPayload] = []
    for row in rows:
        if str(row.horizon) in seen:
            continue
        seen.add(str(row.horizon))
        by_domain = {domain.domain: domain for domain in row.domains}
        if any(domain not in by_domain for domain in DOMAIN_ORDER):
            # The payload requires all six. A partial prediction row is a bug
            # upstream; leaving it out of the report is safer than rendering
            # half a prognosis.
            continue
        payloads.append(
            PredictionPayload(
                participant_code=participant_code,
                horizon=row.horizon,
                p_improve_overall=row.p_improve_overall,
                overall_lower=row.overall_lower,
                overall_upper=row.overall_upper,
                domains=tuple(
                    DomainImprovementProbability(
                        domain=domain,
                        probability=by_domain[domain].probability,
                        lower=by_domain[domain].lower,
                        upper=by_domain[domain].upper,
                        masked_by=tuple(
                            CapabilityFlag(flag) for flag in by_domain[domain].masked_by
                        ),
                        at_ceiling=by_domain[domain].at_ceiling,
                    )
                    for domain in DOMAIN_ORDER
                ),
                model_version=row.model_version,
                mode=str(row.mode),
                created_at=row.created_at,
            )
        )
    return tuple(payloads)
