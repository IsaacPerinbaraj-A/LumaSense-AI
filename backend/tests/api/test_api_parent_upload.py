"""The parent app's two missing pieces: "my children", and somewhere to send it.

``test_api_parent_access.py`` pins what a guardian may *not* reach. This file
pins the other half — the path a family actually walks — and the ways it must
refuse.

Two things it exists to keep honest:

**A reserved slot is not a recording.** Every video row is created before any
bytes move, and ``uploaded_at`` is set by the database at that moment. Whether
footage arrived is answered by ``size_bytes``, and a route that confused the two
would report a measurement that was never taken as one that passed.

**A refusal must leave nothing behind.** The body is streamed through a
temporary file, so a rejected upload that left a child's recording in the system
temporary directory would be worse than the upload it refused.

**Only the client knows what it can do, and what it measured.** Which protocol a
ticket points at is asked for, not inferred from the server's own configuration:
the same deployment serves a phone that speaks tus and a browser that does not.
And a frame rate the client could not measure stays NULL rather than being filled
in from the protocol's target, which would put a number nobody measured where a
measurement belongs.

The seeded links matter to reading this: ``parent1@example.com`` is guardian of
MUL-0001 and **not** of MUL-0002, which belongs to ``parent2``.
"""

from __future__ import annotations

import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from httpx import AsyncClient

from lumasense_api.api.routers.media import TEMP_UPLOAD_PREFIX
from lumasense_api.settings import get_settings
from lumasense_api.storage import get_storage, object_key
from lumasense_shared import Activity

pytestmark = pytest.mark.laptop_safe

#: A child parent1 is guardian of.
OWN_CHILD = "MUL-0001"

#: A real child belonging to a different family.
OTHER_CHILD = "MUL-0002"

#: A child with no recordings at all, so a fresh session starts empty.
EMPTY_CHILD = "MUL-0011"

#: A withdrawn child. parent1 is their guardian, and must still see them.
WITHDRAWN_CHILD = "MUL-0012"

#: Stand-in for a recording. The bytes are never decoded — mock storage keeps
#: key names only — so what matters is the length and the media type.
FOOTAGE = b"\x00\x01\x02\x03" * 512

#: The query parameters a client measures on the device. The pipeline's quality
#: control is the authority on whether a recording is usable; these are recorded,
#: not trusted.
MEASURED = {"duration_s": 122.5, "width": 1920, "height": 1080, "fps": 30.0}

#: What a browser that could not read a frame rate off its own MediaRecorder
#: stream sends. The omission is the point.
MEASURED_WITHOUT_FPS = {key: value for key, value in MEASURED.items() if key != "fps"}

MP4 = {"Content-Type": "video/mp4"}

WEBM = {"Content-Type": "video/webm"}

#: A plausible sidecar URL. Nothing connects to it — what is under test is which
#: endpoint the ticket names, not whether tusd answers.
SIDECAR = "https://lumasense.niepmd.example/files/"


def auth(token: str) -> dict[str, str]:
    """Build an Authorization header.

    Args:
        token: the access token.

    Returns:
        The header.
    """
    return {"Authorization": f"Bearer {token}"}


def leftover_temp_uploads() -> list[Path]:
    """Every upload temporary file still sitting in the system temp directory.

    Returns:
        The paths, which must always be empty once a request has finished.
    """
    return sorted(Path(tempfile.gettempdir()).glob(f"{TEMP_UPLOAD_PREFIX}*"))


async def reserve(
    client: AsyncClient,
    slp_token: str,
    code: str,
    activity: str = "a1",
    timepoint: str = "m6",
) -> str:
    """Open a session and reserve one activity slot in it.

    The SLP schedules and the parent fills: a timepoint places a recording in
    the study protocol, which is not a household decision.

    Args:
        client: the test client.
        slp_token: a clinician's token.
        code: the participant code.
        activity: which activity to reserve.
        timepoint: the session's timepoint.

    Returns:
        The reserved video's id.
    """
    created = await client.post(
        f"/participants/{code}/sessions",
        json={"timepoint": timepoint},
        headers=auth(slp_token),
    )
    assert created.status_code == 201, created.text

    ticket = await client.post(
        f"/sessions/{created.json()['id']}/uploads",
        params={"activity": activity},
        headers=auth(slp_token),
    )
    assert ticket.status_code == 201, ticket.text
    return str(ticket.json()["video_id"])


@pytest.fixture
def tiny_upload_cap(monkeypatch: pytest.MonkeyPatch) -> Iterator[int]:
    """Shrink the upload cap so the 413 path costs a few kilobytes to reach.

    Yields:
        The cap now in force, in bytes.
    """
    cap = 1024
    monkeypatch.setenv("LUMASENSE_MAX_UPLOAD_BYTES", str(cap))
    get_settings.cache_clear()
    try:
        yield cap
    finally:
        get_settings.cache_clear()


@pytest.fixture
def tus_sidecar(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Configure a tusd sidecar, as the NIEPMD deployment does.

    Mock mode has none, so without this every ticket is direct and the choice
    the transport parameter exists to make is never exercised.

    Yields:
        The sidecar endpoint now configured.
    """
    monkeypatch.setenv("LUMASENSE_TUS_ENDPOINT", SIDECAR)
    get_settings.cache_clear()
    try:
        yield SIDECAR
    finally:
        get_settings.cache_clear()


# --- POST /sessions/{id}/uploads: which transport ----------------------------


@pytest.mark.asyncio
async def test_a_browser_gets_the_direct_route_even_where_a_sidecar_runs(
    client: AsyncClient, slp_token: str, tus_sidecar: str
) -> None:
    """The bug: a browser ships no tus client, and the server cannot know that.

    NIEPMD's stack runs tusd for the mobile app and serves the web recorder from
    the same compose file. Choosing on configuration alone handed every web
    ticket ``upload_mode=tus``, and the browser could not upload a single byte.
    """
    created = (
        await client.post(
            f"/participants/{EMPTY_CHILD}/sessions",
            json={"timepoint": "baseline"},
            headers=auth(slp_token),
        )
    ).json()

    body = (
        await client.post(
            f"/sessions/{created['id']}/uploads",
            params={"activity": "a1", "transport": "direct"},
            headers=auth(slp_token),
        )
    ).json()

    assert body["upload_mode"] == "direct"
    assert body["upload_endpoint"] == f"/uploads/{body['video_id']}/content"
    assert tus_sidecar not in body["upload_endpoint"]


@pytest.mark.asyncio
async def test_a_client_that_asks_for_nothing_still_gets_the_sidecar(
    client: AsyncClient, slp_token: str, tus_sidecar: str
) -> None:
    # The default is what keeps the mobile app working unchanged: it speaks tus,
    # sends no transport, and must still be resumed rather than restarted after a
    # dropped connection.
    created = (
        await client.post(
            f"/participants/{EMPTY_CHILD}/sessions",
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

    assert body["upload_mode"] == "tus"
    assert body["upload_endpoint"] == tus_sidecar


@pytest.mark.asyncio
async def test_asking_for_tus_with_no_sidecar_falls_back_rather_than_failing(
    client: AsyncClient, slp_token: str
) -> None:
    # No tusd in mock mode. A ticket naming an endpoint that does not exist would
    # fail on a parent's phone after the recording is made.
    created = (
        await client.post(
            f"/participants/{EMPTY_CHILD}/sessions",
            json={"timepoint": "baseline"},
            headers=auth(slp_token),
        )
    ).json()

    body = (
        await client.post(
            f"/sessions/{created['id']}/uploads",
            params={"activity": "a3", "transport": "tus"},
            headers=auth(slp_token),
        )
    ).json()

    assert body["upload_mode"] == "direct"
    assert body["upload_endpoint"] == f"/uploads/{body['video_id']}/content"


@pytest.mark.asyncio
async def test_an_unknown_transport_is_refused_rather_than_guessed(
    client: AsyncClient, slp_token: str
) -> None:
    # A typo must not resolve to whichever branch happens to be the else.
    created = (
        await client.post(
            f"/participants/{EMPTY_CHILD}/sessions",
            json={"timepoint": "baseline"},
            headers=auth(slp_token),
        )
    ).json()

    response = await client.post(
        f"/sessions/{created['id']}/uploads",
        params={"activity": "a4", "transport": "http"},
        headers=auth(slp_token),
    )

    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_reserving_in_another_family_s_session_says_session_not_found(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    # `participant_not_found` on a path that names a session would confirm the
    # session exists and belongs to somebody else — a 403 by another name.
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
    assert response.json()["detail"] == "session_not_found"


# --- GET /me/children --------------------------------------------------------


@pytest.mark.asyncio
async def test_a_guardian_sees_only_their_own_children(
    client: AsyncClient, parent_token: str
) -> None:
    body = (await client.get("/me/children", headers=auth(parent_token))).json()

    codes = {child["participant_code"] for child in body}
    assert OWN_CHILD in codes
    # Every parent holds the same role, so the role guard alone would hand one
    # family the whole cohort.
    assert OTHER_CHILD not in codes


@pytest.mark.asyncio
async def test_the_child_list_carries_no_clinical_content(
    client: AsyncClient, parent_token: str
) -> None:
    response = await client.get("/me/children", headers=auth(parent_token))

    assert response.status_code == 200
    # A rating, a level, a diagnosis group or a name here would be a disclosure
    # the guardian is meant to receive from a clinician, not from an app.
    for field in ("rating", "overall_level", "group", "child_name", "domain"):
        assert field not in response.text


@pytest.mark.asyncio
async def test_the_protocol_length_comes_from_the_catalogue(
    client: AsyncClient, parent_token: str
) -> None:
    body = (await client.get("/me/children", headers=auth(parent_token))).json()

    assert body
    assert all(child["activities_total"] == len(Activity) for child in body)


@pytest.mark.asyncio
async def test_a_withdrawn_child_still_appears_with_no_open_session(
    client: AsyncClient, parent_token: str
) -> None:
    # A child who silently vanished would read as a fault in the app. The family
    # needs to see why they cannot record.
    body = (await client.get("/me/children", headers=auth(parent_token))).json()

    withdrawn = [c for c in body if c["participant_code"] == WITHDRAWN_CHILD]
    assert withdrawn, f"{WITHDRAWN_CHILD} is missing from the guardian's list"
    assert withdrawn[0]["withdrawn"] is True
    assert withdrawn[0]["has_open_session"] is False
    assert withdrawn[0]["open_session_id"] is None


@pytest.mark.asyncio
async def test_a_reserved_slot_is_not_a_recorded_activity(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    # The row exists and the key is reserved, but nothing has arrived. Counting
    # it would tell a family they had finished a session they never uploaded.
    await reserve(client, slp_token, OWN_CHILD, activity="a1")

    body = (await client.get("/me/children", headers=auth(parent_token))).json()
    child = next(c for c in body if c["participant_code"] == OWN_CHILD)

    assert child["has_open_session"] is True
    assert child["activities_recorded"] == 0
    assert child["activities_recorded"] < child["activities_total"]


@pytest.mark.asyncio
async def test_an_upload_moves_the_open_session_forward(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    video_id = await reserve(client, slp_token, OWN_CHILD, activity="a1")
    uploaded = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=FOOTAGE,
        headers={**auth(parent_token), **MP4},
    )
    assert uploaded.status_code == 200, uploaded.text

    body = (await client.get("/me/children", headers=auth(parent_token))).json()
    child = next(c for c in body if c["participant_code"] == OWN_CHILD)

    assert child["activities_recorded"] == 1
    assert child["open_session_id"] == uploaded.json()["session_id"]
    assert child["open_session_timepoint"] == "m6"


@pytest.mark.asyncio
async def test_a_rerecord_request_holds_a_session_open(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    # MUL-0003's seeded session has all five activities and two QC failures. A
    # session that closed on the fifth file would leave the family no way back in.
    body = (await client.get("/me/children", headers=auth(parent_token))).json()
    child = next(c for c in body if c["participant_code"] == "MUL-0003")

    assert child["activities_recorded"] == child["activities_total"]
    assert child["rerecord_requested"] > 0
    assert child["has_open_session"] is True


@pytest.mark.asyncio
async def test_only_a_guardian_may_ask_who_their_children_are(
    client: AsyncClient, slp_token: str, researcher_token: str, admin_token: str
) -> None:
    # Not a narrowing of staff access: an administrator is a guardian of nobody,
    # and answering them at all would make "my children" mean two things.
    for token in (slp_token, researcher_token, admin_token):
        response = await client.get("/me/children", headers=auth(token))
        assert response.status_code == 403, response.text


@pytest.mark.asyncio
async def test_the_child_list_needs_a_token(client: AsyncClient) -> None:
    assert (await client.get("/me/children")).status_code == 401


# --- PUT /uploads/{id}/content: the happy path -------------------------------


@pytest.mark.asyncio
async def test_a_guardian_uploads_into_their_own_child_s_reserved_slot(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    """The piece that did not exist: the app had nowhere to send five files."""
    video_id = await reserve(client, slp_token, OWN_CHILD)

    response = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=FOOTAGE,
        headers={**auth(parent_token), **MP4},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == video_id
    assert body["status"] == "qc_pending"
    assert body["resolution"] == "1920x1080"
    assert body["duration_s"] == MEASURED["duration_s"]
    assert body["fps"] == MEASURED["fps"]


@pytest.mark.asyncio
async def test_an_upload_leaves_no_url_and_no_temporary_file(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    video_id = await reserve(client, slp_token, OWN_CHILD)

    response = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=FOOTAGE,
        headers={**auth(parent_token), **MP4},
    )

    assert "http" not in response.text, "a response carrying a URL outlives its signature"
    assert leftover_temp_uploads() == []


@pytest.mark.asyncio
async def test_a_slot_reserved_by_a_parent_can_be_filled_by_that_parent(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    # The whole round trip as the app performs it: the clinician schedules, the
    # family reserves, the family uploads.
    created = (
        await client.post(
            f"/participants/{OWN_CHILD}/sessions",
            json={"timepoint": "m12"},
            headers=auth(slp_token),
        )
    ).json()
    ticket = (
        await client.post(
            f"/sessions/{created['id']}/uploads",
            params={"activity": "a3"},
            headers=auth(parent_token),
        )
    ).json()

    assert ticket["upload_mode"] in {"tus", "direct"}
    response = await client.put(
        f"/uploads/{ticket['video_id']}/content",
        params=MEASURED,
        content=FOOTAGE,
        headers={**auth(parent_token), **MP4},
    )
    assert response.status_code == 200, response.text


@pytest.mark.asyncio
async def test_the_ticket_points_somewhere_usable_without_a_sidecar(
    client: AsyncClient, slp_token: str
) -> None:
    # There is no tusd in mock mode. An empty endpoint here is what left the
    # mobile app able to record five activities and unable to send any of them.
    created = (
        await client.post(
            f"/participants/{EMPTY_CHILD}/sessions",
            json={"timepoint": "baseline"},
            headers=auth(slp_token),
        )
    ).json()
    body = (
        await client.post(
            f"/sessions/{created['id']}/uploads",
            params={"activity": "a1"},
            headers=auth(slp_token),
        )
    ).json()

    assert body["upload_mode"] == "direct"
    assert body["upload_endpoint"] == f"/uploads/{body['video_id']}/content"
    # Relative to the API base, so nginx, the dev server and MSW all resolve it
    # without a second base-URL setting.
    assert not body["upload_endpoint"].startswith("http")


@pytest.mark.asyncio
async def test_a_webm_recording_is_stored_under_a_webm_key(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    """The suffix is what the recording is later served under.

    The key is reserved before the client has chosen a container, so it can only
    guess MP4. A browser's MediaRecorder produces WebM, and a WebM filed under
    ``.mp4`` is served as ``video/mp4`` beneath ``nosniff`` — on disk, and
    unplayable for the clinician.
    """
    video_id = await reserve(client, slp_token, OWN_CHILD, activity="a1")

    response = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=FOOTAGE,
        headers={**auth(parent_token), **WEBM},
    )
    assert response.status_code == 200, response.text

    store = get_storage()
    assert store.exists(object_key(OWN_CHILD, "m6", "a1", video_id, ".webm"))
    assert not store.exists(object_key(OWN_CHILD, "m6", "a1", video_id, ".mp4"))


@pytest.mark.asyncio
async def test_an_mp4_recording_is_stored_under_an_mp4_key(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    # The mobile app's container, and the reservation's guess. Rewriting the key
    # from the arriving bytes must not move what was already right.
    video_id = await reserve(client, slp_token, OWN_CHILD, activity="a2")

    response = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=FOOTAGE,
        headers={**auth(parent_token), **MP4},
    )
    assert response.status_code == 200, response.text

    assert get_storage().exists(object_key(OWN_CHILD, "m6", "a2", video_id, ".mp4"))


@pytest.mark.asyncio
async def test_a_frame_rate_nobody_measured_is_left_null(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    """Omitted, not defaulted.

    A browser cannot always read a frame rate back off its own stream. Filling in
    the protocol's target would write the number the recording was *asked* for
    into the clinical record as though someone had measured it.
    """
    video_id = await reserve(client, slp_token, OWN_CHILD, activity="a3")

    response = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED_WITHOUT_FPS,
        content=FOOTAGE,
        headers={**auth(parent_token), **WEBM},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["fps"] is None
    # The measurements that *were* taken are still recorded, so an unmeasured
    # frame rate costs nothing else.
    assert body["duration_s"] == MEASURED["duration_s"]
    assert body["resolution"] == "1920x1080"
    assert body["status"] == "qc_pending"


@pytest.mark.asyncio
async def test_an_slp_can_still_upload(client: AsyncClient, slp_token: str) -> None:
    # Staff record in clinic too. Opening this to guardians must not close it to
    # the people who were already using it.
    video_id = await reserve(client, slp_token, EMPTY_CHILD, timepoint="baseline")

    response = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=FOOTAGE,
        headers={**auth(slp_token), **MP4},
    )

    assert response.status_code == 200, response.text


# --- PUT /uploads/{id}/content: the refusals ---------------------------------


@pytest.mark.asyncio
async def test_a_guardian_cannot_upload_into_another_family_s_slot(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    """404, deliberately, rather than 403.

    A 403 would confirm the recording exists, which is itself a disclosure to
    someone with no right to know — and this is the sharpest edge of all:
    footage of one child filed against another child's record.
    """
    video_id = await reserve(client, slp_token, OTHER_CHILD)

    response = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=FOOTAGE,
        headers={**auth(parent_token), **MP4},
    )

    assert response.status_code == 404, response.text
    assert response.json()["detail"] == "video_not_found"


@pytest.mark.asyncio
async def test_an_unknown_or_malformed_slot_is_a_404(
    client: AsyncClient, parent_token: str
) -> None:
    for video_id in ("not-a-uuid", "00000000-0000-4000-8000-000000000000"):
        response = await client.put(
            f"/uploads/{video_id}/content",
            params=MEASURED,
            content=FOOTAGE,
            headers={**auth(parent_token), **MP4},
        )
        assert response.status_code == 404, f"{video_id} returned {response.status_code}"


@pytest.mark.asyncio
async def test_a_second_upload_never_overwrites_the_first(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    # Overwriting would destroy footage of a child with no record that it
    # existed. A re-record is a new slot, not a second write to this one.
    video_id = await reserve(client, slp_token, OWN_CHILD)
    first = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=FOOTAGE,
        headers={**auth(parent_token), **MP4},
    )
    assert first.status_code == 200, first.text

    again = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=FOOTAGE + b"different",
        headers={**auth(parent_token), **MP4},
    )

    assert again.status_code == 409, again.text
    assert again.json()["detail"] == "video_already_uploaded"


@pytest.mark.asyncio
async def test_a_body_over_the_cap_is_refused_and_leaves_nothing_behind(
    client: AsyncClient, parent_token: str, slp_token: str, tiny_upload_cap: int
) -> None:
    video_id = await reserve(client, slp_token, OWN_CHILD)

    response = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=b"x" * (tiny_upload_cap * 4),
        headers={**auth(parent_token), **MP4},
    )

    assert response.status_code == 413, response.text
    assert response.json()["detail"] == "upload_too_large"
    # A refused recording left in the system temporary directory would be worse
    # than the upload that was refused.
    assert leftover_temp_uploads() == []


@pytest.mark.asyncio
async def test_a_refused_upload_leaves_the_slot_still_fillable(
    client: AsyncClient, parent_token: str, slp_token: str, tiny_upload_cap: int
) -> None:
    video_id = await reserve(client, slp_token, OWN_CHILD)
    refused = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=b"x" * (tiny_upload_cap * 4),
        headers={**auth(parent_token), **MP4},
    )
    assert refused.status_code == 413

    # A partial write must not count as an upload, or the family would be locked
    # out of a slot that holds nothing.
    retry = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=b"x" * (tiny_upload_cap // 2),
        headers={**auth(parent_token), **MP4},
    )
    assert retry.status_code == 200, retry.text


@pytest.mark.asyncio
async def test_something_that_is_not_a_recording_is_refused(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    video_id = await reserve(client, slp_token, OWN_CHILD)

    for media_type in ("application/json", "text/html", "image/png", ""):
        response = await client.put(
            f"/uploads/{video_id}/content",
            params=MEASURED,
            content=FOOTAGE,
            headers={**auth(parent_token), "Content-Type": media_type},
        )
        assert response.status_code == 415, f"{media_type!r} returned {response.status_code}"
        assert response.json()["detail"] == "unsupported_media_type"


@pytest.mark.asyncio
async def test_a_codec_parameter_does_not_make_a_recording_unrecognisable(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    # MediaRecorder sends `video/webm;codecs=vp9,opus`. Matching the whole
    # header would reject exactly what the web recorder produces.
    video_id = await reserve(client, slp_token, OWN_CHILD)

    response = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=FOOTAGE,
        headers={**auth(parent_token), "Content-Type": "video/webm;codecs=vp9,opus"},
    )

    assert response.status_code == 200, response.text


@pytest.mark.asyncio
async def test_an_empty_body_is_refused(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    # Zero bytes stored under a real key would look like a recording that
    # exists and fails every check, rather than one that was never sent.
    video_id = await reserve(client, slp_token, OWN_CHILD)

    response = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=b"",
        headers={**auth(parent_token), **MP4},
    )

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "empty_upload"
    assert leftover_temp_uploads() == []


@pytest.mark.asyncio
async def test_a_withdrawn_family_cannot_be_recorded_again(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    # Withdrawal is a legal instruction. The route that accepts bytes has to
    # honour it directly: no session can be scheduled for a withdrawn child, but
    # one scheduled before the withdrawal still has open slots.
    video_id = await reserve(client, slp_token, OWN_CHILD)
    assert (
        await client.post(
            f"/participants/{OWN_CHILD}/withdraw",
            json={"reason": "Family relocated out of the catchment area"},
            headers=auth(slp_token),
        )
    ).status_code == 200

    response = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=FOOTAGE,
        headers={**auth(parent_token), **MP4},
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"] == "participant_withdrawn"


@pytest.mark.asyncio
async def test_a_researcher_cannot_upload(
    client: AsyncClient, researcher_token: str, slp_token: str
) -> None:
    # They read pseudonymised aggregate data. Adding footage of a child is not
    # reading, and video identifies a child however it is stored.
    video_id = await reserve(client, slp_token, OWN_CHILD)

    response = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=FOOTAGE,
        headers={**auth(researcher_token), **MP4},
    )

    assert response.status_code == 403, response.text


@pytest.mark.asyncio
async def test_uploading_needs_a_token(client: AsyncClient, slp_token: str) -> None:
    video_id = await reserve(client, slp_token, OWN_CHILD)

    response = await client.put(
        f"/uploads/{video_id}/content",
        params=MEASURED,
        content=FOOTAGE,
        headers=MP4,
    )

    assert response.status_code == 401, response.text


@pytest.mark.asyncio
async def test_the_measurements_must_be_plausible(
    client: AsyncClient, parent_token: str, slp_token: str
) -> None:
    # A zero-length or zero-fps recording is a client bug. Storing it would put
    # a measurement that was never taken where a real one belongs.
    video_id = await reserve(client, slp_token, OWN_CHILD)

    for bad in ({"duration_s": 0}, {"fps": 0}, {"width": 0}, {"height": -1}):
        response = await client.put(
            f"/uploads/{video_id}/content",
            params={**MEASURED, **bad},
            content=FOOTAGE,
            headers={**auth(parent_token), **MP4},
        )
        assert response.status_code == 422, f"{bad} returned {response.status_code}"
