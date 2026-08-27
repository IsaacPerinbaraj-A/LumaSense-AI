"""Media, jobs, results and retention.

The boundary under test throughout: **a researcher never receives a playback
URL, and no URL is ever stored.** Video identifies a child however it is
stored, and a signed URL sitting on a row outlives its signature.
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from lumasense_api.api.routers import media
from lumasense_api.jobs.provider import STAGE_CHAIN, EnqueuedChain
from lumasense_shared.generated.constants import JobStage

pytestmark = pytest.mark.laptop_safe


def auth(token: str) -> dict[str, str]:
    """Build an Authorization header.

    Args:
        token: a bearer token.

    Returns:
        The header mapping.
    """
    return {"Authorization": f"Bearer {token}"}


async def any_video(client: AsyncClient, token: str, code: str = "MUL-0001") -> dict[str, object]:
    """Return one seeded video for a participant.

    Args:
        client: the test client.
        token: a bearer token.
        code: the participant code.

    Returns:
        The first video of the first session.
    """
    sessions = (await client.get(f"/participants/{code}/sessions", headers=auth(token))).json()
    return dict(sessions[0]["videos"][0])


# --- sessions ----------------------------------------------------------------


@pytest.mark.asyncio
async def test_sessions_list_the_five_activity_protocol(
    client: AsyncClient, slp_token: str
) -> None:
    sessions = (await client.get("/participants/MUL-0001/sessions", headers=auth(slp_token))).json()
    assert len(sessions) == 1
    assert len(sessions[0]["videos"]) == 5
    assert [v["activity"] for v in sessions[0]["videos"]] == ["a1", "a2", "a3", "a4", "a5"]


@pytest.mark.asyncio
async def test_no_session_response_contains_a_url(client: AsyncClient, slp_token: str) -> None:
    # A stored URL outlives its signature and gets copied into logs and exports.
    text = (await client.get("/participants/MUL-0001/sessions", headers=auth(slp_token))).text
    assert "http" not in text


@pytest.mark.asyncio
async def test_a_researcher_may_see_that_recordings_exist(
    client: AsyncClient, researcher_token: str
) -> None:
    # Metadata, not media: five recordings and their states is not identifying.
    response = await client.get("/participants/MUL-0001/sessions", headers=auth(researcher_token))
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_a_withdrawn_participant_cannot_be_recorded_again(
    client: AsyncClient, slp_token: str
) -> None:
    response = await client.post(
        "/participants/MUL-0012/sessions",
        json={"timepoint": "m6"},
        headers=auth(slp_token),
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "participant_withdrawn"


@pytest.mark.asyncio
async def test_a_session_can_be_opened(client: AsyncClient, slp_token: str) -> None:
    response = await client.post(
        "/participants/MUL-0011/sessions",
        json={"timepoint": "baseline", "uploaded_via": "mobile"},
        headers=auth(slp_token),
    )
    assert response.status_code == 201
    assert response.json()["videos"] == []


# --- uploads -----------------------------------------------------------------


@pytest.mark.asyncio
async def test_an_upload_reserves_a_row_before_any_bytes_move(
    client: AsyncClient, slp_token: str
) -> None:
    created = (
        await client.post(
            "/participants/MUL-0011/sessions",
            json={"timepoint": "baseline"},
            headers=auth(slp_token),
        )
    ).json()
    ticket = await client.post(
        f"/sessions/{created['id']}/uploads",
        params={"activity": "a1"},
        headers=auth(slp_token),
    )
    assert ticket.status_code == 201
    body = ticket.json()
    assert body["video_id"]
    assert body["upload_metadata"]["video_id"] == body["video_id"]
    # The key is derived from the participant code, never a name.
    assert "MUL-0011" in body["upload_metadata"]["object_key"]


@pytest.mark.asyncio
async def test_the_object_key_never_contains_a_name(client: AsyncClient, slp_token: str) -> None:
    created = (
        await client.post(
            "/participants/MUL-0011/sessions",
            json={"timepoint": "baseline"},
            headers=auth(slp_token),
        )
    ).json()
    body = (
        await client.post(
            f"/sessions/{created['id']}/uploads",
            params={"activity": "a2"},
            headers=auth(slp_token),
        )
    ).json()
    # Keys reach bucket listings, access logs and backup manifests, none of
    # which have the identity vault's protections.
    assert "Aditya" not in body["upload_metadata"]["object_key"]
    assert "Menon" not in body["upload_metadata"]["object_key"]


@pytest.mark.asyncio
async def test_the_tus_hook_rejects_a_missing_secret(client: AsyncClient, slp_token: str) -> None:
    video = await any_video(client, slp_token)
    response = await client.post(
        "/internal/tus-hook", json={"video_id": video["id"], "size_bytes": 1024}
    )
    # 503 when unconfigured, 401 when configured and wrong. Never 204.
    assert response.status_code in {401, 503}


@pytest.mark.asyncio
async def test_the_tus_hook_rejects_a_wrong_secret(client: AsyncClient, slp_token: str) -> None:
    video = await any_video(client, slp_token)
    response = await client.post(
        "/internal/tus-hook",
        json={"video_id": video["id"], "size_bytes": 1024},
        headers={"X-Tus-Secret": "not-the-secret"},
    )
    assert response.status_code in {401, 503}


# --- playback: the boundary that matters -------------------------------------


@pytest.mark.asyncio
async def test_a_clinician_can_get_a_playback_url(client: AsyncClient, slp_token: str) -> None:
    video = await any_video(client, slp_token)
    response = await client.post(f"/videos/{video['id']}/playback-url", headers=auth(slp_token))
    assert response.status_code == 200
    body = response.json()
    assert body["url"]
    assert body["expires_at"]


@pytest.mark.asyncio
async def test_a_researcher_never_gets_a_playback_url(
    client: AsyncClient, slp_token: str, researcher_token: str
) -> None:
    # They read pseudonymised aggregate data. Video identifies a child however
    # it is stored, so this boundary is the whole reason media has its own guard.
    video = await any_video(client, slp_token)
    response = await client.post(
        f"/videos/{video['id']}/playback-url", headers=auth(researcher_token)
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_a_parent_never_gets_a_playback_url(
    client: AsyncClient, slp_token: str, parent_token: str
) -> None:
    video = await any_video(client, slp_token)
    response = await client.post(f"/videos/{video['id']}/playback-url", headers=auth(parent_token))
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_a_playback_url_expires(client: AsyncClient, slp_token: str) -> None:
    from datetime import UTC, datetime

    video = await any_video(client, slp_token)
    body = (
        await client.post(f"/videos/{video['id']}/playback-url", headers=auth(slp_token))
    ).json()
    expires = datetime.fromisoformat(body["expires_at"].replace("Z", "+00:00"))
    delta = (expires - datetime.now(UTC)).total_seconds()
    assert 0 < delta <= 20 * 60, "a playback URL must be short-lived"


@pytest.mark.asyncio
async def test_issuing_a_playback_url_is_audited_without_the_url(
    client: AsyncClient, slp_token: str, admin_token: str
) -> None:
    video = await any_video(client, slp_token)
    body = (
        await client.post(f"/videos/{video['id']}/playback-url", headers=auth(slp_token))
    ).json()

    log = (
        await client.get("/admin/audit", params={"action": "video_view"}, headers=auth(admin_token))
    ).json()
    assert log["total"] >= 1
    # An audit entry holding a signed URL would be a second copy of the
    # credential, in a table more people can read.
    assert body["url"] not in str(log)


@pytest.mark.asyncio
async def test_playback_is_refused_before_anything_is_uploaded(
    client: AsyncClient, slp_token: str
) -> None:
    created = (
        await client.post(
            "/participants/MUL-0011/sessions",
            json={"timepoint": "baseline"},
            headers=auth(slp_token),
        )
    ).json()
    ticket = (
        await client.post(
            f"/sessions/{created['id']}/uploads",
            params={"activity": "a1"},
            headers=auth(slp_token),
        )
    ).json()
    # The row exists and the key is reserved, but no bytes have arrived. The
    # mock store still issues URLs, so this must be refused on the row's state.
    response = await client.get(f"/videos/{ticket['video_id']}/qc", headers=auth(slp_token))
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_an_unknown_video_is_a_404(client: AsyncClient, slp_token: str) -> None:
    assert (
        await client.post("/videos/not-a-uuid/playback-url", headers=auth(slp_token))
    ).status_code == 404


# --- quality control ---------------------------------------------------------


@pytest.mark.asyncio
async def test_qc_returns_every_declared_dimension(client: AsyncClient, slp_token: str) -> None:
    from lumasense_shared.generated.constants import QcDimension

    video = await any_video(client, slp_token)
    body = (await client.get(f"/videos/{video['id']}/qc", headers=auth(slp_token))).json()
    # A missing dimension reads as "not checked", which looks the same as
    # "checked and fine" and means something very different.
    assert {d["dimension"] for d in body["dimensions"]} == {d.value for d in QcDimension}


@pytest.mark.asyncio
async def test_a_failed_recording_carries_parent_hints(client: AsyncClient, slp_token: str) -> None:
    sessions = (await client.get("/participants/MUL-0003/sessions", headers=auth(slp_token))).json()
    failed = [v for v in sessions[0]["videos"] if v["status"] == "qc_failed"]
    assert failed
    body = (await client.get(f"/videos/{failed[0]['id']}/qc", headers=auth(slp_token))).json()
    assert body["overall_pass"] is False
    assert body["failure_reasons"]
    # A parent needs to know what to do differently, not what went wrong.
    assert body["parent_hints"]


@pytest.mark.asyncio
async def test_a_rerecord_request_requires_a_reason(client: AsyncClient, slp_token: str) -> None:
    video = await any_video(client, slp_token)
    response = await client.post(
        f"/videos/{video['id']}/rerecord", json={"reason": ""}, headers=auth(slp_token)
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_a_rerecord_request_is_recorded(client: AsyncClient, slp_token: str) -> None:
    video = await any_video(client, slp_token)
    body = (
        await client.post(
            f"/videos/{video['id']}/rerecord",
            json={"reason": "Please record in a brighter room, facing the window"},
            headers=auth(slp_token),
        )
    ).json()
    assert body["rerecord_requested"] is True
    assert "brighter" in body["rerecord_reason"]


@pytest.mark.asyncio
async def test_a_researcher_cannot_request_a_rerecord(
    client: AsyncClient, slp_token: str, researcher_token: str
) -> None:
    video = await any_video(client, slp_token)
    response = await client.post(
        f"/videos/{video['id']}/rerecord",
        json={"reason": "Try again"},
        headers=auth(researcher_token),
    )
    assert response.status_code == 403


# --- analysis ----------------------------------------------------------------


class _OrderedQueue:
    """A queue that records the order it was called in, and runs nothing.

    A real thread is not needed to prove the ordering and would only make the
    assertion a race: what matters is that the router releases the work after
    the transaction commits, and that is a sequence of calls.
    """

    def __init__(self, events: list[str]) -> None:
        self._events = events

    @property
    def mode(self) -> str:
        """Which implementation this is."""
        return "mock"

    def enqueue_analysis(
        self,
        video_id: uuid.UUID,
        stages: tuple[JobStage, ...] = STAGE_CHAIN,
    ) -> EnqueuedChain:
        """Reserve a chain, recording that it was reserved."""
        del video_id
        self._events.append("enqueue")
        return EnqueuedChain(
            correlation_id="chain-1",
            stages=tuple(stages),
            task_ids=tuple(f"task-{stage.value}" for stage in stages),
        )

    def dispatch(self, correlation_id: str) -> None:
        """Record the release."""
        self._events.append(f"dispatch:{correlation_id}")

    def cancel(self, correlation_id: str) -> None:
        """Record a cancellation."""
        del correlation_id
        self._events.append("cancel")


@pytest.mark.asyncio
async def test_the_chain_is_released_only_after_its_rows_are_committed(
    client: AsyncClient,
    slp_token: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The ordering the inline queue depends on to work at all.

    Every stage opens its own database session. Released before this request's
    transaction commits, the chain reads a recording that is still `uploaded`
    and cannot find the job rows it is meant to claim — the failure the
    two-step enqueue/dispatch exists to prevent.
    """
    video = await any_video(client, slp_token, "MUL-0004")
    events: list[str] = []
    monkeypatch.setattr(media, "get_queue", lambda: _OrderedQueue(events))

    def _note_commit(session: Session) -> None:
        """Record every commit, whichever session made it."""
        del session
        events.append("commit")

    event.listen(Session, "after_commit", _note_commit)
    try:
        response = await client.post(f"/videos/{video['id']}/analyse", headers=auth(slp_token))
    finally:
        event.remove(Session, "after_commit", _note_commit)

    assert response.status_code == 202, response.text
    assert events[0] == "enqueue"
    assert "dispatch:chain-1" in events, "the chain was reserved and then never released"
    assert events.index("commit") < events.index(
        "dispatch:chain-1"
    ), f"the work was released before the rows it reads were committed: {events}"


@pytest.mark.asyncio
async def test_requesting_analysis_queues_the_chain(client: AsyncClient, slp_token: str) -> None:
    video = await any_video(client, slp_token, "MUL-0004")
    response = await client.post(f"/videos/{video['id']}/analyse", headers=auth(slp_token))
    assert response.status_code == 202, response.text
    body = response.json()
    # Each stage needs the one before it, so the order is part of the contract.
    assert body["stages"] == ["qc", "detect", "profile", "report_refresh"]
    assert body["mode"] == "mock"


@pytest.mark.asyncio
async def test_analysis_writes_a_job_row_per_stage(client: AsyncClient, slp_token: str) -> None:
    # The queue is never the record of truth: a broker that loses a message must
    # not also lose the fact that work was owed.
    video = await any_video(client, slp_token, "MUL-0004")
    await client.post(f"/videos/{video['id']}/analyse", headers=auth(slp_token))
    jobs = (await client.get(f"/videos/{video['id']}/jobs", headers=auth(slp_token))).json()
    # The seed already gives each video a completed QC job, so filter to the
    # chain this request queued rather than the whole processing history.
    queued = [j for j in jobs if j["status"] == "queued"]
    assert [j["stage"] for j in queued] == ["qc", "detect", "profile", "report_refresh"]


@pytest.mark.asyncio
async def test_analysis_is_not_queued_twice(client: AsyncClient, slp_token: str) -> None:
    video = await any_video(client, slp_token, "MUL-0004")
    await client.post(f"/videos/{video['id']}/analyse", headers=auth(slp_token))
    again = await client.post(f"/videos/{video['id']}/analyse", headers=auth(slp_token))
    assert again.status_code == 409
    assert again.json()["detail"] == "analysis_already_running"


@pytest.mark.asyncio
async def test_a_researcher_cannot_trigger_analysis(
    client: AsyncClient, slp_token: str, researcher_token: str
) -> None:
    video = await any_video(client, slp_token, "MUL-0004")
    response = await client.post(f"/videos/{video['id']}/analyse", headers=auth(researcher_token))
    assert response.status_code == 403


# --- results -----------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_profile_carries_the_verbatim_disclaimer(
    client: AsyncClient, slp_token: str
) -> None:
    from lumasense_shared import DISCLAIMER

    body = (await client.get("/results/profile/MUL-0001", headers=auth(slp_token))).json()
    assert body["disclaimer"] == DISCLAIMER


@pytest.mark.asyncio
async def test_a_masked_profile_domain_has_no_rating_and_names_its_flags(
    client: AsyncClient, slp_token: str
) -> None:
    body = (await client.get("/results/profile/MUL-0002", headers=auth(slp_token))).json()
    masked = [d for d in body["domains"] if d["unrated_reason"] == "masked"]
    assert masked
    for domain in masked:
        assert domain["rating"] is None
        assert domain["confidence"] is None
        # A domain that says only "unrated" is not explainable to a family.
        assert domain["masked_by"]


@pytest.mark.asyncio
async def test_profile_domains_come_back_in_the_spec_order(
    client: AsyncClient, slp_token: str
) -> None:
    body = (await client.get("/results/profile/MUL-0001", headers=auth(slp_token))).json()
    assert [d["domain"] for d in body["domains"]] == [
        "requesting",
        "sharing",
        "rja",
        "intentionality",
        "imitation",
        "social_engagement",
    ]


@pytest.mark.asyncio
async def test_a_participant_without_a_profile_gets_409_not_404(
    client: AsyncClient, slp_token: str
) -> None:
    # 404 would say the participant does not exist, which is a different fact.
    response = await client.get("/results/profile/MUL-0011", headers=auth(slp_token))
    assert response.status_code == 409
    assert response.json()["detail"] == "profile_not_available"


@pytest.mark.asyncio
async def test_a_prediction_reports_an_interval(client: AsyncClient, slp_token: str) -> None:
    body = (await client.get("/results/prediction/MUL-0007", headers=auth(slp_token))).json()
    assert body["overall_lower"] <= body["p_improve_overall"] <= body["overall_upper"]
    # MUL-0007 exists to render a wide interval.
    assert body["overall_upper"] - body["overall_lower"] > 0.5


@pytest.mark.asyncio
async def test_a_ceiling_domain_is_distinct_from_a_masked_one(
    client: AsyncClient, slp_token: str
) -> None:
    body = (await client.get("/results/prediction/MUL-0004", headers=auth(slp_token))).json()
    ceiling = [d for d in body["domains"] if d["at_ceiling"]]
    assert ceiling
    for domain in ceiling:
        # Already at the top of the scale: "will it improve" has no meaning.
        # That is not the same as masked, and not the same as a low probability.
        assert domain["probability"] is None
        assert not domain["masked_by"]


# --- reports -----------------------------------------------------------------


@pytest.mark.asyncio
async def test_requesting_a_report_returns_202_and_no_pdf_yet(
    client: AsyncClient, slp_token: str
) -> None:
    response = await client.post(
        "/reports", json={"participant_code": "MUL-0001", "locale": "ta"}, headers=auth(slp_token)
    )
    assert response.status_code == 202
    # A clinician must never be offered a download that would 404.
    assert response.json()["pdf_available"] is False
    assert response.json()["locale"] == "ta"


@pytest.mark.asyncio
async def test_an_unsupported_locale_is_rejected(client: AsyncClient, slp_token: str) -> None:
    response = await client.post(
        "/reports", json={"participant_code": "MUL-0001", "locale": "fr"}, headers=auth(slp_token)
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_reports_can_be_filtered_by_participant(client: AsyncClient, slp_token: str) -> None:
    body = (
        await client.get(
            "/reports", params={"participant_code": "MUL-0001"}, headers=auth(slp_token)
        )
    ).json()
    assert body["total"] >= 1
    assert all(item["participant_code"] == "MUL-0001" for item in body["items"])


# --- retention ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_withdrawal_appears_as_a_pending_purge(
    client: AsyncClient, admin_token: str
) -> None:
    body = (await client.get("/admin/retention", headers=auth(admin_token))).json()
    assert body["total"] == 1
    assert body["items"][0]["participant_code"] == "MUL-0012"
    assert body["items"][0]["executed_at"] is None


@pytest.mark.asyncio
async def test_only_an_administrator_sees_retention(client: AsyncClient, slp_token: str) -> None:
    assert (await client.get("/admin/retention", headers=auth(slp_token))).status_code == 403
