"""What goes on a report, and what must never go on one.

This document leaves the building. A clinician downloads it, and a family may
keep it. Everything here is about the difference between a report that is honest
about what the system does not know and one that quietly fills the gap in.

WeasyPrint is not installed on the development laptop, so the PDF itself is not
produced here. It does not need to be: every clinical rule lives in
:func:`~lumasense_worker.report.render.build_html`, which is pure.
"""

from __future__ import annotations

import re

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from lumasense_api.db.models import Participant, Report
from lumasense_shared.generated.constants import (
    DISCLAIMER,
    DOMAIN_ORDER,
    INTERVENTION_PRIORITIES_TITLE,
    Activity,
    JobStatus,
)
from lumasense_worker.report.render import build_html, content_digest
from lumasense_worker.report.snapshot import (
    SnapshotUnavailableError,
    build_snapshot,
)
from lumasense_worker.steps import profiling as profile_step
from lumasense_worker.steps import report as report_step
from tests.worker.factories import make_participant, make_session
from tests.worker.test_worker_profile import _analyse

pytestmark = pytest.mark.laptop_safe


def _profiled(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
    *,
    pointing_possible: bool = True,
) -> Participant:
    """Take a participant through a full session and profile them.

    Args:
        db: the session.
        monkeypatch: the patcher.
        pointing_possible: the capability flag the report tests vary.

    Returns:
        The participant.
    """
    participant = make_participant(db, pointing_possible=pointing_possible)
    recording_session = make_session(db, participant)
    _analyse(db, recording_session, monkeypatch)
    profile_step.run_profile(db, recording_session.videos[0].id)
    return participant


# --- snapshot ----------------------------------------------------------------


def test_a_participant_with_no_profile_has_no_report(db: Session) -> None:
    """A report with no findings is not a shorter report, it is a misleading one."""
    participant = make_participant(db)

    with pytest.raises(SnapshotUnavailableError):
        build_snapshot(db, participant.id)


def test_an_unrated_domain_is_neither_a_strength_nor_a_gap(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A domain with no rating appears in no list, whatever the reason.

    Listing a behaviour a child could not physically demonstrate as an area
    requiring support would turn the safeguard into a deficit on a document the
    family keeps (build spec 2.6). "Not enough evidence yet" is not a finding
    either.
    """
    participant = _profiled(db, monkeypatch, pointing_possible=False)
    snapshot = build_snapshot(db, participant.id)

    assert snapshot.profile is not None
    unrated = {result.domain for result in snapshot.profile.domains if result.rating is None}
    assert unrated, "no domain was unrated, so this proves nothing"
    assert not unrated & set(snapshot.strengths)
    assert not unrated & set(snapshot.areas_requiring_support)
    assert not unrated & set(snapshot.intervention_priorities)


def test_a_domain_is_not_both_a_strength_and_a_gap(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The two lists are disjoint, and a middling rating is in neither."""
    participant = _profiled(db, monkeypatch)
    snapshot = build_snapshot(db, participant.id)

    assert not set(snapshot.strengths) & set(snapshot.areas_requiring_support)


# --- rendering ---------------------------------------------------------------


def test_the_disclaimer_appears_verbatim(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Build spec 2.10. On every report, exactly as written."""
    participant = _profiled(db, monkeypatch)
    markup = build_html(build_snapshot(db, participant.id), "en")

    assert DISCLAIMER in _unescape(markup)


def test_the_priorities_heading_is_verbatim_and_not_prescriptive(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Build spec 2.11. It says "for SLP review" and is never shortened."""
    participant = _profiled(db, monkeypatch)
    snapshot = build_snapshot(db, participant.id)
    markup = _unescape(build_html(snapshot, "en"))

    if snapshot.intervention_priorities:
        assert INTERVENTION_PRIORITIES_TITLE in markup
    for forbidden in ("recommends treatment", "Recommended treatment", "Prescribed"):
        assert forbidden not in markup


def test_an_unrated_domain_renders_no_number(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Not a zero, not a dash, not a greyed-out score.

    A dash in a column of ratings reads as a low score to anyone skimming, and
    this page goes home with a family.
    """
    participant = _profiled(db, monkeypatch, pointing_possible=False)
    snapshot = build_snapshot(db, participant.id)
    markup = build_html(snapshot, "en")

    assert snapshot.profile is not None
    unrated = [r for r in snapshot.profile.domains if r.rating is None]
    assert unrated, "no domain was unrated, so this proves nothing"

    for cell in re.findall(r'<span class="unrated">(.*?)</span>', markup):
        assert not re.search(r"\d", cell), f"an unrated cell rendered a number: {cell!r}"
        assert cell.strip("- —"), "an unrated cell rendered only a dash"


def test_every_domain_appears_on_the_report(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Six domains, always. A missing row reads as a domain nobody looked at."""
    participant = _profiled(db, monkeypatch)
    markup = build_html(build_snapshot(db, participant.id), "en")

    from lumasense_shared.catalogue import clinical_text

    for domain in DOMAIN_ORDER:
        label = clinical_text(f"domain.{domain}.report_label", "en")
        assert label in _unescape(markup), f"{domain} is missing from the report"


def test_the_report_carries_no_identifier_beyond_the_code(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pseudonymity has to survive the one artefact that leaves the system."""
    participant = _profiled(db, monkeypatch)
    snapshot = build_snapshot(db, participant.id)
    markup = build_html(snapshot, "en")

    assert snapshot.participant_code in markup
    # The vault holds names and dates of birth. Neither is reachable from the
    # snapshot, and this is the assertion that keeps it that way.
    assert "dob" not in markup.lower()
    assert "date of birth" not in markup.lower()


def test_a_tamil_report_renders_from_the_reviewed_catalogue(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Tamil comes from the catalogue, not from anything written at render time.

    A Tamil report that fell back to English mid-page would look finished.
    """
    participant = _profiled(db, monkeypatch)
    snapshot = build_snapshot(db, participant.id)

    tamil = build_html(snapshot, "ta")
    english = build_html(snapshot, "en")

    assert tamil != english
    # Tamil script is present, which is what proves the catalogue was used.
    assert re.search(r"[஀-௿]", tamil)


# --- digest ------------------------------------------------------------------


def test_the_digest_ignores_when_the_report_was_rendered(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The digest answers "did anything change", not "was this re-rendered"."""
    participant = _profiled(db, monkeypatch)
    first = build_snapshot(db, participant.id)
    second = build_snapshot(db, participant.id)

    assert content_digest(first) == content_digest(second)


# --- the stage ---------------------------------------------------------------


def test_no_report_is_produced_unless_one_was_asked_for(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A new analysis does not re-issue a report a clinician already has."""
    participant = _profiled(db, monkeypatch)
    recording_session = participant.sessions[0]

    outcome = report_step.refresh_report(db, recording_session.videos[0].id)

    assert outcome.status is JobStatus.CANCELLED
    assert outcome.detail == "no_report_requested"


def test_a_pending_request_is_rendered_and_stored(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A requested report gets a stored object and a content digest.

    The PDF engine is stubbed: WeasyPrint is deployment-only, and what is being
    checked here is the worker's bookkeeping around it.
    """
    participant = _profiled(db, monkeypatch)
    recording_session = participant.sessions[0]
    report = Report(participant_id=participant.id, locale="en")
    db.add(report)
    db.flush()

    # No stub. HTML needs no PDF engine, so this exercises the real renderer
    # end to end — which is the whole point of the fallback existing.
    outcome = report_step.refresh_report(db, recording_session.videos[0].id)

    assert outcome.status is JobStatus.SUCCEEDED
    assert outcome.payload["rendered"] == 1
    stored = db.scalars(select(Report)).one()
    assert stored.object_key is not None
    assert stored.object_key.endswith((".pdf", ".html"))
    assert stored.content_digest is not None
    # Keyed by report id: two reports for one participant on one day are
    # ordinary, and a colliding key would overwrite the earlier one.
    assert str(stored.id) in stored.object_key


def test_a_report_renders_without_a_pdf_engine(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """WeasyPrint needs system libraries an institution's IT may refuse.

    A clinician who can open an HTML report and print it is better served than
    one who gets nothing, and the content is identical either way — both come
    from the same builder, so the masked domains and the verbatim disclaimer are
    the same characters in both.
    """
    from lumasense_worker.report import render as render_module

    monkeypatch.setattr(render_module, "pdf_available", lambda: False)

    participant = _profiled(db, monkeypatch)
    recording_session = participant.sessions[0]
    db.add(Report(participant_id=participant.id, locale="en"))
    db.flush()

    outcome = report_step.refresh_report(db, recording_session.videos[0].id)

    assert outcome.status is JobStatus.SUCCEEDED
    stored = db.scalars(select(Report)).one()
    assert stored.object_key is not None
    assert stored.object_key.endswith(".html")


def test_a_report_requested_before_any_profile_stays_pending(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An early request is not discarded, it waits for something to report on."""
    participant = make_participant(db)
    recording_session = make_session(db, participant)
    _analyse(db, recording_session, monkeypatch, (Activity.A1,))
    db.add(Report(participant_id=participant.id, locale="en"))
    db.flush()

    outcome = report_step.refresh_report(db, recording_session.videos[0].id)

    assert outcome.status is JobStatus.CANCELLED
    stored = db.scalars(select(Report)).one()
    assert stored.object_key is None


def _unescape(markup: str) -> str:
    """Undo HTML escaping so verbatim strings can be matched.

    Args:
        markup: the rendered document.

    Returns:
        The text with entities resolved.
    """
    import html

    return html.unescape(markup)
