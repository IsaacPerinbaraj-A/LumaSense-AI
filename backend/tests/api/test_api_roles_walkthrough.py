"""Every role, walked end to end.

The other suites test endpoints. This one tests *people*: for each of the four
roles, what a real session looks like, and — more importantly — where it stops.

Written as a walkthrough rather than a matrix because the interesting failures
are not "role X cannot call endpoint Y". They are the combinations nobody
thought about: a researcher who can see that recordings exist but must never
see one, a guardian who can add footage but must not read what it produced.

The four roles are deliberately not a ladder. A researcher reaches more
participants than a guardian and less media. An administrator reaches the
identity vault and has no business rating a child.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.laptop_safe

CHILD = "MUL-0001"


def auth(token: str) -> dict[str, str]:
    """Build an Authorization header.

    Args:
        token: the access token.

    Returns:
        The header.
    """
    return {"Authorization": f"Bearer {token}"}


async def _first_video_id(client: AsyncClient, token: str) -> str:
    """Find a video to exercise the media guards against.

    Args:
        client: the test client.
        token: a token that may list sessions.

    Returns:
        The video's id.
    """
    sessions = (await client.get(f"/participants/{CHILD}/sessions", headers=auth(token))).json()
    return str(sessions[0]["videos"][0]["id"])


# --- SLP: the full clinical workflow -----------------------------------------


@pytest.mark.asyncio
async def test_an_slp_can_work_a_participant_end_to_end(
    client: AsyncClient, slp_token: str
) -> None:
    """Everything a clinician does in one sitting.

    If any of these breaks, the product does not work — this is the primary
    user doing the primary job.
    """
    token = auth(slp_token)

    assert (await client.get("/dashboard", headers=token)).status_code == 200
    assert (await client.get("/participants", headers=token)).status_code == 200
    assert (await client.get(f"/participants/{CHILD}", headers=token)).status_code == 200
    assert (await client.get(f"/participants/{CHILD}/masking", headers=token)).status_code == 200
    assert (
        await client.get(f"/participants/{CHILD}/masking/explanation", headers=token)
    ).status_code == 200
    assert (await client.get(f"/participants/{CHILD}/ratings", headers=token)).status_code == 200
    assert (await client.get(f"/participants/{CHILD}/sessions", headers=token)).status_code == 200
    assert (await client.get("/follow-ups", headers=token)).status_code == 200
    assert (await client.get("/notifications", headers=token)).status_code == 200
    assert (await client.get("/reports", headers=token)).status_code == 200


@pytest.mark.asyncio
async def test_an_slp_cannot_read_a_participant_s_real_name(
    client: AsyncClient, slp_token: str
) -> None:
    """The vault is admin-only, and a clinician is not an administrator.

    403 rather than a redacted body: a redacted body would confirm the record
    exists and invite asking someone else for it.
    """
    response = await client.get(f"/participants/{CHILD}/identity", headers=auth(slp_token))

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_an_slp_cannot_administer_users(client: AsyncClient, slp_token: str) -> None:
    """Clinical authority and administrative authority are separate."""
    for path in ("/admin/users", "/admin/audit", "/admin/retention"):
        response = await client.get(path, headers=auth(slp_token))
        assert response.status_code == 403, f"{path} returned {response.status_code}"


# --- researcher: data without faces ------------------------------------------


@pytest.mark.asyncio
async def test_a_researcher_reads_clinical_data(client: AsyncClient, researcher_token: str) -> None:
    """Pseudonymised clinical data is exactly what the study is for."""
    token = auth(researcher_token)

    assert (await client.get("/participants", headers=token)).status_code == 200
    assert (await client.get(f"/participants/{CHILD}/ratings", headers=token)).status_code == 200
    assert (await client.get(f"/participants/{CHILD}/sessions", headers=token)).status_code == 200


@pytest.mark.asyncio
async def test_a_researcher_never_reaches_a_child_s_face(
    client: AsyncClient, researcher_token: str, slp_token: str
) -> None:
    """The sharpest line in the role model.

    A researcher may know a recording exists and what state it is in. Video
    identifies a child however it is stored, and no amount of pseudonymisation
    changes that.
    """
    video_id = await _first_video_id(client, slp_token)

    playback = await client.post(f"/videos/{video_id}/playback-url", headers=auth(researcher_token))
    assert playback.status_code == 403

    analyse = await client.post(f"/videos/{video_id}/analyse", headers=auth(researcher_token))
    assert analyse.status_code == 403


@pytest.mark.asyncio
async def test_a_researcher_cannot_write_a_clinical_record(
    client: AsyncClient, researcher_token: str
) -> None:
    """Reading the study's data is not the same as producing it."""
    response = await client.put(
        f"/participants/{CHILD}/overall-level/baseline",
        json={"level": 3, "rationale": "no"},
        headers=auth(researcher_token),
    )

    assert response.status_code == 403


# --- admin: the vault, and its cost ------------------------------------------


@pytest.mark.asyncio
async def test_an_admin_can_read_the_vault_and_it_is_audited(
    client: AsyncClient, admin_token: str
) -> None:
    """Re-identification is possible, deliberately, and never quiet.

    An audit entry that could be skipped would make the whole vault design
    decorative — the protection is not that nobody can read a name, it is that
    nobody can read one unnoticed.
    """
    before = (await client.get("/admin/audit", headers=auth(admin_token))).json()["total"]

    read = await client.get(f"/participants/{CHILD}/identity", headers=auth(admin_token))
    assert read.status_code in {200, 404}, read.text

    after = (await client.get("/admin/audit", headers=auth(admin_token))).json()["total"]
    assert after > before, "reading the vault left no trace"


@pytest.mark.asyncio
async def test_an_admin_can_administer(client: AsyncClient, admin_token: str) -> None:
    """User management, the audit log and retention."""
    token = auth(admin_token)

    assert (await client.get("/admin/users", headers=token)).status_code == 200
    assert (await client.get("/admin/audit", headers=token)).status_code == 200
    assert (await client.get("/admin/retention", headers=token)).status_code == 200


# --- everyone: the boundary that is not about roles --------------------------


@pytest.mark.asyncio
async def test_no_role_reaches_anything_without_a_token(client: AsyncClient) -> None:
    """Authorisation is a dependency, so a route that forgets it does not exist.

    This is the check that the pattern actually held across every router.
    """
    for path in (
        "/dashboard",
        "/participants",
        f"/participants/{CHILD}",
        f"/participants/{CHILD}/identity",
        "/admin/users",
        "/admin/audit",
        "/reports",
        "/follow-ups",
        "/notifications",
    ):
        response = await client.get(path)
        assert response.status_code == 401, f"{path} returned {response.status_code}"


@pytest.mark.asyncio
async def test_health_is_the_only_thing_open(client: AsyncClient) -> None:
    """A liveness probe cannot hold a credential, and reveals nothing."""
    response = await client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert set(body) <= {"status", "mode", "version"}, "health must not leak configuration"


# --- the media route: the one endpoint with no bearer token ------------------


@pytest.mark.asyncio
async def test_the_media_route_refuses_without_a_valid_signature(client: AsyncClient) -> None:
    """It is unauthenticated by necessity, not by oversight.

    A browser will not attach an Authorization header to a `<video>` element's
    request, so the signature in the URL *is* the credential — the same bargain
    MinIO's presigned URLs make. What must hold is that no signature, a wrong
    signature, and a file that does not exist all answer identically. Object
    keys are predictable by design, so a route that distinguished them would let
    anyone enumerate which children have recordings.
    """
    key = "videos/MUL-0001/baseline/a1/whatever.mp4"

    for query in ("", "?token=", "?token=deadbeef"):
        response = await client.get(f"/media/{key}{query}")
        assert response.status_code == 404, f"{query!r} returned {response.status_code}"
        assert response.json()["detail"] == "not_found"
