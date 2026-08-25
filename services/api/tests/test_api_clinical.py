"""Ratings, overall levels, follow-ups, notifications, dashboard.

The tests that matter most are the ones asserting what the API **refuses** to
do: score a behaviour a child cannot perform, and derive the overall level from
the six domains. Both would produce clinically wrong output that looks entirely
normal on screen.
"""

from __future__ import annotations

from statistics import mean

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.laptop_safe

DOMAINS = ["requesting", "sharing", "rja", "intentionality", "imitation", "social_engagement"]


def auth(token: str) -> dict[str, str]:
    """Build an Authorization header.

    Args:
        token: a bearer token.

    Returns:
        The header mapping.
    """
    return {"Authorization": f"Bearer {token}"}


def full_set(rating: int = 2) -> dict[str, object]:
    """Build a complete six-domain submission.

    Args:
        rating: the rating to use for every domain.

    Returns:
        The request body.
    """
    return {"ratings": [{"domain": d, "rating": rating} for d in DOMAINS]}


# --- reading ratings ---------------------------------------------------------


@pytest.mark.asyncio
async def test_seeded_ratings_are_returned(client: AsyncClient, slp_token: str) -> None:
    body = (await client.get("/participants/MUL-0001/ratings", headers=auth(slp_token))).json()
    baseline = next(t for t in body["timepoints"] if t["timepoint"] == "baseline")
    assert len(baseline["ratings"]) == 6
    assert baseline["overall_level"] == 3


@pytest.mark.asyncio
async def test_domains_come_back_in_the_spec_order(client: AsyncClient, slp_token: str) -> None:
    # A clinician comparing two participants side by side must not have to check
    # which row is which.
    body = (await client.get("/participants/MUL-0001/ratings", headers=auth(slp_token))).json()
    baseline = next(t for t in body["timepoints"] if t["timepoint"] == "baseline")
    assert [r["domain"] for r in baseline["ratings"]] == DOMAINS


@pytest.mark.asyncio
async def test_a_masked_domain_is_returned_without_a_score(
    client: AsyncClient, slp_token: str
) -> None:
    # MUL-0002 cannot point or reach; the seed marks three domains masked.
    body = (await client.get("/participants/MUL-0002/ratings", headers=auth(slp_token))).json()
    baseline = next(t for t in body["timepoints"] if t["timepoint"] == "baseline")
    masked = [r for r in baseline["ratings"] if r["unrated_reason"] == "masked"]
    assert masked
    assert all(r["rating"] is None for r in masked)


@pytest.mark.asyncio
async def test_masked_is_distinguishable_from_thin_evidence(
    client: AsyncClient, slp_token: str
) -> None:
    # MUL-0003 has one domain short of evidence, not masked. Collapsing the two
    # would tell a family their child cannot do something when the truth is the
    # camera did not capture it.
    body = (await client.get("/participants/MUL-0003/ratings", headers=auth(slp_token))).json()
    baseline = next(t for t in body["timepoints"] if t["timepoint"] == "baseline")
    reasons = {r["unrated_reason"] for r in baseline["ratings"] if r["unrated_reason"]}
    assert reasons == {"insufficient_evidence"}


# --- the masking safeguard ---------------------------------------------------


@pytest.mark.asyncio
async def test_evidence_is_reported_per_domain(client: AsyncClient, slp_token: str) -> None:
    body = (await client.get("/participants/MUL-0002/masking", headers=auth(slp_token))).json()
    assert len(body) == 6
    assert all(0.0 <= item["coverage"] <= 1.0 for item in body)
    # A child who cannot point or reach loses features in more than one domain.
    assert any(item["available_features"] < item["total_features"] for item in body)


@pytest.mark.asyncio
async def test_a_child_with_no_limitations_loses_nothing(
    client: AsyncClient, slp_token: str
) -> None:
    body = (await client.get("/participants/MUL-0001/masking", headers=auth(slp_token))).json()
    assert all(item["coverage"] == 1.0 for item in body)
    assert all(item["would_be_unrated_as"] is None for item in body)


@pytest.mark.asyncio
async def test_masking_names_the_flags_responsible(client: AsyncClient, slp_token: str) -> None:
    body = (await client.get("/participants/MUL-0002/masking", headers=auth(slp_token))).json()
    affected = [item for item in body if item["masked_by"]]
    assert affected
    for item in affected:
        assert "pointing_possible" in item["masked_by"] or "reaching_possible" in item["masked_by"]
        # AAC use is context, never a reason to exclude anything.
        assert "uses_aac" not in item["masked_by"]


@pytest.mark.asyncio
async def test_the_masking_explanation_never_implies_absent_communication(
    client: AsyncClient, slp_token: str
) -> None:
    body = (
        await client.get("/participants/MUL-0002/masking/explanation", headers=auth(slp_token))
    ).json()
    reason = body["reason"].lower()
    assert reason
    for forbidden in (
        "absent",
        "no communication",
        "unable to communicate",
        "does not communicate",
    ):
        assert forbidden not in reason


@pytest.mark.asyncio
async def test_a_participant_with_no_limitations_has_no_explanation(
    client: AsyncClient, slp_token: str
) -> None:
    body = (
        await client.get("/participants/MUL-0001/masking/explanation", headers=auth(slp_token))
    ).json()
    assert body["reason"] == ""


# --- writing ratings ---------------------------------------------------------


@pytest.mark.asyncio
async def test_an_slp_can_record_a_full_set(client: AsyncClient, slp_token: str) -> None:
    response = await client.put(
        "/participants/MUL-0005/ratings/baseline", json=full_set(2), headers=auth(slp_token)
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["ratings"]) == 6
    assert all(r["source"] == "slp" for r in body["ratings"])


@pytest.mark.asyncio
async def test_resubmitting_replaces_rather_than_duplicates(
    client: AsyncClient, slp_token: str
) -> None:
    await client.put(
        "/participants/MUL-0005/ratings/baseline", json=full_set(1), headers=auth(slp_token)
    )
    body = (
        await client.put(
            "/participants/MUL-0005/ratings/baseline", json=full_set(3), headers=auth(slp_token)
        )
    ).json()
    assert len(body["ratings"]) == 6
    assert {r["rating"] for r in body["ratings"]} == {3}


@pytest.mark.asyncio
async def test_a_rating_and_a_reason_together_are_rejected(
    client: AsyncClient, slp_token: str
) -> None:
    # A masked behaviour scored zero is the one mistake in this system that
    # looks entirely normal and is clinically false.
    response = await client.put(
        "/participants/MUL-0005/ratings/baseline",
        json={"ratings": [{"domain": "requesting", "rating": 0, "unrated_reason": "masked"}]},
        headers=auth(slp_token),
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_neither_a_rating_nor_a_reason_is_rejected(
    client: AsyncClient, slp_token: str
) -> None:
    response = await client.put(
        "/participants/MUL-0005/ratings/baseline",
        json={"ratings": [{"domain": "requesting"}]},
        headers=auth(slp_token),
    )
    assert response.status_code == 422


@pytest.mark.asyncio
@pytest.mark.parametrize("rating", [-1, 4, 10])
async def test_a_rating_outside_the_scale_is_rejected(
    client: AsyncClient, slp_token: str, rating: int
) -> None:
    response = await client.put(
        "/participants/MUL-0005/ratings/baseline",
        json={"ratings": [{"domain": "requesting", "rating": rating}]},
        headers=auth(slp_token),
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_the_same_domain_twice_is_rejected(client: AsyncClient, slp_token: str) -> None:
    # Otherwise the stored result depends on which entry happened to be last.
    response = await client.put(
        "/participants/MUL-0005/ratings/baseline",
        json={
            "ratings": [
                {"domain": "requesting", "rating": 1},
                {"domain": "requesting", "rating": 3},
            ]
        },
        headers=auth(slp_token),
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_an_unrated_domain_records_its_reason(client: AsyncClient, slp_token: str) -> None:
    body = (
        await client.put(
            "/participants/MUL-0005/ratings/baseline",
            json={
                "ratings": [
                    {"domain": "requesting", "rating": 2},
                    {"domain": "rja", "unrated_reason": "insufficient_evidence"},
                ]
            },
            headers=auth(slp_token),
        )
    ).json()
    rja = next(r for r in body["ratings"] if r["domain"] == "rja")
    assert rja["rating"] is None
    assert rja["unrated_reason"] == "insufficient_evidence"


@pytest.mark.asyncio
async def test_a_researcher_cannot_write_ratings(
    client: AsyncClient, researcher_token: str
) -> None:
    response = await client.put(
        "/participants/MUL-0005/ratings/baseline",
        json=full_set(2),
        headers=auth(researcher_token),
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_writing_ratings_is_audited(
    client: AsyncClient, slp_token: str, admin_token: str
) -> None:
    await client.put(
        "/participants/MUL-0005/ratings/baseline", json=full_set(2), headers=auth(slp_token)
    )
    log = (
        await client.get(
            "/admin/audit", params={"entity_id": "MUL-0005"}, headers=auth(admin_token)
        )
    ).json()
    assert any(entry["action"].startswith("rating_") for entry in log["items"])


# --- the overall level is not an average -------------------------------------


@pytest.mark.asyncio
async def test_the_overall_level_is_recorded_as_submitted(
    client: AsyncClient, slp_token: str
) -> None:
    response = await client.put(
        "/participants/MUL-0005/overall-level/baseline",
        json={"level": 4, "rationale": "Consistent intent across contexts"},
        headers=auth(slp_token),
    )
    assert response.status_code == 200
    assert response.json()["level"] == 4


@pytest.mark.asyncio
async def test_submitting_domains_does_not_produce_an_overall_level(
    client: AsyncClient, slp_token: str
) -> None:
    # The clinical model is explicit that the overall level is not an average of
    # the six domains. The API must never invent one.
    await client.put(
        "/participants/MUL-0005/ratings/baseline", json=full_set(2), headers=auth(slp_token)
    )
    body = (await client.get("/participants/MUL-0005/ratings", headers=auth(slp_token))).json()
    baseline = next(t for t in body["timepoints"] if t["timepoint"] == "baseline")
    assert baseline["overall_level"] is None


@pytest.mark.asyncio
async def test_the_overall_level_may_disagree_with_the_domain_mean(
    client: AsyncClient, slp_token: str
) -> None:
    # A clinician's overall judgement is allowed to differ from the arithmetic,
    # and the API must not "correct" it.
    ratings = [0, 0, 0, 1, 0, 1]
    await client.put(
        "/participants/MUL-0005/ratings/baseline",
        json={
            "ratings": [{"domain": d, "rating": r} for d, r in zip(DOMAINS, ratings, strict=True)]
        },
        headers=auth(slp_token),
    )
    await client.put(
        "/participants/MUL-0005/overall-level/baseline",
        json={"level": 5, "rationale": "Rich AAC use not captured by the domain scale"},
        headers=auth(slp_token),
    )
    body = (await client.get("/participants/MUL-0005/ratings", headers=auth(slp_token))).json()
    baseline = next(t for t in body["timepoints"] if t["timepoint"] == "baseline")
    assert baseline["overall_level"] == 5
    assert baseline["overall_level"] != round(mean(ratings)) + 1


@pytest.mark.asyncio
@pytest.mark.parametrize("level", [0, 6, -2])
async def test_an_overall_level_outside_one_to_five_is_rejected(
    client: AsyncClient, slp_token: str, level: int
) -> None:
    response = await client.put(
        "/participants/MUL-0005/overall-level/baseline",
        json={"level": level},
        headers=auth(slp_token),
    )
    assert response.status_code == 422


# --- follow-ups --------------------------------------------------------------


@pytest.mark.asyncio
async def test_follow_ups_are_listed_soonest_first(client: AsyncClient, slp_token: str) -> None:
    body = (await client.get("/follow-ups", headers=auth(slp_token))).json()
    dates = [item["due_on"] for item in body["items"]]
    assert dates == sorted(dates)


@pytest.mark.asyncio
async def test_an_overdue_follow_up_is_reported(client: AsyncClient, slp_token: str) -> None:
    body = (
        await client.get("/follow-ups", params={"overdue_only": True}, headers=auth(slp_token))
    ).json()
    assert body["items"]
    assert all(item["overdue"] for item in body["items"])
    assert all(item["days_until_due"] < 0 for item in body["items"])


@pytest.mark.asyncio
async def test_a_withdrawn_participant_is_not_owed_a_visit(
    client: AsyncClient, slp_token: str
) -> None:
    # Leaving them on the list is how a clinic contacts a family that asked to
    # stop.
    body = (await client.get("/follow-ups", headers=auth(slp_token))).json()
    assert all(item["participant_code"] != "MUL-0012" for item in body["items"])


@pytest.mark.asyncio
async def test_completing_a_follow_up_removes_it_from_the_list(
    client: AsyncClient, slp_token: str
) -> None:
    listed = (await client.get("/follow-ups", headers=auth(slp_token))).json()["items"][0]
    code, timepoint = listed["participant_code"], listed["timepoint"]

    done = await client.post(
        f"/participants/{code}/follow-ups/{timepoint}/complete",
        json={},
        headers=auth(slp_token),
    )
    assert done.status_code == 200
    assert done.json()["completed_at"] is not None
    assert done.json()["overdue"] is False

    remaining = (await client.get("/follow-ups", headers=auth(slp_token))).json()["items"]
    assert not any(
        item["participant_code"] == code and item["timepoint"] == timepoint for item in remaining
    )


@pytest.mark.asyncio
async def test_completing_twice_is_rejected(client: AsyncClient, slp_token: str) -> None:
    listed = (await client.get("/follow-ups", headers=auth(slp_token))).json()["items"][0]
    code, timepoint = listed["participant_code"], listed["timepoint"]
    await client.post(
        f"/participants/{code}/follow-ups/{timepoint}/complete", json={}, headers=auth(slp_token)
    )
    again = await client.post(
        f"/participants/{code}/follow-ups/{timepoint}/complete", json={}, headers=auth(slp_token)
    )
    assert again.status_code == 409


@pytest.mark.asyncio
async def test_scheduling_without_a_baseline_recording_is_refused(
    client: AsyncClient, slp_token: str
) -> None:
    # MUL-0011 is enrolled with no recordings. Inventing a date from the
    # enrolment form would put a wrong one on a clinician's list.
    response = await client.post("/participants/MUL-0011/follow-ups", headers=auth(slp_token))
    assert response.status_code == 409
    assert response.json()["detail"] == "no_baseline_session"


@pytest.mark.asyncio
async def test_scheduling_is_idempotent(client: AsyncClient, slp_token: str) -> None:
    first = await client.post("/participants/MUL-0001/follow-ups", headers=auth(slp_token))
    second = await client.post("/participants/MUL-0001/follow-ups", headers=auth(slp_token))
    assert first.status_code == second.status_code == 200
    assert [i["due_on"] for i in first.json()] == [i["due_on"] for i in second.json()]


# --- notifications -----------------------------------------------------------


@pytest.mark.asyncio
async def test_notifications_are_scoped_to_the_caller(
    client: AsyncClient, slp_token: str, admin_token: str
) -> None:
    # A notification names a participant, so serving someone else's would leak a
    # clinical relationship.
    mine = (await client.get("/notifications", headers=auth(slp_token))).json()
    theirs = (await client.get("/notifications", headers=auth(admin_token))).json()
    assert mine["total"] > 0
    assert {n["id"] for n in mine["items"]} & {n["id"] for n in theirs["items"]} == set()


@pytest.mark.asyncio
async def test_marking_one_read(client: AsyncClient, slp_token: str) -> None:
    unread = (
        await client.get("/notifications", params={"unread_only": True}, headers=auth(slp_token))
    ).json()
    first = unread["items"][0]["id"]

    assert (
        await client.post(f"/notifications/{first}/read", headers=auth(slp_token))
    ).status_code == 204

    after = (
        await client.get("/notifications", params={"unread_only": True}, headers=auth(slp_token))
    ).json()
    assert first not in {n["id"] for n in after["items"]}


@pytest.mark.asyncio
async def test_marking_all_read(client: AsyncClient, slp_token: str) -> None:
    assert (
        await client.post("/notifications/read-all", headers=auth(slp_token))
    ).status_code == 204
    after = (
        await client.get("/notifications", params={"unread_only": True}, headers=auth(slp_token))
    ).json()
    assert after["total"] == 0


@pytest.mark.asyncio
async def test_cannot_mark_someone_elses_notification_read(
    client: AsyncClient, slp_token: str, admin_token: str
) -> None:
    mine = (await client.get("/notifications", headers=auth(slp_token))).json()
    assert mine["items"], "the demo data must give one clinician a notification"

    response = await client.post(
        f"/notifications/{mine['items'][0]['id']}/read", headers=auth(admin_token)
    )
    # 404, not 403: the same response either way, so this cannot be used to
    # discover that a notification exists for another clinician.
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_notification_payloads_are_parameters_not_sentences(
    client: AsyncClient, slp_token: str
) -> None:
    # The text is assembled from the translation catalogue at display time, so a
    # notification created in an English session still reads in Tamil.
    body = (await client.get("/notifications", headers=auth(slp_token))).json()
    for item in body["items"]:
        assert isinstance(item["payload"], dict)
        assert not any(" " in key for key in item["payload"])


# --- dashboard ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_dashboard_counts_the_cohort(client: AsyncClient, slp_token: str) -> None:
    body = (await client.get("/dashboard", headers=auth(slp_token))).json()
    assert body["active_participants"] == 11
    assert body["withdrawn_participants"] == 1
    assert sum(body["participants_by_group"].values()) == 11


@pytest.mark.asyncio
async def test_every_group_appears_even_at_zero(client: AsyncClient, slp_token: str) -> None:
    # A missing key renders as a blank tile rather than a zero, which reads as
    # "no data" instead of "none enrolled".
    body = (await client.get("/dashboard", headers=auth(slp_token))).json()
    assert set(body["participants_by_group"]) == {"g1", "g2", "g3"}


@pytest.mark.asyncio
async def test_the_dashboard_reports_video_states(client: AsyncClient, slp_token: str) -> None:
    body = (await client.get("/dashboard", headers=auth(slp_token))).json()
    assert body["videos_processing"] >= 1
    assert body["rerecord_requested"] >= 1


@pytest.mark.asyncio
async def test_a_parent_cannot_read_the_dashboard(client: AsyncClient, parent_token: str) -> None:
    assert (await client.get("/dashboard", headers=auth(parent_token))).status_code == 403
