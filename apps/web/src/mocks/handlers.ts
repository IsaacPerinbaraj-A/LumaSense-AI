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

import {
  AUDIT_LOG,
  NOTIFICATIONS,
  PARTICIPANTS,
  PARTICIPANT_LIST,
  RETENTION_JOBS,
  USERS,
  qcResultFor,
} from './fixtures/dataset';

// A wildcard origin, so one set of handlers works in both places they run:
// relative and same-origin in the browser, absolute in the Node test suite.
const BASE = '*/api/v1';

/** Tokens minted by the mock login, mapped back to the user. */
const SESSIONS = new Map<string, string>();

/** Mutable copy, so marking a notification read persists for the session. */
const notifications: NotificationItem[] = NOTIFICATIONS.map((item) => ({ ...item }));

function unauthorised(): HttpResponse {
  return HttpResponse.json({ detail: 'Not authenticated' }, { status: 401 });
}

function forbidden(): HttpResponse {
  return HttpResponse.json({ detail: 'Not permitted for your role' }, { status: 403 });
}

function notFound(what: string): HttpResponse {
  return HttpResponse.json({ detail: `${what} not found` }, { status: 404 });
}

/** Resolve the caller from the Authorization header, or null. */
function currentUser(request: Request): (typeof USERS)[number] | null {
  const header = request.headers.get('Authorization');
  if (header?.startsWith('Bearer ') !== true) return null;
  const email = SESSIONS.get(header.slice('Bearer '.length));
  if (email === undefined) return null;
  return USERS.find((user) => user.email === email) ?? null;
}

/** Roles permitted to read clinical data (build spec 2.12). */
const CLINICAL_ROLES = new Set(['slp', 'admin', 'researcher']);

export const handlers: readonly HttpHandler[] = [
  // --- auth ------------------------------------------------------------------

  http.post(`${BASE}/auth/login`, async ({ request }) => {
    const body = (await request.json()) as { email?: string; password?: string };
    const user = USERS.find(
      (candidate) => candidate.email.toLowerCase() === (body.email ?? '').toLowerCase(),
    );

    if (user === undefined || user.password !== body.password) {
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

    const videoId = String(params['videoId']);
    const video = [...PARTICIPANTS.values()]
      .flatMap((d) => d.sessions.flatMap((s) => s.videos))
      .find((candidate) => candidate.id === videoId);
    if (video === undefined) return notFound('Video');

    const result: QcResult = qcResultFor(video.id, video.activity, video.status === 'qc_failed');
    return HttpResponse.json(result);
  }),

  http.post(`${BASE}/videos/:videoId/playback-url`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (user.role === 'researcher') return forbidden(); // researchers never see media
    return HttpResponse.json({
      url: `/mock-media/${String(params['videoId'])}.mp4`,
      expires_at: new Date(Date.now() + 300_000).toISOString(),
    });
  }),

  http.post(`${BASE}/videos/:videoId/rerecord`, ({ request }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (user.role !== 'slp' && user.role !== 'admin') return forbidden();
    return new HttpResponse(null, { status: 204 });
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
    return HttpResponse.json({ items: notifications, total: notifications.length });
  }),

  http.post(`${BASE}/notifications/:id/read`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    const item = notifications.find((candidate) => candidate.id === String(params['id']));
    if (item === undefined) return notFound('Notification');
    item.read_at = new Date().toISOString();
    return HttpResponse.json(item);
  }),

  http.post(`${BASE}/notifications/read-all`, ({ request }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    const now = new Date().toISOString();
    for (const item of notifications) {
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
];
