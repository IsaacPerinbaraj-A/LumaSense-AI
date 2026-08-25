"""Authentication and authorisation.

The tests that matter most here are the negative ones. An endpoint that returns
the right data to the right person is easy to notice when it breaks; an endpoint
that also returns it to the wrong person is not.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.laptop_safe

SLP = "slp1@niepmd.example"
ADMIN = "admin@niepmd.example"
RESEARCHER = "researcher@niepmd.example"
PARENT = "parent1@example.com"
PASSWORD = "LumaSense#Demo2026"  # noqa: S105  the seeded demo password


# --- signing in --------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_valid_sign_in_returns_a_token_pair(client: AsyncClient) -> None:
    response = await client.post("/auth/login", json={"email": SLP, "password": PASSWORD})
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"  # noqa: S105  a type name, not a credential
    assert body["access_token"] and body["refresh_token"]
    assert body["expires_in"] > 0


@pytest.mark.asyncio
async def test_email_is_not_case_sensitive(client: AsyncClient) -> None:
    response = await client.post("/auth/login", json={"email": SLP.upper(), "password": PASSWORD})
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_an_unknown_email_and_a_wrong_password_are_indistinguishable(
    client: AsyncClient,
) -> None:
    # Staff addresses at NIEPMD are guessable from a public directory. A
    # different status or body here would confirm which ones exist.
    unknown = await client.post(
        "/auth/login", json={"email": "nobody@niepmd.example", "password": PASSWORD}
    )
    wrong = await client.post("/auth/login", json={"email": SLP, "password": "wrong-password"})

    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json() == {"detail": "invalid_credentials"}


@pytest.mark.asyncio
async def test_a_deactivated_account_cannot_sign_in(
    client: AsyncClient, deactivated_email: str
) -> None:
    response = await client.post(
        "/auth/login", json={"email": deactivated_email, "password": PASSWORD}
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "account_inactive"


@pytest.mark.asyncio
async def test_a_failed_sign_in_is_audited(client: AsyncClient, admin_token: str) -> None:
    await client.post("/auth/login", json={"email": SLP, "password": "wrong-password"})
    log = await client.get(
        "/admin/audit",
        params={"action": "login_failed"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert log.status_code == 200
    assert log.json()["total"] >= 1


# --- tokens ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_no_token_is_rejected(client: AsyncClient) -> None:
    assert (await client.get("/auth/me")).status_code == 401


@pytest.mark.asyncio
async def test_a_garbage_token_is_rejected(client: AsyncClient) -> None:
    response = await client.get("/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert response.status_code == 401
    assert response.json()["detail"] == "invalid_token"


@pytest.mark.asyncio
async def test_a_refresh_token_is_not_accepted_as_a_bearer_token(client: AsyncClient) -> None:
    # It is a validly signed JWT from the same issuer. Without the type claim
    # it would work, handing a seven-day credential to anything that should
    # only ever have had thirty minutes.
    tokens = (await client.post("/auth/login", json={"email": SLP, "password": PASSWORD})).json()
    response = await client.get(
        "/auth/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"}
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_an_access_token_cannot_be_used_to_refresh(client: AsyncClient) -> None:
    tokens = (await client.post("/auth/login", json={"email": SLP, "password": PASSWORD})).json()
    response = await client.post("/auth/refresh", json={"refresh_token": tokens["access_token"]})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_issues_a_working_token(client: AsyncClient) -> None:
    tokens = (await client.post("/auth/login", json={"email": SLP, "password": PASSWORD})).json()
    refreshed = await client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200

    me = await client.get(
        "/auth/me", headers={"Authorization": f"Bearer {refreshed.json()['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["email"] == SLP


@pytest.mark.asyncio
async def test_a_token_stops_working_once_the_account_is_deactivated(
    client: AsyncClient, admin_token: str
) -> None:
    # The user row is re-read on every request rather than trusted from the
    # token, so revocation is immediate instead of lagging by the token
    # lifetime. That is the whole reason for the extra query.
    tokens = (
        await client.post("/auth/login", json={"email": RESEARCHER, "password": PASSWORD})
    ).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert (await client.get("/auth/me", headers=headers)).status_code == 200

    users = await client.get(
        "/admin/users",
        params={"role": "researcher"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    user_id = users.json()["items"][0]["id"]
    await client.patch(
        f"/admin/users/{user_id}",
        json={"active": False},
        headers={"Authorization": f"Bearer {admin_token}"},
    )

    assert (await client.get("/auth/me", headers=headers)).status_code == 403


# --- role boundaries ---------------------------------------------------------


@pytest.mark.asyncio
async def test_a_parent_cannot_read_clinical_data(client: AsyncClient, parent_token: str) -> None:
    response = await client.get(
        "/participants", headers={"Authorization": f"Bearer {parent_token}"}
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_a_researcher_can_read_clinical_data(
    client: AsyncClient, researcher_token: str
) -> None:
    response = await client.get(
        "/participants", headers={"Authorization": f"Bearer {researcher_token}"}
    )
    assert response.status_code == 200


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["/admin/users", "/admin/audit"])
async def test_only_an_administrator_reaches_the_admin_endpoints(
    client: AsyncClient, slp_token: str, admin_token: str, path: str
) -> None:
    assert (
        await client.get(path, headers={"Authorization": f"Bearer {slp_token}"})
    ).status_code == 403
    assert (
        await client.get(path, headers={"Authorization": f"Bearer {admin_token}"})
    ).status_code == 200


@pytest.mark.asyncio
async def test_a_researcher_cannot_enrol_a_participant(
    client: AsyncClient, researcher_token: str, enrolment_payload: dict[str, object]
) -> None:
    # Reading pseudonymised data is their whole role; writing clinical records
    # is not.
    response = await client.post(
        "/participants",
        json=enrolment_payload,
        headers={"Authorization": f"Bearer {researcher_token}"},
    )
    assert response.status_code == 403


# --- changing your own password ---------------------------------------------


@pytest.mark.asyncio
async def test_changing_a_password_requires_the_current_one(
    client: AsyncClient, slp_token: str
) -> None:
    response = await client.post(
        "/auth/password",
        json={"current_password": "not-it", "new_password": "a-much-longer-password"},
        headers={"Authorization": f"Bearer {slp_token}"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_a_changed_password_takes_effect(client: AsyncClient) -> None:
    tokens = (await client.post("/auth/login", json={"email": SLP, "password": PASSWORD})).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    new_password = "correct-horse-battery-staple"  # noqa: S105

    changed = await client.post(
        "/auth/password",
        json={"current_password": PASSWORD, "new_password": new_password},
        headers=headers,
    )
    assert changed.status_code == 204

    assert (
        await client.post("/auth/login", json={"email": SLP, "password": PASSWORD})
    ).status_code == 401
    assert (
        await client.post("/auth/login", json={"email": SLP, "password": new_password})
    ).status_code == 200


@pytest.mark.asyncio
async def test_a_short_password_is_rejected(client: AsyncClient, slp_token: str) -> None:
    response = await client.post(
        "/auth/password",
        json={"current_password": PASSWORD, "new_password": "short"},
        headers={"Authorization": f"Bearer {slp_token}"},
    )
    assert response.status_code == 422


# --- health ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_health_needs_no_authentication(client: AsyncClient) -> None:
    # A liveness probe that requires a token cannot run before the service is up.
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
