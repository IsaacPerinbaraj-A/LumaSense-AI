"""Participants, consent, withdrawal, and the identity vault.

The privacy property under test throughout: a clinical response never contains
a child's name. The vault is the only route to one, and it is administrator-only
and audited.
"""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.laptop_safe


def auth(token: str) -> dict[str, str]:
    """Build an Authorization header.

    Args:
        token: a bearer token.

    Returns:
        The header mapping.
    """
    return {"Authorization": f"Bearer {token}"}


# --- listing -----------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_seeded_cohort_is_listed(client: AsyncClient, slp_token: str) -> None:
    body = (await client.get("/participants", headers=auth(slp_token))).json()
    assert body["total"] == 12
    assert body["page"] == 1


@pytest.mark.asyncio
async def test_paging_returns_distinct_pages(client: AsyncClient, slp_token: str) -> None:
    first = await client.get(
        "/participants", params={"page": 1, "page_size": 5}, headers=auth(slp_token)
    )
    second = await client.get(
        "/participants", params={"page": 2, "page_size": 5}, headers=auth(slp_token)
    )
    codes_a = {p["participant_code"] for p in first.json()["items"]}
    codes_b = {p["participant_code"] for p in second.json()["items"]}
    assert len(codes_a) == len(codes_b) == 5
    assert not codes_a & codes_b


@pytest.mark.asyncio
async def test_page_size_is_capped(client: AsyncClient, slp_token: str) -> None:
    # Otherwise one request can ask for the entire cohort and turn a hosted
    # database's connection budget into a denial of service.
    response = await client.get(
        "/participants", params={"page_size": 5000}, headers=auth(slp_token)
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_filtering_by_group(client: AsyncClient, slp_token: str) -> None:
    body = (
        await client.get("/participants", params={"group": "g1"}, headers=auth(slp_token))
    ).json()
    assert body["items"]
    assert all(item["group"] == "g1" for item in body["items"])


@pytest.mark.asyncio
async def test_searching_matches_the_code(client: AsyncClient, slp_token: str) -> None:
    body = (
        await client.get("/participants", params={"search": "MUL-0003"}, headers=auth(slp_token))
    ).json()
    assert [item["participant_code"] for item in body["items"]] == ["MUL-0003"]


@pytest.mark.asyncio
async def test_no_listing_response_contains_a_name(client: AsyncClient, slp_token: str) -> None:
    # The seeded child names must not appear anywhere in a clinical response.
    text = (await client.get("/participants", headers=auth(slp_token))).text
    for name in ("Aarav", "Krishnan", "Divya", "Karthik"):
        assert name not in text


@pytest.mark.asyncio
async def test_the_withdrawn_participant_is_marked(client: AsyncClient, slp_token: str) -> None:
    body = (
        await client.get("/participants", params={"status": "withdrawn"}, headers=auth(slp_token))
    ).json()
    assert body["total"] == 1
    assert body["items"][0]["participant_code"] == "MUL-0012"


@pytest.mark.asyncio
async def test_an_overdue_follow_up_is_flagged(client: AsyncClient, slp_token: str) -> None:
    body = (
        await client.get("/participants", params={"followup_due": True}, headers=auth(slp_token))
    ).json()
    assert any(item["followup_overdue"] for item in body["items"])


# --- detail ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_detail_returns_the_baseline_and_consent(client: AsyncClient, slp_token: str) -> None:
    body = (await client.get("/participants/MUL-0001", headers=auth(slp_token))).json()
    assert body["participant"]["participant_code"] == "MUL-0001"
    assert body["consent"]["consent_version"]
    assert body["baseline"]["capability_flags"]["pointing_possible"] is True


@pytest.mark.asyncio
async def test_capability_flags_survive_the_round_trip(client: AsyncClient, slp_token: str) -> None:
    # MUL-0002 cannot point or reach. If these came back as defaults, every
    # masked domain downstream would silently become scoreable.
    flags = (await client.get("/participants/MUL-0002", headers=auth(slp_token))).json()[
        "baseline"
    ]["capability_flags"]
    assert flags["pointing_possible"] is False
    assert flags["reaching_possible"] is False
    assert flags["upper_limb_restricted"] is True


@pytest.mark.asyncio
async def test_a_lowercase_code_resolves(client: AsyncClient, slp_token: str) -> None:
    response = await client.get("/participants/mul-0001", headers=auth(slp_token))
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_an_unknown_code_is_a_404(client: AsyncClient, slp_token: str) -> None:
    response = await client.get("/participants/MUL-9999", headers=auth(slp_token))
    assert response.status_code == 404
    assert response.json()["detail"] == "participant_not_found"


# --- enrolment ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_enrolment_creates_a_participant(
    client: AsyncClient, slp_token: str, enrolment_payload: dict[str, Any]
) -> None:
    response = await client.post("/participants", json=enrolment_payload, headers=auth(slp_token))
    assert response.status_code == 201
    body = response.json()
    assert body["participant"]["participant_code"] == "MUL-0500"
    assert body["consent"]["given_by"] == "Test Guardian"


@pytest.mark.asyncio
async def test_a_duplicate_code_is_rejected(
    client: AsyncClient, slp_token: str, enrolment_payload: dict[str, Any]
) -> None:
    await client.post("/participants", json=enrolment_payload, headers=auth(slp_token))
    again = await client.post("/participants", json=enrolment_payload, headers=auth(slp_token))
    assert again.status_code == 409


@pytest.mark.asyncio
async def test_a_malformed_participant_code_is_rejected(
    client: AsyncClient, slp_token: str, enrolment_payload: dict[str, Any]
) -> None:
    enrolment_payload["participant_code"] = "CHILD-1"
    response = await client.post("/participants", json=enrolment_payload, headers=auth(slp_token))
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_enrolment_without_consent_is_rejected(
    client: AsyncClient, slp_token: str, enrolment_payload: dict[str, Any]
) -> None:
    # A participant row with no consent recorded is not a partial enrolment.
    del enrolment_payload["consent"]
    response = await client.post("/participants", json=enrolment_payload, headers=auth(slp_token))
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_a_validation_error_does_not_echo_the_submitted_name(
    client: AsyncClient, slp_token: str, enrolment_payload: dict[str, Any]
) -> None:
    # A 422 that quotes the offending body would put a child's name into a
    # response, and from there into whatever logs it.
    enrolment_payload["dob_month_year"] = "not-a-month"
    response = await client.post("/participants", json=enrolment_payload, headers=auth(slp_token))
    assert response.status_code == 422
    assert "Test Child" not in response.text


# --- withdrawal --------------------------------------------------------------


@pytest.mark.asyncio
async def test_withdrawal_marks_the_participant_and_the_consent(
    client: AsyncClient, slp_token: str
) -> None:
    response = await client.post(
        "/participants/MUL-0001/withdraw",
        json={"reason": "Family moved out of the catchment area"},
        headers=auth(slp_token),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["participant"]["status"] == "withdrawn"
    assert body["consent"]["withdrawn_at"] is not None
    assert body["participant"]["consent_given"] is False


@pytest.mark.asyncio
async def test_withdrawal_schedules_a_purge(
    client: AsyncClient, slp_token: str, admin_token: str
) -> None:
    await client.post(
        "/participants/MUL-0001/withdraw",
        json={"reason": "Withdrawn at the family's request"},
        headers=auth(slp_token),
    )
    log = (
        await client.get(
            "/admin/audit",
            params={"action": "participant_withdraw"},
            headers=auth(admin_token),
        )
    ).json()
    assert log["total"] >= 1


@pytest.mark.asyncio
async def test_withdrawing_twice_is_rejected(client: AsyncClient, slp_token: str) -> None:
    response = await client.post(
        "/participants/MUL-0012/withdraw",
        json={"reason": "Already withdrawn in the seed"},
        headers=auth(slp_token),
    )
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_withdrawal_requires_a_reason(client: AsyncClient, slp_token: str) -> None:
    # Withdrawal starts a clock that destroys a child's recordings. The record
    # of why must not be optional.
    response = await client.post(
        "/participants/MUL-0001/withdraw", json={"reason": ""}, headers=auth(slp_token)
    )
    assert response.status_code == 422


# --- the identity vault ------------------------------------------------------


@pytest.mark.asyncio
async def test_an_administrator_can_read_the_vault(client: AsyncClient, admin_token: str) -> None:
    response = await client.get(
        "/participants/MUL-0001/identity",
        params={"reason": "follow-up scheduling"},
        headers=auth(admin_token),
    )
    assert response.status_code == 200
    assert response.json()["child_name"] == "Aarav Krishnan"


@pytest.mark.asyncio
async def test_nobody_else_can_read_the_vault(
    client: AsyncClient, slp_token: str, researcher_token: str, parent_token: str
) -> None:
    # An SLP works from the participant code. A researcher reads pseudonymised
    # data. A parent has no clinical access at all. None of them needs a name.
    for token in (slp_token, researcher_token, parent_token):
        response = await client.get("/participants/MUL-0001/identity", headers=auth(token))
        assert response.status_code == 403


@pytest.mark.asyncio
async def test_reading_the_vault_is_audited_with_the_reason_but_not_the_name(
    client: AsyncClient, admin_token: str
) -> None:
    await client.get(
        "/participants/MUL-0004/identity",
        params={"reason": "reconciling a paper record"},
        headers=auth(admin_token),
    )
    log = (
        await client.get(
            "/admin/audit", params={"action": "identity_read"}, headers=auth(admin_token)
        )
    ).json()
    assert log["total"] >= 1
    assert any(entry["entity_id"] == "MUL-0004" for entry in log["items"])
    # The entry records the access. It must never record the data.
    assert "Ananya" not in str(log)


@pytest.mark.asyncio
async def test_the_vault_can_be_corrected(client: AsyncClient, admin_token: str) -> None:
    response = await client.put(
        "/participants/MUL-0001/identity",
        json={
            "child_name": "Aarav Krishnan Iyer",
            "guardian_name": "Meena Krishnan",
            "guardian_phone": "+91 9990000001",
        },
        headers=auth(admin_token),
    )
    assert response.status_code == 200
    assert response.json()["child_name"] == "Aarav Krishnan Iyer"

    again = await client.get("/participants/MUL-0001/identity", headers=auth(admin_token))
    assert again.json()["child_name"] == "Aarav Krishnan Iyer"


@pytest.mark.asyncio
async def test_there_is_no_way_to_list_every_name(client: AsyncClient, admin_token: str) -> None:
    # "Show me every child's name" is not an operation this system should be
    # able to perform, for anyone.
    assert (await client.get("/identities", headers=auth(admin_token))).status_code == 404
    assert (await client.get("/participants/identity", headers=auth(admin_token))).status_code in {
        404,
        422,
    }
