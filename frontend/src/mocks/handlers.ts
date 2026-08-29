/**
 * MSW handlers for every endpoint in build spec Section 5.
 *
 * Requests are intercepted at the network layer, so the app's real client code
 * runs unchanged — the same `fetch`, the same headers, the same error handling
 * that will run against FastAPI. Stubbing at the module level instead would let
 * a request-shaping bug hide until P3 integration.
 *
 * Auth is enforced here too. An endpoint that will require a bearer token in
 * production requires one here, so the 401 path is exercised during review
 * rather than discovered later.
 */
import { HttpResponse, http, type HttpHandler } from 'msw';

import type {
  DashboardSummary,
  NotificationItem,
  ParticipantSummary,
  QcResult,
} from '@/lib/api/types';

import { qcOutcomeOf } from './analysis-store';
import {
  AUDIT_LOG,
  NOTIFICATIONS,
  PARTICIPANTS,
  PARTICIPANT_LIST,
  RETENTION_JOBS,
  USERS,
  qcResultFor,
  type MockNotification,
} from './fixtures/dataset';
import { mockObjectKey, parentHandlers } from './handlers-parent';
import { findVideo, requestRerecord, reservationFor } from './session-store';
import { SESSIONS, currentUser, type MockUser } from './token-store';

// A wildcard origin, so one set of handlers works in both places they run:
// relative and same-origin in the browser, absolute in the Node test suite.
const BASE = '*/api/v1';

/** Mutable copy, so marking a notification read persists for the session. */
const notifications: MockNotification[] = NOTIFICATIONS.map((item) => ({ ...item }));

/**
 * The caller's own notifications, newest first.
 *
 * `list_notifications` filters on `Notification.user_id == actor.id` and every
 * route below goes through here, because a notification names a participant:
 * serving someone else's discloses a clinical relationship, and the guardian
 * shell puts this endpoint in front of families.
 */
function ownedBy(user: MockUser): MockNotification[] {
  return notifications
    .filter((item) => item.user_id === user.id)
    .sort((a, b) => b.created_at.localeCompare(a.created_at));
}

/**
 * Drop the owner column.
 *
 * `NotificationItem` has no `user_id`, and a mock that returned one would let a
 * screen read a field FastAPI will never send.
 */
function served({ user_id: _ownerId, ...item }: MockNotification): NotificationItem {
  return item;
}

function unauthorised(): HttpResponse {
  return HttpResponse.json({ detail: 'Not authenticated' }, { status: 401 });
}

function forbidden(): HttpResponse {
  return HttpResponse.json({ detail: 'Not permitted for your role' }, { status: 403 });
}

/**
 * Refuse a video-keyed route with the code the API raises.
 *
 * Separate from `notFound`, which builds a prose body: these routes answer with
 * the machine-readable detail `_load_video` and its callers raise, and a screen
 * that maps a code to wording cannot map a sentence.
 */
function refuseVideo(status: number, detail: string): HttpResponse {
  return HttpResponse.json({ detail }, { status });
}

function notFound(what: string): HttpResponse {
  return HttpResponse.json({ detail: `${what} not found` }, { status: 404 });
}

/** A query parameter FastAPI would have rejected before the route body ran. */
function unprocessable(detail: string): HttpResponse {
  return HttpResponse.json({ detail }, { status: 422 });
}

/** One rejected field, as `_validation_error` in `backend/.../api/errors.py` renders it. */
interface FieldError {
  field: string;
  error: string;
}

/**
 * A request body FastAPI would have refused before the route body ran.
 *
 * `detail` is the machine code the web app translates; `fields` names what
 * failed and deliberately carries no submitted value, because echoing a
 * rejected password back would put it in whatever logs the response.
 */
function validationError(fields: readonly FieldError[]): HttpResponse {
  return HttpResponse.json({ detail: 'validation_error', fields }, { status: 422 });
}

/**
 * `MIN_PASSWORD_LENGTH` and `MAX_PASSWORD_LENGTH` in
 * `backend/lumasense_api/schemas/users.py`.
 *
 * Duplicated rather than imported: the mock has no access to the Python schema,
 * and a settings form that enforced a shorter floor would pass here and be
 * refused in Chennai.
 */
const MIN_PASSWORD_LENGTH = 12;
const MAX_PASSWORD_LENGTH = 256;

/** `PasswordChange` in `backend/lumasense_api/schemas/users.py`. */
interface PasswordChange {
  current_password: string;
  new_password: string;
}

/** A parsed body, or the field errors that stopped it being one. */
interface ParsedPasswordChange {
  /** Null whenever `errors` is non-empty. */
  payload: PasswordChange | null;
  errors: FieldError[];
}

/**
 * Validate a body the way pydantic validates `PasswordChange`.
 *
 * Every rule the schema declares, including `extra="forbid"`: a field the
 * contract does not define means the caller believed it was sending something
 * the API would act on, and accepting it silently is how a settings form ends
 * up with a control that does nothing.
 *
 * @param body - the decoded request body.
 * @returns The payload, or the errors FastAPI would have answered with.
 */
function parsePasswordChange(body: Record<string, unknown>): ParsedPasswordChange {
  const errors: FieldError[] = [];
  const current = body['current_password'];
  const next = body['new_password'];

  if (typeof current !== 'string') {
    errors.push({
      field: 'current_password',
      error: current === undefined ? 'missing' : 'string_type',
    });
  }
  if (typeof next !== 'string') {
    errors.push({ field: 'new_password', error: next === undefined ? 'missing' : 'string_type' });
  } else if (next.length < MIN_PASSWORD_LENGTH) {
    errors.push({ field: 'new_password', error: 'string_too_short' });
  } else if (next.length > MAX_PASSWORD_LENGTH) {
    errors.push({ field: 'new_password', error: 'string_too_long' });
  }
  for (const field of Object.keys(body)) {
    if (field !== 'current_password' && field !== 'new_password') {
      errors.push({ field, error: 'extra_forbidden' });
    }
  }

  if (typeof current !== 'string' || typeof next !== 'string') return { payload: null, errors };
  if (errors.length > 0) return { payload: null, errors };
  return { payload: { current_password: current, new_password: next }, errors };
}

/**
 * Passwords changed since this process started, by user id.
 *
 * Kept beside the fixtures rather than written into them: `USERS` is shared
 * with every other handler module and is declared as the demo dataset, so a
 * change written back would outlive the test that made it and leave the next
 * one signing in with a password it never set. A user absent from here still
 * has the password the fixture gives them.
 */
const changedPasswords = new Map<string, string>();

/** The user's password as of now — the fixture's, unless it has been changed. */
function passwordOf(user: MockUser): string {
  return changedPasswords.get(user.id) ?? user.password;
}

/**
 * Forget every password change.
 *
 * Exported for the tests: this map is module state and `server.resetHandlers()`
 * does not touch it, so without this a suite that changed a parent's password
 * would break every later test that signs that parent in.
 */
export function resetPasswordChanges(): void {
  changedPasswords.clear();
}

/** Roles permitted to read clinical data (build spec 2.12). */
const CLINICAL_ROLES = new Set(['slp', 'admin', 'researcher']);

/**
 * `MEDIA_ROLES` in `backend/lumasense_api/api/deps.py`.
 *
 * Narrower than the clinical roles at one end and than the recording roles at
 * the other, and it has to be spelled out rather than derived from either. A
 * researcher reads pseudonymised aggregates and video identifies a child
 * however it is stored; a guardian may add footage of their own child and may
 * not play any back, their own included — the clinic decides what a family is
 * shown of an assessment, and a route that signed a URL for whoever asked is
 * one guessed video id away from another household's recording.
 */
const MEDIA_ROLES = new Set(['slp', 'admin']);

/** `PageParams` in `backend/lumasense_api/schemas/common.py`. */
const DEFAULT_PAGE_SIZE = 25;

/**
 * The largest page `PageParams` accepts.
 *
 * Capped there so one request cannot ask for the entire cohort and turn a
 * hosted database's connection budget into a denial of service.
 */
const MAX_PAGE_SIZE = 100;

interface PageParams {
  page: number;
  pageSize: number;
}

/**
 * Read `page` and `page_size` the way FastAPI resolves `PageParams`.
 *
 * Returns null where the API would have answered 422 before the route body
 * ran. Clamping instead would let a client that asks for a thousand rows look
 * correct here and be refused in Chennai.
 */
function readPage(params: URLSearchParams): PageParams | null {
  const page = Number(params.get('page') ?? 1);
  const pageSize = Number(params.get('page_size') ?? DEFAULT_PAGE_SIZE);
  if (!Number.isInteger(page) || page < 1) return null;
  if (!Number.isInteger(pageSize) || pageSize < 1 || pageSize > MAX_PAGE_SIZE) return null;
  return { page, pageSize };
}

/**
 * Read a boolean query parameter the way FastAPI reads one.
 *
 * Not `value === 'true'`: the API accepts `1`, `on` and `yes` as well, and a
 * mock that recognised only one spelling would serve the full list to a client
 * asking for `unread_only=1` — the bell would look right here and be wrong
 * against the service.
 *
 * @returns The value, or null where FastAPI would have refused with 422.
 */
function readBool(raw: string): boolean | null {
  const value = raw.toLowerCase();
  if (['1', 'true', 'on', 'yes'].includes(value)) return true;
  if (['0', 'false', 'off', 'no'].includes(value)) return false;
  return null;
}

export const handlers: readonly HttpHandler[] = [
  // --- auth ------------------------------------------------------------------

  http.post(`${BASE}/auth/login`, async ({ request }) => {
    const body = (await request.json()) as { email?: string; password?: string };
    const user = USERS.find(
      (candidate) => candidate.email.toLowerCase() === (body.email ?? '').toLowerCase(),
    );

    // `passwordOf`, not `user.password`: after `POST /auth/password` succeeds
    // the new password is the only one that signs this account in. A login that
    // kept reading the fixture would let a broken settings form report success
    // and leave the parent locked to their old credential.
    if (user === undefined || passwordOf(user) !== body.password) {
      // Deliberately identical for an unknown email and a wrong password: a
      // different message would let an attacker enumerate staff accounts.
      return HttpResponse.json({ detail: 'invalid_credentials' }, { status: 401 });
    }
    if (!user.active) {
      return HttpResponse.json({ detail: 'account_inactive' }, { status: 403 });
    }

    const token = `mock-token-${user.id}-${String(Date.now())}`;
    SESSIONS.set(token, user.email);
    return HttpResponse.json({
      access_token: token,
      refresh_token: `${token}-refresh`,
      token_type: 'bearer',
      expires_in: 3600,
    });
  }),

  http.post(`${BASE}/auth/refresh`, async ({ request }) => {
    const body = (await request.json()) as { refresh_token?: string };
    const base = (body.refresh_token ?? '').replace(/-refresh$/, '');
    const email = SESSIONS.get(base);
    if (email === undefined) return unauthorised();

    const token = `mock-token-refreshed-${String(Date.now())}`;
    SESSIONS.set(token, email);
    return HttpResponse.json({
      access_token: token,
      refresh_token: `${token}-refresh`,
      token_type: 'bearer',
      expires_in: 3600,
    });
  }),

  http.get(`${BASE}/auth/me`, ({ request }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    const { password: _password, ...safe } = user;
    return HttpResponse.json(safe);
  }),

  http.post(`${BASE}/auth/password`, async ({ request }) => {
    const user = currentUser(request);
    // Checked before the body is read, matching the order FastAPI resolves the
    // route in: `CurrentActorDep` is a dependency and runs before
    // `PasswordChange` is validated, so an anonymous caller is told only that
    // they are not authenticated and learns nothing about which field is wrong.
    if (user === null) return unauthorised();

    const { payload, errors } = parsePasswordChange(
      (await request.json()) as Record<string, unknown>,
    );
    if (payload === null) return validationError(errors);

    // The current password is required even though the caller is authenticated:
    // as `change_password` puts it, that is what stops an unattended session on
    // a shared clinical workstation being turned into permanent access. 401 and
    // `invalid_credentials`, the same as a failed login — a credential was
    // presented and refused, which is not the same as the role being wrong.
    if (payload.current_password !== passwordOf(user)) {
      return HttpResponse.json({ detail: 'invalid_credentials' }, { status: 401 });
    }

    changedPasswords.set(user.id, payload.new_password);
    // The caller's token stays valid: `change_password` revokes no session, and
    // a mock that signed them out here would send the settings screen chasing a
    // re-authentication the API never asks for.
    return new HttpResponse(null, { status: 204 });
  }),

  http.post(`${BASE}/auth/logout`, ({ request }) => {
    const header = request.headers.get('Authorization');
    if (header?.startsWith('Bearer ') === true) SESSIONS.delete(header.slice(7));
    return new HttpResponse(null, { status: 204 });
  }),

  // --- dashboard -------------------------------------------------------------

  http.get(`${BASE}/dashboard`, ({ request }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!CLINICAL_ROLES.has(user.role)) return forbidden();

    const active = PARTICIPANT_LIST.filter((p) => p.status === 'active');
    const summary: DashboardSummary = {
      participants_by_group: {
        g1: PARTICIPANT_LIST.filter((p) => p.group === 'g1').length,
        g2: PARTICIPANT_LIST.filter((p) => p.group === 'g2').length,
        g3: PARTICIPANT_LIST.filter((p) => p.group === 'g3').length,
      },
      active_participants: active.length,
      withdrawn_participants: PARTICIPANT_LIST.length - active.length,
      followups_due: PARTICIPANT_LIST.filter((p) => p.followup_due !== null).length,
      followups_overdue: PARTICIPANT_LIST.filter((p) => p.followup_overdue).length,
      videos_awaiting_qc: PARTICIPANT_LIST.reduce((n, p) => n + p.videos_awaiting_qc, 0),
      videos_processing: [...PARTICIPANTS.values()].reduce(
        (n, d) =>
          n + d.sessions.flatMap((s) => s.videos).filter((v) => v.status === 'processing').length,
        0,
      ),
      rerecord_requested: PARTICIPANT_LIST.reduce((n, p) => n + p.rerecord_requested, 0),
      recent_reports: [...PARTICIPANTS.values()].flatMap((d) => d.reports).slice(0, 5),
    };
    return HttpResponse.json(summary);
  }),

  // --- participants ----------------------------------------------------------

  http.get(`${BASE}/participants`, ({ request }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!CLINICAL_ROLES.has(user.role)) return forbidden();

    const url = new URL(request.url);
    const search = (url.searchParams.get('search') ?? '').toLowerCase();
    const group = url.searchParams.get('group');
    const status = url.searchParams.get('status');
    const dueOnly = url.searchParams.get('followup_due') === 'true';

    let items: readonly ParticipantSummary[] = PARTICIPANT_LIST;
    if (search !== '') {
      items = items.filter((p) => p.participant_code.toLowerCase().includes(search));
    }
    if (group !== null) items = items.filter((p) => p.group === group);
    if (status !== null) items = items.filter((p) => p.status === status);
    if (dueOnly) items = items.filter((p) => p.followup_due !== null);

    return HttpResponse.json({
      items,
      total: items.length,
      page: 1,
      page_size: items.length,
    });
  }),

  http.get(`${BASE}/participants/:code`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!CLINICAL_ROLES.has(user.role)) return forbidden();

    const detail = PARTICIPANTS.get(String(params['code']).toUpperCase());
    return detail === undefined ? notFound('Participant') : HttpResponse.json(detail);
  }),

  // --- identity vault: admin only, and audit-logged (build spec 2.12) --------

  http.get(`${BASE}/participants/:code/identity`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (user.role !== 'admin') return forbidden();

    const detail = PARTICIPANTS.get(String(params['code']).toUpperCase());
    if (detail === undefined) return notFound('Participant');
    return HttpResponse.json({
      participant_code: detail.participant.participant_code,
      guardian_name: 'Demo Guardian',
      child_name: 'Demo Child',
      phone: '+91 90000 00000',
      address: 'Demo address, Chennai',
    });
  }),

  // --- media -----------------------------------------------------------------

  http.get(`${BASE}/videos/:videoId/qc`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    // `ClinicalDep`, matching `get_qc`. A QC result names the activity and says
    // what the recording failed on, and this route is keyed by video id alone
    // with no guardian scoping behind it — unguarded, a family reads another
    // family's assessment by guessing an id.
    if (!CLINICAL_ROLES.has(user.role)) return forbidden();

    // Every recording the mock knows, not the fixtures alone. Footage a family
    // sent an hour ago is a row `list_sessions` returns and a row this route
    // must answer for; searching the seeded cohort meant the one recording a
    // clinician had just watched arrive was the one whose quality control came
    // back "video not found".
    const videoId = String(params['videoId']);
    const video = findVideo(videoId);
    // `video_not_found`, the code `_load_video` raises — and the same one for a
    // malformed id, so probing tells a caller nothing.
    if (video === undefined) {
      return HttpResponse.json({ detail: 'video_not_found' }, { status: 404 });
    }
    // 409, not an invented result: `get_qc` answers `qc_not_available` when no
    // QC row exists, and the web app already reads that as "quality control has
    // not run yet" rather than as a failure. Serving a full set of passes for a
    // recording nothing has checked is the one lie this endpoint must not tell.
    if (!video.qc_available) {
      return HttpResponse.json({ detail: 'qc_not_available' }, { status: 409 });
    }

    // The chain's verdict where this process ran one, and the recording's own
    // status otherwise. Not the served status: that reads `processing` while
    // the chain runs, and a recording already refused must not read as passing
    // for as long as its re-analysis takes.
    const outcome = qcOutcomeOf(videoId);
    const fails = outcome === null ? video.status === 'qc_failed' : outcome.fails;
    // Every declared dimension, including those that passed and those that did
    // not apply. A missing dimension reads as "not checked", which looks
    // identical to "checked and fine" to a clinician deciding whether to ask a
    // family to record again.
    const result: QcResult = qcResultFor(video.id, video.activity, fails);
    const analysedAt = outcome === null ? null : outcome.analysedAt;
    if (analysedAt === null) return HttpResponse.json(result);
    // Stamped with the moment the stage finished, not the fixture's month-old
    // date: a clinician watching quality control run must not be shown a
    // verdict dated before they pressed the button.
    return HttpResponse.json({ ...result, analysed_at: analysedAt });
  }),

  http.post(`${BASE}/videos/:videoId/playback-url`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    // `MediaDep`, matching `playback_url`. Refusing researchers alone was
    // enough while they were the only role outside the clinic; adding a parent
    // made this route mint a credential for any recording, another household's
    // included, for anyone who could guess a video id.
    if (!MEDIA_ROLES.has(user.role)) return forbidden();
    // Signed from the object key, so the suffix is whatever the recording was
    // actually stored as: `.webm` from a browser's MediaRecorder, `.mp4` from
    // the mobile app. Naming a WebM recording `.mp4` would hand a clinician a
    // URL every player refuses. A fixture recording has no key in this process;
    // those arrived from the app, as MP4.
    const videoId = String(params['videoId']);
    // `_load_video` then the empty-slot check, in that order, as
    // `playback_url` does (media.py:653-655). Without them this route signed a
    // URL for any string at all - `/videos/not-a-real-video/playback-url`
    // answered 200 - so a test asserting that a stranger cannot reach a
    // recording proved nothing, and a clinician could be handed a link to a
    // slot no bytes had ever arrived at.
    const video = findVideo(videoId);
    if (video === undefined) return refuseVideo(404, 'video_not_found');
    // A slot reserved and never filled. `create_upload` writes the row before
    // any bytes exist, so the row alone is not evidence of a recording, and
    // `playback_url` refuses one with no object key behind it.
    const slot = reservationFor(videoId);
    if (slot !== undefined && !slot.landed) return refuseVideo(409, 'video_not_uploaded');

    const key = mockObjectKey(videoId);
    return HttpResponse.json({
      url: `/mock-media/${key ?? `${videoId}.mp4`}`,
      expires_at: new Date(Date.now() + 300_000).toISOString(),
    });
  }),

  http.post(`${BASE}/videos/:videoId/rerecord`, async ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (user.role !== 'slp' && user.role !== 'admin') return forbidden();

    // This answered 204 and wrote nothing, so an SLP asking a family to record
    // again changed nothing the family could see - the same seam as an upload a
    // clinician could not see, in the other direction. `request_rerecord`
    // (media.py:715) loads the video, sets the flag, and returns the updated
    // summary; a 204 is not even the right shape.
    const videoId = String(params['videoId']);
    const video = findVideo(videoId);
    if (video === undefined) return refuseVideo(404, 'video_not_found');

    const body = (await request.json().catch(() => null)) as { reason?: unknown } | null;
    const reason = typeof body?.reason === 'string' ? body.reason.trim() : '';
    // `RerecordRequest.reason` is min_length=1: the text a parent reads about
    // what to do differently is required, not optional.
    if (reason.length === 0) return refuseVideo(422, 'validation_error');

    requestRerecord(videoId, reason);
    return HttpResponse.json({ ...video, rerecord_requested: true, rerecord_reason: reason });
  }),

  // --- results ---------------------------------------------------------------

  http.get(`${BASE}/results/profile/:code`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!CLINICAL_ROLES.has(user.role)) return forbidden();

    const detail = PARTICIPANTS.get(String(params['code']).toUpperCase());
    if (detail === undefined) return notFound('Participant');
    if (detail.latest_profile === null) {
      // 409, not 404, matching the API: the participant exists, the profile
      // does not. 404 would say the participant is unknown, which is a
      // different fact and a different thing to tell a clinician.
      return HttpResponse.json({ detail: 'profile_not_available' }, { status: 409 });
    }
    return HttpResponse.json(detail.latest_profile);
  }),

  http.get(`${BASE}/results/prediction/:code`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!CLINICAL_ROLES.has(user.role)) return forbidden();

    const detail = PARTICIPANTS.get(String(params['code']).toUpperCase());
    if (detail === undefined) return notFound('Participant');

    // One result for one horizon, matching the API. This previously returned a
    // list, which no caller could have used and which would have broken the
    // screen the moment it pointed at the real service.
    const horizon = new URL(request.url).searchParams.get('horizon') ?? 'm6';
    const prediction = detail.predictions.find((entry) => entry.horizon === horizon);
    if (prediction === undefined) {
      // 409, not 404: the participant exists, the prognosis does not.
      return HttpResponse.json({ detail: 'prediction_not_available' }, { status: 409 });
    }
    return HttpResponse.json(prediction);
  }),

  // --- reports ---------------------------------------------------------------

  http.get(`${BASE}/reports`, ({ request }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    // `ClinicalDep`, matching `list_reports`. This list is the whole cohort —
    // it is not scoped to the caller and never has been — so authentication
    // alone handed a signed-in guardian every participant's report.
    if (!CLINICAL_ROLES.has(user.role)) return forbidden();

    const reports = [...PARTICIPANTS.values()].flatMap((d) => d.reports);
    return HttpResponse.json({ items: reports, total: reports.length });
  }),

  http.post(`${BASE}/reports`, ({ request }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (user.role !== 'slp' && user.role !== 'admin') return forbidden();
    return HttpResponse.json(
      {
        id: `rpt-${String(Date.now())}`,
        participant_code: 'MUL-0001',
        generated_by: user.name,
        created_at: new Date().toISOString(),
        pdf_available: true,
      },
      { status: 201 },
    );
  }),

  // --- notifications ---------------------------------------------------------

  http.get(`${BASE}/notifications`, ({ request }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();

    const query = new URL(request.url).searchParams;
    const page = readPage(query);
    if (page === null) return unprocessable('pagination_invalid');

    const rawUnread = query.get('unread_only');
    const unreadOnly = rawUnread === null ? false : readBool(rawUnread);
    if (unreadOnly === null) return unprocessable('unread_only_invalid');

    // Filtered before the total is taken, as `list_notifications` counts the
    // filtered query: a total that ignored `unread_only` would put a number on
    // the bell that the page under it cannot account for.
    const own = ownedBy(user).filter((item) => !unreadOnly || item.read_at === null);
    const start = (page.page - 1) * page.pageSize;
    return HttpResponse.json({
      items: own.slice(start, start + page.pageSize).map(served),
      total: own.length,
      page: page.page,
      page_size: page.pageSize,
    });
  }),

  http.post(`${BASE}/notifications/:id/read`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    // Searched among the caller's own rows only, so someone else's row is
    // indistinguishable from one that does not exist — the same answer either
    // way, which is what stops this being used to discover that a notification
    // exists for another clinician.
    const item = ownedBy(user).find((candidate) => candidate.id === String(params['id']));
    if (item === undefined) return notFound('Notification');
    // Left alone if it is already read: `mark_read` only writes when `read_at`
    // is null, so a second call must not move the timestamp.
    item.read_at ??= new Date().toISOString();
    return new HttpResponse(null, { status: 204 });
  }),

  http.post(`${BASE}/notifications/read-all`, ({ request }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    const now = new Date().toISOString();
    for (const item of ownedBy(user)) {
      item.read_at ??= now;
    }
    return new HttpResponse(null, { status: 204 });
  }),

  // --- admin -----------------------------------------------------------------

  http.get(`${BASE}/admin/users`, ({ request }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (user.role !== 'admin') return forbidden();
    const safe = USERS.map(({ password: _password, ...rest }) => rest);
    return HttpResponse.json({ items: safe, total: safe.length });
  }),

  http.get(`${BASE}/admin/audit`, ({ request }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (user.role !== 'admin') return forbidden();

    const url = new URL(request.url);
    const action = url.searchParams.get('action');
    const items = action === null ? AUDIT_LOG : AUDIT_LOG.filter((e) => e.action === action);
    return HttpResponse.json({ items, total: items.length });
  }),

  http.get(`${BASE}/admin/retention`, ({ request }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (user.role !== 'admin') return forbidden();
    return HttpResponse.json({ items: RETENTION_JOBS, total: RETENTION_JOBS.length });
  }),

  // --- health ----------------------------------------------------------------

  http.get(`${BASE}/health`, () => HttpResponse.json({ status: 'ok', mode: 'mock' })),

  // --- guardians -------------------------------------------------------------

  // Registered here rather than in `server.ts` and `browser.ts`, so both pick
  // them up unchanged — and so they land ahead of `clinicalHandlers`, which
  // those two spread afterwards. The order matters for exactly one route: MSW
  // takes the first handler that returns a response, and the guardian view of
  // `/participants/:code/sessions` answers only a parent, passing every other
  // caller through to the clinical handler that owns it. The other way round,
  // the clinical 403 would win and lock a family out of their own child's
  // session.
  ...parentHandlers,
];
