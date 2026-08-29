/**
 * The guardian mock API: "my children", and somewhere to send a recording.
 *
 * Run against `msw/node` over real HTTP, like the rest of the mock suite, so
 * the app's own client code would behave the same against these handlers as
 * against FastAPI.
 *
 * The tests that earn their place are the boundaries a role guard cannot
 * express. Every parent holds the same role, so "may this user do this" and
 * "may this user do it to *this* child" are different questions, and only the
 * second one keeps one family out of another family's recordings. The rest
 * pin the two facts a slot has to keep apart: a reservation with nothing in it
 * is not a recording, and a slot that has been filled is never refilled
 * silently.
 */
import { ACTIVITY_KEYS } from '@lumasense/shared';
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from 'vitest';

import { resetClinicalState } from './handlers-clinical';
import { resetParentState, setMockTusEndpoint, setMockUploadCap } from './handlers-parent';
import { server } from './server';
import type {
  LinkedChild,
  NotificationItem,
  Paginated,
  RecordingSession,
  UploadTicket,
  VideoSummary,
} from '@/lib/api/types';

const BASE = 'http://localhost/api/v1';

/** A child `parent1` is guardian of, with an activity asked for again. */
const OWN_CHILD = 'MUL-0003';

/** A real child belonging to `parent2`. */
const OTHER_CHILD = 'MUL-0002';

/** Stands in for `LUMASENSE_TUS_ENDPOINT` in a deployment that runs tusd. */
const SIDECAR = 'https://tus.niepmd.example/files';

beforeAll(() => {
  server.listen({ onUnhandledRequest: 'error' });
});
afterEach(() => {
  server.resetHandlers();
});
afterAll(() => {
  server.close();
});

async function signIn(email: string): Promise<string> {
  const response = await fetch(`${BASE}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password: 'demo' }),
  });
  return ((await response.json()) as { access_token: string }).access_token;
}

function auth(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

let parent1 = '';
let parent2 = '';
let slp = '';
let researcher = '';

beforeEach(async () => {
  resetParentState();
  // Sessions a clinician opens live in the clinical module's store, and this
  // file now reads them. Without this a session opened by one test is visible
  // to the next, which is how a suite starts passing for the wrong reason.
  resetClinicalState();
  parent1 = await signIn('parent1@example.com');
  parent2 = await signIn('parent2@example.com');
  slp = await signIn('slp1@niepmd.example');
  researcher = await signIn('researcher@niepmd.example');
});

async function children(token: string): Promise<LinkedChild[]> {
  const response = await fetch(`${BASE}/me/children`, { headers: auth(token) });
  expect(response.status).toBe(200);
  return (await response.json()) as LinkedChild[];
}

async function sessionsOf(token: string, code: string): Promise<RecordingSession[]> {
  const response = await fetch(`${BASE}/participants/${code}/sessions`, { headers: auth(token) });
  expect(response.status).toBe(200);
  return (await response.json()) as RecordingSession[];
}

/**
 * Reserve a slot, asserting it was granted.
 *
 * `transport` is left off by default, so every existing caller exercises the
 * parameter's default — the request the mobile app has always sent.
 */
async function reserve(
  token: string,
  sessionId: string,
  activity: string,
  transport?: string,
): Promise<UploadTicket> {
  const query = transport === undefined ? '' : `&transport=${transport}`;
  const response = await fetch(
    `${BASE}/sessions/${sessionId}/uploads?activity=${activity}${query}`,
    { method: 'POST', headers: auth(token) },
  );
  expect(response.status).toBe(201);
  return (await response.json()) as UploadTicket;
}

/** Send bytes to a ticket's endpoint with plausible measurements. */
async function send(
  token: string,
  ticket: UploadTicket,
  body: BodyInit,
  contentType = 'video/webm',
): Promise<Response> {
  const query = 'duration_s=42&width=1920&height=1080&fps=30';
  return fetch(`${BASE}${ticket.upload_endpoint}?${query}`, {
    method: 'PUT',
    headers: { ...auth(token), 'Content-Type': contentType },
    body,
  });
}

/** Mint a playback URL, which the API signs from the stored object key. */
async function playbackUrl(token: string, videoId: string): Promise<string> {
  const response = await fetch(`${BASE}/videos/${videoId}/playback-url`, {
    method: 'POST',
    headers: auth(token),
  });
  expect(response.status).toBe(200);
  return ((await response.json()) as { url: string }).url;
}

/** The notifications one caller is served. */
async function notificationsOf(token: string): Promise<readonly NotificationItem[]> {
  const response = await fetch(`${BASE}/notifications`, { headers: auth(token) });
  expect(response.status).toBe(200);
  return ((await response.json()) as Paginated<NotificationItem>).items;
}

/** A recording of `parent2`'s child, which `parent1` has no relationship to. */
async function otherFamilyVideoId(): Promise<string> {
  const [session] = await sessionsOf(parent2, OTHER_CHILD);
  const video = session?.videos[0];
  if (video === undefined) {
    throw new Error(`the demo data must leave ${OTHER_CHILD} a recording`);
  }
  return video.id;
}

/** The open session of a child this parent may record for. */
async function openSessionId(token: string, code: string): Promise<string> {
  const child = (await children(token)).find((entry) => entry.participant_code === code);
  const id = child?.open_session_id;
  if (id === undefined || id === null) {
    throw new Error(`the demo data must leave ${code} with an open session`);
  }
  return id;
}

describe('my children', () => {
  it('lists only the signed-in guardian’s own children', async () => {
    const mine = await children(parent1);
    const theirs = await children(parent2);

    expect(mine.length).toBeGreaterThan(0);
    expect(theirs.length).toBeGreaterThan(0);
    // The whole point of the route. Two families with a child in common would
    // make every refusal below unfalsifiable.
    const overlap = mine.filter((child) =>
      theirs.some((other) => other.participant_code === child.participant_code),
    );
    expect(overlap).toHaveLength(0);
  });

  it('refuses every role but a guardian', async () => {
    // Not an empty list: staff reach participants through `/participants`, and
    // an administrator is a guardian of nobody.
    expect((await fetch(`${BASE}/me/children`, { headers: auth(slp) })).status).toBe(403);
    expect((await fetch(`${BASE}/me/children`, { headers: auth(researcher) })).status).toBe(403);
    expect((await fetch(`${BASE}/me/children`)).status).toBe(401);
  });

  it('takes the activity count from the catalogue', async () => {
    const mine = await children(parent1);
    // Never the literal five. The protocol length is a clinical fact and it
    // lives in the shared spec.
    expect(mine.every((child) => child.activities_total === ACTIVITY_KEYS.length)).toBe(true);
    expect(mine.every((child) => child.activities_recorded <= child.activities_total)).toBe(true);
  });

  it('keeps a withdrawn child visible and uninvited', async () => {
    const withdrawn = (await children(parent1)).find((child) => child.withdrawn);
    // Removing the child would leave a family wondering where they went; an
    // open session would invite a recording that cannot be accepted.
    expect(withdrawn).toBeDefined();
    expect(withdrawn?.has_open_session).toBe(false);
    expect(withdrawn?.open_session_id).toBeNull();
  });

  it('holds a session open while an activity has been asked for again', async () => {
    const child = (await children(parent1)).find((entry) => entry.participant_code === OWN_CHILD);
    expect(child?.rerecord_requested).toBeGreaterThan(0);
    expect(child?.has_open_session).toBe(true);
    expect(child?.open_session_timepoint).not.toBeNull();
  });

  it('reports a relationship the study never recorded as null', async () => {
    // The column is nullable. A screen that assumed a value would render a
    // label with nothing after it.
    const [child] = await children(parent2);
    expect(child?.relationship_to_child).toBeNull();
  });
});

describe('the clinical surface a guardian never reaches', () => {
  it('refuses a guardian the cohort report list', async () => {
    // `ClinicalDep` on `list_reports`. The list is the whole cohort and is
    // scoped to nobody, so authentication alone served one signed-in family
    // every other family's reports.
    expect((await fetch(`${BASE}/reports`, { headers: auth(parent1) })).status).toBe(403);
    expect((await fetch(`${BASE}/reports`, { headers: auth(slp) })).status).toBe(200);
  });

  it('refuses a guardian a playback URL for another family’s recording', async () => {
    const videoId = await otherFamilyVideoId();
    const response = await fetch(`${BASE}/videos/${videoId}/playback-url`, {
      method: 'POST',
      headers: auth(parent1),
    });
    // `MediaDep`: an SLP or an administrator, and nobody else. A guardian may
    // add footage of their own child and may play none of it back. The route
    // is keyed by video id with no guardian scoping behind it, so anything
    // short of a role refusal is one guessed id away from this recording.
    expect(response.status).toBe(403);

    // Falsifiable: the very same id is playable by the role the guard admits,
    // so the 403 above is the guard and not a missing fixture.
    const asClinician = await fetch(`${BASE}/videos/${videoId}/playback-url`, {
      method: 'POST',
      headers: auth(slp),
    });
    expect(asClinician.status).toBe(200);
  });

  it('refuses a guardian another family’s quality-control result', async () => {
    const videoId = await otherFamilyVideoId();
    // `ClinicalDep` on `get_qc`. A QC result says what a recording failed on,
    // which is an assessment of a child this caller has no relationship to.
    expect((await fetch(`${BASE}/videos/${videoId}/qc`, { headers: auth(parent1) })).status).toBe(
      403,
    );
    expect((await fetch(`${BASE}/videos/${videoId}/qc`, { headers: auth(slp) })).status).toBe(200);
  });

  it('stops recognising a token the mock has revoked', async () => {
    const response = await fetch(`${BASE}/auth/logout`, {
      method: 'POST',
      headers: auth(parent1),
    });
    expect(response.status).toBe(204);

    // One identity mechanism for the whole mock API. Resolving a caller by
    // finding their user id inside the header — which the guardian handlers
    // did — left a signed-out token opening every route in this file.
    expect((await fetch(`${BASE}/me/children`, { headers: auth(parent1) })).status).toBe(401);
  });
});

describe('reserving a slot', () => {
  it('hands a guardian a direct endpoint under the API base', async () => {
    const ticket = await reserve(parent1, await openSessionId(parent1, OWN_CHILD), 'a2');
    // Relative, so the same value works behind nginx, in the dev server and
    // here; `direct`, because mock mode has no tus sidecar to speak to.
    expect(ticket.upload_mode).toBe('direct');
    expect(ticket.upload_endpoint).toBe(`/uploads/${ticket.video_id}/content`);
    expect(ticket.upload_endpoint.startsWith('http')).toBe(false);
    expect(new Date(ticket.expires_at).getTime()).toBeGreaterThan(Date.now());
  });

  it('answers the transport the client asked for, not the one it always answered', async () => {
    const sessionId = await openSessionId(parent1, OWN_CHILD);
    // A deployment that does run tusd. Without one configured every ticket
    // resolves to `direct` whatever was asked, so a client that never names its
    // transport passes here and fails in a clinic that has the sidecar.
    setMockTusEndpoint(SIDECAR);

    const defaulted = await reserve(parent1, sessionId, 'a2');
    // No `transport` means `tus`: the request the mobile app already sends, and
    // the reason the parameter defaults rather than being required.
    expect(defaulted.upload_mode).toBe('tus');
    expect(defaulted.upload_endpoint).toBe(SIDECAR);

    const browser = await reserve(parent1, sessionId, 'a2', 'direct');
    // A browser has no tus implementation and has to say so. The server cannot
    // read client capability off its own configuration.
    expect(browser.upload_mode).toBe('direct');
    expect(browser.upload_endpoint).toBe(`/uploads/${browser.video_id}/content`);
  });

  it('falls back to the direct route when there is no sidecar to talk to', async () => {
    const ticket = await reserve(parent1, await openSessionId(parent1, OWN_CHILD), 'a1', 'tus');
    // Asked for tus with nothing to serve it: the direct route, rather than a
    // ticket pointing at a service that is not running.
    expect(ticket.upload_mode).toBe('direct');
    expect(ticket.upload_endpoint).toBe(`/uploads/${ticket.video_id}/content`);
  });

  it('refuses a transport it does not speak', async () => {
    const sessionId = await openSessionId(parent1, OWN_CHILD);
    const response = await fetch(
      `${BASE}/sessions/${sessionId}/uploads?activity=a1&transport=ftp`,
      { method: 'POST', headers: auth(parent1) },
    );
    // A `Literal["tus", "direct"]` query parameter: FastAPI refuses anything
    // else before the route body runs.
    expect(response.status).toBe(422);
  });

  it('answers a guardian reaching another family’s session with 404, not 403', async () => {
    const [theirSession] = await sessionsOf(parent2, OTHER_CHILD);
    expect(theirSession).toBeDefined();

    const response = await fetch(
      `${BASE}/sessions/${String(theirSession?.id)}/uploads?activity=a1`,
      { method: 'POST', headers: auth(parent1) },
    );
    // A 403 would confirm the session exists, which is itself a disclosure to
    // someone with no right to know.
    expect(response.status).toBe(404);
    // `session_not_found`, not `participant_not_found`: this path names a
    // session, and a participant-shaped code would confirm the session id
    // belongs to a real one. `create_upload` answers the same way.
    expect((await response.json()) as { detail: string }).toEqual({
      detail: 'session_not_found',
    });
  });

  it('refuses a researcher entirely', async () => {
    const sessionId = await openSessionId(parent1, OWN_CHILD);
    const response = await fetch(`${BASE}/sessions/${sessionId}/uploads?activity=a1`, {
      method: 'POST',
      headers: auth(researcher),
    });
    // A role that may never reach media is refused on the role, not the link.
    expect(response.status).toBe(403);
  });

  it('refuses an unknown session and an unknown activity', async () => {
    const sessionId = await openSessionId(parent1, OWN_CHILD);
    const unknown = await fetch(`${BASE}/sessions/no-such-session/uploads?activity=a1`, {
      method: 'POST',
      headers: auth(parent1),
    });
    expect(unknown.status).toBe(404);

    const badActivity = await fetch(`${BASE}/sessions/${sessionId}/uploads?activity=a9`, {
      method: 'POST',
      headers: auth(parent1),
    });
    expect(badActivity.status).toBe(422);
  });
});

describe('sending the bytes', () => {
  it('flips the slot to quality control awaiting review', async () => {
    const ticket = await reserve(parent1, await openSessionId(parent1, OWN_CHILD), 'a2');
    const response = await send(parent1, ticket, new Uint8Array(2048));
    expect(response.status).toBe(200);

    const video = (await response.json()) as VideoSummary;
    expect(video.id).toBe(ticket.video_id);
    expect(video.status).toBe('qc_pending');
    expect(video.resolution).toBe('1920x1080');
    expect(video.duration_s).toBe(42);
    // Nothing has run quality control yet, and a check nobody made must never
    // read as one that passed.
    expect(video.qc_available).toBe(false);
  });

  it('refuses a second upload into the same slot', async () => {
    const ticket = await reserve(parent1, await openSessionId(parent1, OWN_CHILD), 'a2');
    expect((await send(parent1, ticket, new Uint8Array(2048))).status).toBe(200);

    const again = await send(parent1, ticket, new Uint8Array(2048));
    // Never a silent overwrite: the first recording is the one the clinic may
    // already have watched.
    expect(again.status).toBe(409);
    expect((await again.json()) as { detail: string }).toEqual({
      detail: 'video_already_uploaded',
    });
  });

  it('answers a guardian sending into another family’s slot with 404', async () => {
    const [theirSession] = await sessionsOf(parent2, OTHER_CHILD);
    const theirVideo = theirSession?.videos[0];
    expect(theirVideo).toBeDefined();

    const response = await send(
      parent1,
      { upload_endpoint: `/uploads/${String(theirVideo?.id)}/content` } as UploadTicket,
      new Uint8Array(1024),
    );
    expect(response.status).toBe(404);
    // `video_not_found`, not `participant_not_found`: this path names a video,
    // and the other code would confirm the id belongs to a real recording.
    expect((await response.json()) as { detail: string }).toEqual({ detail: 'video_not_found' });
  });

  it('refuses anything that is not a recording', async () => {
    const ticket = await reserve(parent1, await openSessionId(parent1, OWN_CHILD), 'a2');
    const response = await send(parent1, ticket, new Uint8Array(1024), 'application/pdf');
    expect(response.status).toBe(415);

    // The codec parameters a browser's MediaRecorder actually sends must still
    // be accepted, or the web recorder can never upload anything.
    const withCodecs = await send(
      parent1,
      ticket,
      new Uint8Array(1024),
      'video/webm;codecs=vp9,opus',
    );
    expect(withCodecs.status).toBe(200);
  });

  it('keys a browser recording as WebM and a phone recording as MP4', async () => {
    const sessionId = await openSessionId(parent1, OWN_CHILD);

    const fromBrowser = await reserve(parent1, sessionId, 'a2');
    // Reserved before any client has said what it will send, so the key starts
    // at the API's default and is rewritten by what arrives.
    expect(fromBrowser.upload_metadata['object_key']).toMatch(/\.mp4$/);
    expect((await send(parent1, fromBrowser, new Uint8Array(2048), 'video/webm')).status).toBe(200);

    const fromPhone = await reserve(parent1, sessionId, 'a3');
    expect((await send(parent1, fromPhone, new Uint8Array(2048), 'video/mp4')).status).toBe(200);

    // A playback URL is signed from the object key, which is where the suffix
    // becomes visible to a client. WebM footage stored under `.mp4` is a name
    // that lies about its contents, and a player reads the name first.
    expect(await playbackUrl(slp, fromBrowser.video_id)).toMatch(/\.webm$/);
    expect(await playbackUrl(slp, fromPhone.video_id)).toMatch(/\.mp4$/);
  });

  it('records no frame rate where the client measured none', async () => {
    const ticket = await reserve(parent1, await openSessionId(parent1, OWN_CHILD), 'a2');
    const response = await fetch(
      `${BASE}${ticket.upload_endpoint}?duration_s=42&width=1920&height=1080`,
      { method: 'PUT', headers: { ...auth(parent1), 'Content-Type': 'video/webm' }, body: 'x' },
    );
    expect(response.status).toBe(200);

    const video = (await response.json()) as VideoSummary;
    // Null, never 30. A browser that cannot read a frame rate off its own
    // MediaRecorder sends none, and a number invented here would sit in the
    // clinical record as one the device reported.
    expect(video.fps).toBeNull();
    expect(video.duration_s).toBe(42);
  });

  it('still refuses a frame rate that cannot be true', async () => {
    const ticket = await reserve(parent1, await openSessionId(parent1, OWN_CHILD), 'a2');
    const response = await fetch(
      `${BASE}${ticket.upload_endpoint}?duration_s=42&width=1920&height=1080&fps=0`,
      { method: 'PUT', headers: { ...auth(parent1), 'Content-Type': 'video/webm' }, body: 'x' },
    );
    // Optional is not the same as unchecked: a value that was sent and cannot
    // be true is still a refusal.
    expect(response.status).toBe(422);
  });

  it('refuses an empty body rather than recording a file of nothing', async () => {
    const ticket = await reserve(parent1, await openSessionId(parent1, OWN_CHILD), 'a2');
    const response = await send(parent1, ticket, new Uint8Array(0));
    expect(response.status).toBe(400);
    expect((await response.json()) as { detail: string }).toEqual({ detail: 'empty_upload' });
  });

  it('refuses a body past the cap and leaves the slot fillable', async () => {
    const ticket = await reserve(parent1, await openSessionId(parent1, OWN_CHILD), 'a2');
    setMockUploadCap(1024);

    const tooLarge = await send(parent1, ticket, new Uint8Array(4096));
    expect(tooLarge.status).toBe(413);

    // A refusal must leave the slot as it found it. A parent who trims the
    // recording and tries again has to be able to.
    setMockUploadCap(536_870_912);
    expect((await send(parent1, ticket, new Uint8Array(512))).status).toBe(200);
  });

  it('refuses implausible measurements', async () => {
    const ticket = await reserve(parent1, await openSessionId(parent1, OWN_CHILD), 'a2');
    const response = await fetch(
      `${BASE}${ticket.upload_endpoint}?duration_s=0&width=1920&height=1080&fps=30`,
      { method: 'PUT', headers: { ...auth(parent1), 'Content-Type': 'video/webm' }, body: 'x' },
    );
    expect(response.status).toBe(422);
  });

  it('refuses to accept footage for a withdrawn child', async () => {
    const withdrawn = (await children(parent1)).find((child) => child.withdrawn);
    const code = withdrawn?.participant_code;
    expect(code).toBeDefined();

    const [session] = await sessionsOf(parent1, String(code));
    // Reserving still succeeds, exactly as `create_upload` does: the API checks
    // withdrawal when the bytes arrive, and a stricter mock would hide that.
    const ticket = await reserve(parent1, String(session?.id), 'a1');

    const response = await send(parent1, ticket, new Uint8Array(1024));
    expect(response.status).toBe(409);
    expect((await response.json()) as { detail: string }).toEqual({
      detail: 'participant_withdrawn',
    });
  });
});

describe('the notification bell', () => {
  it('shows a guardian their own notifications and nobody else’s', async () => {
    const mine = await notificationsOf(parent1);
    const clinician = await notificationsOf(slp);
    expect(mine.length).toBeGreaterThan(0);
    expect(clinician.length).toBeGreaterThan(0);

    // A notification names a participant. Served unscoped — which is what the
    // mock did — a parent's bell shows other families' codes.
    const overlap = mine.filter((item) => clinician.some((other) => other.id === item.id));
    expect(overlap).toHaveLength(0);

    const ownCodes = new Set((await children(parent1)).map((child) => child.participant_code));
    expect(mine.every((item) => ownCodes.has(item.payload['participant_code'] ?? ''))).toBe(true);
    // `NotificationItem` carries no owner, and a mock that leaked the column
    // would let a screen read a field FastAPI never sends.
    expect(mine.every((item) => !('user_id' in item))).toBe(true);
  });

  it('answers with a page, and with only the unread ones when asked', async () => {
    const full = (await (
      await fetch(`${BASE}/notifications`, { headers: auth(slp) })
    ).json()) as Paginated<NotificationItem>;
    // The whole envelope, not items and a total. A bell reading `page` off this
    // response found undefined against the mock and a number against the API.
    expect(full.page).toBe(1);
    expect(full.page_size).toBe(25);
    expect(full.items).toHaveLength(full.total);

    const firstOnly = (await (
      await fetch(`${BASE}/notifications?page=1&page_size=1`, { headers: auth(slp) })
    ).json()) as Paginated<NotificationItem>;
    expect(firstOnly.items).toHaveLength(1);
    expect(firstOnly.page_size).toBe(1);
    // The total counts the query, not the page it returned.
    expect(firstOnly.total).toBe(full.total);

    const unread = (await (
      await fetch(`${BASE}/notifications?unread_only=true`, { headers: auth(slp) })
    ).json()) as Paginated<NotificationItem>;
    expect(unread.items.length).toBeGreaterThan(0);
    expect(unread.items.every((item) => item.read_at === null)).toBe(true);
    // Counted after the filter, as `list_notifications` counts it. A total that
    // ignored `unread_only` would put a number on the bell that the list under
    // it cannot account for.
    expect(unread.total).toBe(unread.items.length);
    expect(unread.total).toBeLessThan(full.total);
  });

  it('refuses a page the API would refuse', async () => {
    // `page_size` is capped at 100 so one request cannot ask for the entire
    // cohort. Clamping instead would let a client that asks for a thousand
    // rows pass here and be refused in Chennai.
    const response = await fetch(`${BASE}/notifications?page_size=1000`, { headers: auth(slp) });
    expect(response.status).toBe(422);
  });

  it('refuses to let one caller mark another’s notification read', async () => {
    const theirs = (await notificationsOf(slp)).find((item) => item.read_at === null);
    expect(theirs).toBeDefined();

    const response = await fetch(`${BASE}/notifications/${String(theirs?.id)}/read`, {
      method: 'POST',
      headers: auth(parent1),
    });
    // Indistinguishable from a notification that does not exist: a 403 would
    // confirm one exists for someone else.
    expect(response.status).toBe(404);
    const after = (await notificationsOf(slp)).find((item) => item.id === theirs?.id);
    expect(after?.read_at).toBeNull();
  });

  it('marks all read only for the caller who asked', async () => {
    const response = await fetch(`${BASE}/notifications/read-all`, {
      method: 'POST',
      headers: auth(parent1),
    });
    expect(response.status).toBe(204);

    expect((await notificationsOf(parent1)).every((item) => item.read_at !== null)).toBe(true);
    // A guardian clearing their own bell must not clear a clinician's queue of
    // follow-ups that are still owed.
    expect((await notificationsOf(slp)).some((item) => item.read_at === null)).toBe(true);
  });
});

describe('progress a family can see', () => {
  it('lists a reserved slot as an empty one until the bytes arrive', async () => {
    const before = (await sessionsOf(parent1, OWN_CHILD)).flatMap((s) => s.videos);
    const ticket = await reserve(parent1, await openSessionId(parent1, OWN_CHILD), 'a2');

    // The row exists from the moment it is reserved and nothing deletes it —
    // which is exactly why "has footage arrived" cannot be answered by the row,
    // nor by `uploaded_at`, which is stamped at reservation time.
    const reserved = (await sessionsOf(parent1, OWN_CHILD))
      .flatMap((s) => s.videos)
      .find((video) => video.id === ticket.video_id);
    expect(before).not.toHaveLength(0);
    expect(reserved?.status).toBe('uploaded');
    expect(reserved?.duration_s).toBeNull();
    expect(reserved?.resolution).toBeNull();

    expect((await send(parent1, ticket, new Uint8Array(2048))).status).toBe(200);
    const landed = (await sessionsOf(parent1, OWN_CHILD))
      .flatMap((s) => s.videos)
      .find((video) => video.id === ticket.video_id);
    expect(landed?.status).toBe('qc_pending');
    expect(landed?.duration_s).toBe(42);
  });

  it('never counts a re-recorded activity twice', async () => {
    const target = (await children(parent1)).find((c) => c.participant_code === OWN_CHILD);
    expect(target?.activities_recorded).toBe(ACTIVITY_KEYS.length);

    // A re-record is a second row against an activity the family has already
    // recorded. Counting rows instead of distinct activities would report six
    // of five, and a progress bar that goes past the end is a family being told
    // something untrue about their own child.
    const ticket = await reserve(parent1, String(target?.open_session_id), 'a2');
    expect((await send(parent1, ticket, new Uint8Array(2048))).status).toBe(200);

    const after = (await children(parent1)).find((c) => c.participant_code === OWN_CHILD);
    expect(after?.activities_recorded).toBe(ACTIVITY_KEYS.length);
    // Still open, because nothing in the API ever clears `rerecord_requested`.
    // Reproduced rather than fixed here: what closes a session is an open
    // question for NIEPMD, not one for a mock to settle.
    expect(after?.rerecord_requested).toBe(target?.rerecord_requested);
    expect(after?.has_open_session).toBe(true);
  });

  it('lets a guardian read their own child’s sessions and no others', async () => {
    const mine = await sessionsOf(parent1, OWN_CHILD);
    expect(mine.length).toBeGreaterThan(0);

    // The clinical handler refuses a parent outright; the real API scopes them
    // instead, because the app cannot show a family what to record next
    // without this. Another family's child is a 404, never a 403.
    const theirs = await fetch(`${BASE}/participants/${OTHER_CHILD}/sessions`, {
      headers: auth(parent1),
    });
    expect(theirs.status).toBe(404);

    const unknown = await fetch(`${BASE}/participants/MUL-9999/sessions`, {
      headers: auth(parent1),
    });
    // Indistinguishable from the refusal above, on purpose.
    expect(unknown.status).toBe(404);
  });

  it('still answers staff on the same route', async () => {
    // The guardian handler is a narrowing addition; it must pass every other
    // caller through to the clinical handler that owns this route.
    const response = await fetch(`${BASE}/participants/${OWN_CHILD}/sessions`, {
      headers: auth(slp),
    });
    expect(response.status).toBe(200);
  });
});

// --- the two halves of the mock, joined ---------------------------------------

describe('a session a clinician opens', () => {
  /**
   * The failure this exists to catch.
   *
   * `POST /participants/{code}/sessions` is owned by handlers-clinical.ts and
   * the guardian routes by handlers-parent.ts. Each file had a passing suite of
   * its own while the two disagreed about what existed: the clinical side
   * created a session, the guardian side read the fixtures, and an upload
   * reserved against the new session answered 404. Neither suite could see it,
   * because neither crossed the seam. The real API has one table and no seam.
   */
  it('is visible to the family, and can be recorded into', async () => {
    const before = await sessionsOf(parent1, OWN_CHILD);

    const created = await fetch(`${BASE}/participants/${OWN_CHILD}/sessions`, {
      method: 'POST',
      headers: { ...auth(slp), 'Content-Type': 'application/json' },
      body: JSON.stringify({ timepoint: 'm12' }),
    });
    expect(created.status).toBe(201);
    const session = (await created.json()) as RecordingSession;

    // The guardian's own list, not the clinician's.
    const after = await sessionsOf(parent1, OWN_CHILD);
    expect(after.length).toBe(before.length + 1);
    expect(after.some((row) => row.id === session.id)).toBe(true);

    // And /me/children, which is what the recording screen actually reads.
    const child = (await children(parent1)).find((c) => c.participant_code === OWN_CHILD);
    expect(child?.open_session_id).toBe(session.id);
    expect(child?.has_open_session).toBe(true);

    // The point of all of it: a slot can be reserved against the new session.
    const ticket = await fetch(
      `${BASE}/sessions/${session.id}/uploads?activity=a1&transport=direct`,
      { method: 'POST', headers: auth(parent1) },
    );
    expect(ticket.status).toBe(201);
  });

  it('is not visible to another family', async () => {
    const created = await fetch(`${BASE}/participants/${OWN_CHILD}/sessions`, {
      method: 'POST',
      headers: { ...auth(slp), 'Content-Type': 'application/json' },
      body: JSON.stringify({ timepoint: 'm12' }),
    });
    const session = (await created.json()) as RecordingSession;

    // parent2 is guardian of a different child. Opening a session for parent1's
    // child must not hand parent2 a slot to upload into.
    const ticket = await fetch(
      `${BASE}/sessions/${session.id}/uploads?activity=a1&transport=direct`,
      { method: 'POST', headers: auth(parent2) },
    );
    expect(ticket.status).toBe(404);
  });
  it('carries the recording the family sends back to the clinician', async () => {
    /**
     * The same seam, in the direction that stayed broken.
     *
     * Reservations lived in this module and were merged into the guardian's own
     * view alone, so a recording a family had just sent was missing from the
     * clinical `GET /participants/{code}/sessions` — the SLP asked for footage,
     * the family sent it, and the Recordings tab still showed only the
     * fixtures. Both halves now read one store, because `list_sessions` reads
     * one table.
     */
    const created = await fetch(`${BASE}/participants/${OWN_CHILD}/sessions`, {
      method: 'POST',
      headers: { ...auth(slp), 'Content-Type': 'application/json' },
      body: JSON.stringify({ timepoint: 'm12' }),
    });
    const session = (await created.json()) as RecordingSession;

    const ticket = await reserve(parent1, session.id, 'a1', 'direct');
    expect((await send(parent1, ticket, new Uint8Array(2048))).status).toBe(200);

    // The clinician's own list, on the route the Recordings tab reads.
    const listed = await sessionsOf(slp, OWN_CHILD);
    const theirs = listed.find((row) => row.id === session.id);
    const video = theirs?.videos.find((row) => row.id === ticket.video_id);
    expect(video?.status).toBe('qc_pending');
    expect(video?.duration_s).toBe(42);
  });
});
