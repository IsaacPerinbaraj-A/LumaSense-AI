"""What a parent account can and cannot reach.

Role guards answer "may this kind of user do this at all". For a parent that is
only half the question: every parent holds the same role, so without a second
check keyed to the individual, one family's account reaches every family's
recordings. These tests are that second check.

The seeded links matter to reading them: ``parent1@example.com`` is guardian of
MUL-0001 and **not** of MUL-0002, which belongs to ``parent2``.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.laptop_safe

#: A child this parent is guardian of.
OWN_CHILD = "MUL-0001"

#: A real child belonging to a different family.
OTHER_CHILD = "MUL-0002"


def auth(token: str) -> dict[str, str]:
    """Build an Authorization header.

    Args:
        token: the access token.

    Returns:
        The header.
    """
    return {"Authorization": f"Bearer {token}"}


# --- what a guardian may do --------------------------------------------------


@pytest.mark.asyncio
async def test_a_guardian_sees_their_own_child_s_sessions(
    client: AsyncClient, parent_token: str
) -> None:
    """The app cannot show a family what to record next without this."""
    response = await client.get(f"/participants/{OWN_CHILD}/sessions", headers=auth(parent_token))

    assert response.status_code == 200, response.text
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_a_guardian_can_reserve_an_upload_for_their_own_child(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    """Recording their own child is the entire purpose of the parent app.

    Until this worked, the app could record all five activities and had nowhere
    to send them.
    """
    # The SLP schedules the session; the parent fills it. A timepoint is a
    # study-protocol fact, not a household one.
    created = (
        await client.post(
            f"/participants/{OWN_CHILD}/sessions",
            json={"timepoint": "m6"},
            headers=auth(slp_token),
        )
    ).json()

    response = await client.post(
        f"/sessions/{created['id']}/uploads",
        params={"activity": "a1"},
        headers=auth(parent_token),
    )

    assert response.status_code == 201, response.text


# --- what a guardian may not do ----------------------------------------------


@pytest.mark.asyncio
async def test_a_guardian_cannot_see_another_family_s_child(
    client: AsyncClient, parent_token: str
) -> None:
    """404, deliberately, rather than 403.

    A 403 would confirm the participant exists, which is itself a disclosure to
    someone with no right to know.
    """
    response = await client.get(f"/participants/{OTHER_CHILD}/sessions", headers=auth(parent_token))

    assert response.status_code == 404, response.text


@pytest.mark.asyncio
async def test_a_guardian_cannot_upload_into_another_family_s_session(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    """The sharpest edge: uploading footage against the wrong child's record."""
    created = (
        await client.post(
            f"/participants/{OTHER_CHILD}/sessions",
            json={"timepoint": "m6"},
            headers=auth(slp_token),
        )
    ).json()

    response = await client.post(
        f"/sessions/{created['id']}/uploads",
        params={"activity": "a1"},
        headers=auth(parent_token),
    )

    assert response.status_code == 404, response.text


@pytest.mark.asyncio
async def test_a_guardian_cannot_schedule_a_session(client: AsyncClient, parent_token: str) -> None:
    """A session carries a timepoint, which places a recording in the study.

    A family scheduling their own m6 at home could file a recording under the
    wrong arm of the protocol. The SLP schedules; the parent records.
    """
    response = await client.post(
        f"/participants/{OWN_CHILD}/sessions",
        json={"timepoint": "m12"},
        headers=auth(parent_token),
    )

    assert response.status_code == 403, response.text


@pytest.mark.asyncio
async def test_a_guardian_reaches_nothing_clinical(client: AsyncClient, parent_token: str) -> None:
    """Opening the door for recording must not open it for everything else.

    A parent may add footage of their own child. They may not read a rating, a
    profile, a prognosis, or anyone's audit trail — even their own child's.
    Those are clinical records, discussed with a clinician rather than browsed.
    """
    for path in (
        f"/participants/{OWN_CHILD}",
        f"/participants/{OWN_CHILD}/ratings",
        f"/participants/{OWN_CHILD}/masking",
        f"/results/profile/{OWN_CHILD}",
        f"/results/prediction/{OWN_CHILD}",
        "/admin/audit",
    ):
        response = await client.get(path, headers=auth(parent_token))
        assert response.status_code == 403, f"{path} returned {response.status_code}"


@pytest.mark.asyncio
async def test_a_guardian_cannot_see_video_or_trigger_analysis(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    """Playback and analysis stay with staff.

    A parent recorded the footage, which is not the same as being entitled to
    stream it back on demand or to spend GPU time on it.
    """
    sessions = (
        await client.get(f"/participants/{OWN_CHILD}/sessions", headers=auth(slp_token))
    ).json()
    video_id = sessions[0]["videos"][0]["id"]

    for path in (f"/videos/{video_id}/playback-url", f"/videos/{video_id}/analyse"):
        response = await client.post(path, headers=auth(parent_token))
        assert response.status_code == 403, f"{path} returned {response.status_code}"
