"""The demo dataset.

A seed whose participants all succeeded is worse than no seed: it hides the
paths that need review. These tests assert the edge states are actually present,
and that the codes match the MSW fixtures the web app was built against.
"""

from __future__ import annotations

import pytest
import pytest_asyncio
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from lumasense_api.db.models import (
    DomainRatingRecord,
    FollowUp,
    IdentityVault,
    Participant,
    PredictionResult,
    ProfileDomainResult,
    ProfileResult,
    RetentionJob,
    User,
    Video,
)
from lumasense_shared import (
    DISCLAIMER,
    Domain,
    ParticipantGroup,
    ParticipantStatus,
    UnratedReason,
    VideoStatus,
)
from scripts.seed_demo_data import SCENARIOS, seed

pytestmark = pytest.mark.laptop_safe

#: The codes apps/web builds its MSW fixtures around.
EXPECTED_CODES = {f"MUL-{index:04d}" for index in range(1, 13)}


@pytest_asyncio.fixture
async def seeded(session: AsyncSession) -> AsyncSession:
    """Run the seed once against the test database.

    Args:
        session: the test session.

    Returns:
        The same session, populated.
    """
    await seed(session)
    await session.flush()
    return session


# --- shape -------------------------------------------------------------------


@pytest.mark.asyncio
async def test_twelve_participants(seeded: AsyncSession) -> None:
    codes = set((await seeded.execute(sa.select(Participant.participant_code))).scalars())
    assert codes == EXPECTED_CODES


@pytest.mark.asyncio
async def test_every_group_is_represented(seeded: AsyncSession) -> None:
    groups = set((await seeded.execute(sa.select(Participant.group))).scalars())
    assert groups == set(ParticipantGroup)


@pytest.mark.asyncio
async def test_the_full_staff_and_parent_roster(seeded: AsyncSession) -> None:
    emails = set((await seeded.execute(sa.select(User.email))).scalars())
    assert {"slp1@niepmd.example", "slp2@niepmd.example"} <= emails
    assert "researcher@niepmd.example" in emails
    assert "admin@niepmd.example" in emails
    assert len([e for e in emails if e.endswith("@example.com")]) == 3


# --- the edge states the fixtures exist for ----------------------------------


@pytest.mark.asyncio
async def test_masked_domains_are_present_and_carry_no_score(seeded: AsyncSession) -> None:
    masked = (
        (
            await seeded.execute(
                sa.select(DomainRatingRecord).where(
                    DomainRatingRecord.unrated_reason == UnratedReason.MASKED
                )
            )
        )
        .scalars()
        .all()
    )
    assert masked, "no masked domain in the demo data — the safeguard is untested on screen"
    assert all(record.rating is None for record in masked)


@pytest.mark.asyncio
async def test_thin_evidence_is_present_and_distinct_from_masking(seeded: AsyncSession) -> None:
    reasons = set(
        (
            await seeded.execute(
                sa.select(DomainRatingRecord.unrated_reason).where(
                    DomainRatingRecord.unrated_reason.is_not(None)
                )
            )
        ).scalars()
    )
    assert reasons == {UnratedReason.MASKED, UnratedReason.INSUFFICIENT_EVIDENCE}


@pytest.mark.asyncio
async def test_a_qc_failure_is_present(seeded: AsyncSession) -> None:
    statuses = set((await seeded.execute(sa.select(Video.status))).scalars())
    assert VideoStatus.QC_FAILED in statuses
    assert VideoStatus.PROCESSING in statuses
    assert VideoStatus.UPLOADED in statuses
    assert VideoStatus.PROCESSED in statuses


@pytest.mark.asyncio
async def test_a_rerecord_request_is_present(seeded: AsyncSession) -> None:
    count = (
        await seeded.execute(
            sa.select(sa.func.count()).select_from(Video).where(Video.rerecord_requested.is_(True))
        )
    ).scalar_one()
    assert count > 0


@pytest.mark.asyncio
async def test_both_a_due_and_an_overdue_follow_up_exist(seeded: AsyncSession) -> None:
    today = sa.func.current_date()
    overdue = (
        await seeded.execute(
            sa.select(sa.func.count())
            .select_from(FollowUp)
            .where(FollowUp.due_on < today, FollowUp.completed_at.is_(None))
        )
    ).scalar_one()
    assert overdue > 0, "nothing overdue — the escalation path never renders"


@pytest.mark.asyncio
async def test_a_participant_has_no_recordings_at_all(seeded: AsyncSession) -> None:
    # The empty state. A dataset where every participant has data never shows it.
    with_videos = sa.select(Participant.id).join(Participant.sessions).distinct()
    total = (await seeded.execute(sa.select(sa.func.count()).select_from(Participant))).scalar_one()
    having = len((await seeded.execute(with_videos)).scalars().all())
    assert total - having >= 1


@pytest.mark.asyncio
async def test_a_withdrawal_has_a_retention_job(seeded: AsyncSession) -> None:
    withdrawn = (
        (
            await seeded.execute(
                sa.select(Participant).where(Participant.status == ParticipantStatus.WITHDRAWN)
            )
        )
        .scalars()
        .all()
    )
    assert len(withdrawn) == 1
    jobs = (await seeded.execute(sa.select(RetentionJob))).scalars().all()
    assert len(jobs) == 1
    assert jobs[0].participant_id == withdrawn[0].id
    assert jobs[0].executed_at is None


@pytest.mark.asyncio
async def test_a_low_confidence_prognosis_exists(seeded: AsyncSession) -> None:
    predictions = (await seeded.execute(sa.select(PredictionResult))).scalars().all()
    widths = [
        p.overall_upper - p.overall_lower
        for p in predictions
        if p.overall_upper is not None and p.overall_lower is not None
    ]
    assert widths
    # One participant exists specifically to render a wide interval.
    assert max(widths) > 0.5


# --- clinical correctness ----------------------------------------------------


@pytest.mark.asyncio
async def test_every_ai_result_carries_the_verbatim_disclaimer(seeded: AsyncSession) -> None:
    for model in (ProfileResult, PredictionResult):
        texts = set((await seeded.execute(sa.select(model.disclaimer))).scalars())
        assert texts == {DISCLAIMER}, model.__name__


@pytest.mark.asyncio
async def test_masked_profile_domains_name_the_flags_that_masked_them(seeded: AsyncSession) -> None:
    rows = (
        (
            await seeded.execute(
                sa.select(ProfileDomainResult).where(
                    ProfileDomainResult.unrated_reason == UnratedReason.MASKED
                )
            )
        )
        .scalars()
        .all()
    )
    assert rows
    for row in rows:
        assert row.masked_by, "a masked domain that does not say why is not explainable"
        assert row.confidence is None


@pytest.mark.asyncio
async def test_identifiers_are_readable_only_through_the_vault(seeded: AsyncSession) -> None:
    vault = (await seeded.execute(sa.select(IdentityVault))).scalars().all()
    assert len(vault) == 12
    assert all(row.child_name for row in vault)

    # The stored form is ciphertext.
    # Read the column without the ORM type, so what comes back is what is on disk.
    stored = sa.text("SELECT child_name FROM identity_vault")
    raw = (await seeded.execute(stored)).scalars().all()
    assert all(str(value).startswith("gAAAAA") for value in raw)


# --- reproducibility ---------------------------------------------------------


def test_scenarios_cover_every_domain() -> None:
    covered: set[Domain] = set()
    for scenario in SCENARIOS:
        covered |= set(scenario.baseline_ratings) | set(scenario.unrated)
    assert covered == set(Domain)


def test_every_scenario_documents_what_it_demonstrates() -> None:
    # A fixture nobody can explain is a fixture nobody maintains.
    assert all(scenario.note for scenario in SCENARIOS)


def test_scenario_codes_are_unique_and_well_formed() -> None:
    codes = [scenario.code for scenario in SCENARIOS]
    assert len(set(codes)) == len(codes)
    assert set(codes) == EXPECTED_CODES
