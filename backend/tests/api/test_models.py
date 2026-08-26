"""Schema invariants.

These tests exist because the clinical safeguards must survive a caller that
gets it wrong. A rating of zero written where a behaviour was masked would look
entirely normal on screen and be clinically false, so the database refuses it.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.ext.asyncio import AsyncSession

from lumasense_api.db.base import Base, enum_column
from lumasense_api.db.models import (
    ClinicalBaseline,
    DomainRatingRecord,
    IdentityVault,
    Participant,
    ProfileDomainResult,
    ProfileResult,
    User,
)
from lumasense_shared import (
    CapabilityFlag,
    Domain,
    ParticipantGroup,
    ParticipantStatus,
    RatingSource,
    Role,
    Timepoint,
    UnratedReason,
)

pytestmark = pytest.mark.laptop_safe

NOW = datetime(2026, 8, 25, 9, 0, tzinfo=UTC)


async def _participant(session: AsyncSession, code: str = "MUL-0001") -> Participant:
    """Insert a minimal participant.

    Args:
        session: the test session.
        code: participant code.

    Returns:
        The persisted participant.
    """
    participant = Participant(
        participant_code=code,
        group=ParticipantGroup.G1,
        status=ParticipantStatus.ACTIVE,
        dob_month_year="2020-04",
        enrolled_on=date(2026, 2, 1),
    )
    session.add(participant)
    await session.flush()
    return participant


# --- the masking safeguard ---------------------------------------------------


@pytest.mark.asyncio
async def test_a_rating_cannot_also_carry_an_unrated_reason(session: AsyncSession) -> None:
    participant = await _participant(session)
    session.add(
        DomainRatingRecord(
            participant_id=participant.id,
            timepoint=Timepoint.BASELINE,
            domain=Domain.REQUESTING,
            rating=0,
            unrated_reason=UnratedReason.MASKED,
            source=RatingSource.SLP,
        )
    )
    with pytest.raises(IntegrityError):
        await session.flush()


@pytest.mark.asyncio
async def test_a_domain_cannot_be_neither_rated_nor_explained(session: AsyncSession) -> None:
    participant = await _participant(session)
    session.add(
        DomainRatingRecord(
            participant_id=participant.id,
            timepoint=Timepoint.BASELINE,
            domain=Domain.RJA,
            rating=None,
            unrated_reason=None,
            source=RatingSource.SLP,
        )
    )
    with pytest.raises(IntegrityError):
        await session.flush()


@pytest.mark.asyncio
async def test_a_masked_domain_is_stored_without_a_score(session: AsyncSession) -> None:
    # The correct shape: no rating, a reason, and the flags that caused it.
    participant = await _participant(session)
    record = DomainRatingRecord(
        participant_id=participant.id,
        timepoint=Timepoint.BASELINE,
        domain=Domain.REQUESTING,
        rating=None,
        unrated_reason=UnratedReason.MASKED,
        source=RatingSource.SLP,
    )
    session.add(record)
    await session.flush()
    assert record.rating is None


@pytest.mark.asyncio
async def test_masked_is_distinguishable_from_thin_evidence(session: AsyncSession) -> None:
    # Two different clinical facts. Collapsing them would tell an SLP to
    # re-record when the behaviour is not assessable at all.
    participant = await _participant(session)
    session.add_all(
        [
            DomainRatingRecord(
                participant_id=participant.id,
                timepoint=Timepoint.BASELINE,
                domain=Domain.REQUESTING,
                rating=None,
                unrated_reason=UnratedReason.MASKED,
                source=RatingSource.SLP,
            ),
            DomainRatingRecord(
                participant_id=participant.id,
                timepoint=Timepoint.BASELINE,
                domain=Domain.RJA,
                rating=None,
                unrated_reason=UnratedReason.INSUFFICIENT_EVIDENCE,
                source=RatingSource.SLP,
            ),
        ]
    )
    await session.flush()
    rows = (await session.execute(sa.select(DomainRatingRecord.unrated_reason))).scalars().all()
    assert set(rows) == {UnratedReason.MASKED, UnratedReason.INSUFFICIENT_EVIDENCE}


@pytest.mark.asyncio
async def test_a_masked_profile_domain_carries_no_confidence(session: AsyncSession) -> None:
    participant = await _participant(session)
    profile = ProfileResult(
        participant_id=participant.id,
        capability_flags={},
        model_version="test",
        mode="mock",
        disclaimer="x",
    )
    profile.domains.append(
        ProfileDomainResult(
            domain=Domain.REQUESTING,
            rating=None,
            confidence=0.8,
            unrated_reason=UnratedReason.MASKED,
        )
    )
    session.add(profile)
    with pytest.raises(IntegrityError):
        await session.flush()


# --- scale bounds ------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("rating", [-1, 4, 99])
async def test_domain_ratings_outside_the_scale_are_rejected(
    session: AsyncSession, rating: int
) -> None:
    participant = await _participant(session)
    session.add(
        DomainRatingRecord(
            participant_id=participant.id,
            timepoint=Timepoint.BASELINE,
            domain=Domain.SHARING,
            rating=rating,
            source=RatingSource.SLP,
        )
    )
    with pytest.raises(IntegrityError):
        await session.flush()


@pytest.mark.asyncio
async def test_overall_level_outside_one_to_five_is_rejected(session: AsyncSession) -> None:
    participant = await _participant(session)
    profile = ProfileResult(
        participant_id=participant.id,
        overall_level=6,
        capability_flags={},
        model_version="test",
        mode="mock",
        disclaimer="x",
    )
    session.add(profile)
    with pytest.raises(IntegrityError):
        await session.flush()


# --- enums -------------------------------------------------------------------


def test_enum_columns_store_the_spec_value_not_the_member_name() -> None:
    # `requesting`, not `REQUESTING`. Every other language binding in the repo
    # uses the value, and a mismatch here would break them all silently.
    column = enum_column(Domain)
    assert "requesting" in column.enums
    assert "REQUESTING" not in column.enums


def test_enum_columns_carry_a_check_constraint() -> None:
    # SQLAlchemy defaults this off, which would leave a bare VARCHAR that
    # validates nothing.
    assert enum_column(Domain).create_constraint is True


@pytest.mark.asyncio
async def test_an_unknown_enum_value_is_rejected(session: AsyncSession) -> None:
    with pytest.raises((IntegrityError, StatementError, LookupError, ValueError)):
        session.add(
            User(
                email="x@niepmd.example",
                name="X",
                role="dentist",
                password_hash="not-a-real-hash",  # noqa: S106
            )
        )
        await session.flush()


# --- structure ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_withdrawal_requires_a_timestamp(session: AsyncSession) -> None:
    session.add(
        Participant(
            participant_code="MUL-0099",
            group=ParticipantGroup.G1,
            status=ParticipantStatus.WITHDRAWN,
            dob_month_year="2020-04",
            enrolled_on=date(2026, 2, 1),
            withdrawn_at=None,
        )
    )
    with pytest.raises(IntegrityError):
        await session.flush()


@pytest.mark.asyncio
async def test_participant_codes_are_unique(session: AsyncSession) -> None:
    await _participant(session, "MUL-0001")
    session.add(
        Participant(
            participant_code="MUL-0001",
            group=ParticipantGroup.G1,
            status=ParticipantStatus.ACTIVE,
            dob_month_year="2020-05",
            enrolled_on=date(2026, 2, 1),
        )
    )
    with pytest.raises(IntegrityError):
        await session.flush()


@pytest.mark.asyncio
async def test_one_identity_row_per_participant(session: AsyncSession) -> None:
    participant = await _participant(session)
    session.add_all(
        [
            IdentityVault(participant_id=participant.id, child_name="A", guardian_name="B"),
            IdentityVault(participant_id=participant.id, child_name="C", guardian_name="D"),
        ]
    )
    with pytest.raises(IntegrityError):
        await session.flush()


@pytest.mark.asyncio
async def test_identity_columns_round_trip_through_encryption(session: AsyncSession) -> None:
    participant = await _participant(session)
    session.add(
        IdentityVault(
            participant_id=participant.id,
            child_name="Aarav Krishnan",
            guardian_name="Meena Krishnan",
        )
    )
    await session.flush()
    session.expunge_all()

    query = sa.select(IdentityVault).where(IdentityVault.participant_id == participant.id)
    loaded = (await session.execute(query)).scalar_one()
    assert loaded.child_name == "Aarav Krishnan"

    # And what is actually on disk is not the name.
    raw: object = (
        await session.execute(
            sa.select(sa.column("child_name")).select_from(sa.table("identity_vault"))
        )
    ).scalar_one()
    assert "Aarav" not in str(raw)


def test_no_clinical_table_stores_a_direct_identifier() -> None:
    # Names live in identity_vault and nowhere else. A stray `child_name` on a
    # clinical table would defeat the pseudonymisation entirely.
    identifier_columns = {"child_name", "guardian_name", "guardian_phone", "address"}
    for name, table in Base.metadata.tables.items():
        if name == "identity_vault":
            continue
        assert not (identifier_columns & set(table.columns.keys())), name


def test_every_capability_flag_has_a_baseline_column() -> None:
    columns = set(ClinicalBaseline.__table__.columns.keys())
    for flag in CapabilityFlag:
        assert flag.value in columns, flag.value


def test_capability_flags_helper_returns_every_flag() -> None:
    baseline = ClinicalBaseline(
        age_months=54,
        diagnosis_group=ParticipantGroup.G1,
        pointing_possible=False,
        reaching_possible=True,
        upper_limb_restricted=True,
        vision_adequate=True,
        hearing_adequate=True,
        uses_aac=False,
    )
    flags = baseline.capability_flags()
    assert set(flags) == {flag.value for flag in CapabilityFlag}
    assert flags["pointing_possible"] is False
    assert flags["upper_limb_restricted"] is True


def test_every_table_has_a_primary_key() -> None:
    for name, table in Base.metadata.tables.items():
        assert table.primary_key.columns, name


def test_roles_match_the_shared_spec() -> None:
    stored = set(enum_column(Role).enums)
    assert stored == {role.value for role in Role}


def test_uuid_primary_keys_are_generated_client_side() -> None:
    # The pipeline builds an object graph and references rows before flushing.
    participant = Participant(
        participant_code="MUL-0001",
        group=ParticipantGroup.G1,
        status=ParticipantStatus.ACTIVE,
        dob_month_year="2020-04",
        enrolled_on=date(2026, 2, 1),
    )
    generated = Participant.__table__.c.id.default
    assert generated is not None
    assert isinstance(generated.arg(None), uuid.UUID)
    assert participant.participant_code == "MUL-0001"
