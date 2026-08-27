/**
 * Tests for the mock API (build spec 1.4, Section 5).
 *
 * Run against `msw/node`, so they exercise the real handlers over real HTTP
 * without needing a browser Service Worker. That matters twice: the suite runs
 * in CI where there is no browser, and it verifies the fixtures independently of
 * whether any given browser will register a worker.
 *
 * The emphasis is on what the fixtures must guarantee for the UI to be
 * reviewable: every edge state the build spec names is reachable, and the
 * role-based access rules behave the way FastAPI will.
 */
import { setupServer } from 'msw/node';
import { afterAll, afterEach, beforeAll, describe, expect, it } from 'vitest';

import { QC_DIMENSIONS } from '@lumasense/shared';

import { handlers, resetPasswordChanges } from './handlers';
import type {
  DashboardSummary,
  ParticipantDetail,
  Paginated,
  ParticipantSummary,
  ProfileResult,
  QcResult,
  TokenPair,
} from '@/lib/api/types';

const server = setupServer(...handlers);
const BASE = 'http://localhost/api/v1';

beforeAll(() => {
  server.listen({ onUnhandledRequest: 'error' });
});
afterEach(() => {
  server.resetHandlers();
  // A changed password is module state in `handlers.ts`, and `resetHandlers`
  // does not reach it. Left in place, the account this suite changes would fail
  // to sign in with `demo` for every test that runs after it.
  resetPasswordChanges();
});
afterAll(() => {
  server.close();
});

async function signIn(email: string, password = 'demo'): Promise<string> {
  const response = await fetch(`${BASE}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  expect(response.status).toBe(200);
  const tokens = (await response.json()) as TokenPair;
  return tokens.access_token;
}

function authed(token: string): HeadersInit {
  return { Authorization: `Bearer ${token}` };
}

describe('authentication', () => {
  it('signs in a known account', async () => {
    const token = await signIn('slp1@niepmd.example');
    expect(token).toMatch(/^mock-token-/);
  });

  it('gives the same answer for an unknown email and a wrong password', async () => {
    // Different messages would let an attacker enumerate NIEPMD staff accounts.
    const unknown = await fetch(`${BASE}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: 'nobody@example.com', password: 'demo' }),
    });
    const wrongPassword = await fetch(`${BASE}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: 'slp1@niepmd.example', password: 'wrong' }),
    });

    expect(unknown.status).toBe(401);
    expect(wrongPassword.status).toBe(401);
    expect(await unknown.json()).toEqual(await wrongPassword.json());
  });

  it('refuses a deactivated account distinctly from a wrong password', async () => {
    const response = await fetch(`${BASE}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: 'former.staff@niepmd.example', password: 'demo' }),
    });
    expect(response.status).toBe(403);
  });

  it('rejects an unauthenticated request', async () => {
    expect((await fetch(`${BASE}/dashboard`)).status).toBe(401);
  });

  it('rejects a token that was signed out', async () => {
    const token = await signIn('slp1@niepmd.example');
    await fetch(`${BASE}/auth/logout`, { method: 'POST', headers: authed(token) });
    expect((await fetch(`${BASE}/auth/me`, { headers: authed(token) })).status).toBe(401);
  });
});

describe('changing your own password (POST /auth/password)', () => {
  const PARENT = 'parent1@example.com';
  /** The password every fixture account starts with. */
  const CURRENT = 'demo';
  /** Over the twelve-character floor `PasswordChange` declares. */
  const REPLACEMENT = 'monsoon-lantern-kite';

  function login(email: string, password: string): Promise<Response> {
    return fetch(`${BASE}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });
  }

  function changePassword(body: unknown, token?: string): Promise<Response> {
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (token !== undefined) headers['Authorization'] = `Bearer ${token}`;
    return fetch(`${BASE}/auth/password`, { method: 'POST', headers, body: JSON.stringify(body) });
  }

  it('signs the account in with the new password afterwards', async () => {
    const token = await signIn(PARENT);
    const changed = await changePassword(
      { current_password: CURRENT, new_password: REPLACEMENT },
      token,
    );

    expect(changed.status).toBe(204);
    // The assertion that makes the 204 worth anything: a handler that reported
    // success and changed nothing would let a broken settings form pass its own
    // test and lock a parent out only against the real service.
    expect((await login(PARENT, REPLACEMENT)).status).toBe(200);
  });

  it('stops accepting the old password once it has been changed', async () => {
    const token = await signIn(PARENT);
    await changePassword({ current_password: CURRENT, new_password: REPLACEMENT }, token);

    expect((await login(PARENT, CURRENT)).status).toBe(401);
  });

  it('refuses a wrong current password and leaves the account alone', async () => {
    // Required even though the caller is authenticated: it is what stops an
    // unattended session on a shared workstation becoming permanent access.
    const token = await signIn(PARENT);
    const response = await changePassword(
      { current_password: 'not-the-current-one', new_password: REPLACEMENT },
      token,
    );

    expect(response.status).toBe(401);
    expect((await response.json()) as unknown).toEqual({ detail: 'invalid_credentials' });
    expect((await login(PARENT, CURRENT)).status).toBe(200);
  });

  it('refuses an unauthenticated caller without looking at the body', async () => {
    const response = await changePassword({ current_password: CURRENT, new_password: 'short' });

    expect(response.status).toBe(401);
    expect((await response.json()) as unknown).toEqual({ detail: 'Not authenticated' });
  });

  it('refuses a new password under the length the schema requires', async () => {
    const token = await signIn(PARENT);
    const response = await changePassword(
      { current_password: CURRENT, new_password: 'short' },
      token,
    );
    const body = (await response.json()) as { detail: string; fields: unknown[] };

    expect(response.status).toBe(422);
    expect(body.detail).toBe('validation_error');
    expect(body.fields).toContainEqual({ field: 'new_password', error: 'string_too_short' });
    // Refused all the way: the account still has the password it started with.
    expect((await login(PARENT, CURRENT)).status).toBe(200);
  });
});

describe('role-based access (build spec 2.12)', () => {
  it('lets only an administrator read the identity vault', async () => {
    const slp = await signIn('slp1@niepmd.example');
    const admin = await signIn('admin@niepmd.example');

    const asSlp = await fetch(`${BASE}/participants/MUL-0001/identity`, { headers: authed(slp) });
    const asAdmin = await fetch(`${BASE}/participants/MUL-0001/identity`, {
      headers: authed(admin),
    });

    expect(asSlp.status).toBe(403);
    expect(asAdmin.status).toBe(200);
  });

  it('never issues a media playback URL to a researcher', async () => {
    // A researcher reads pseudonymized aggregates. Video is identifying however
    // it is stored, so it is outside their role entirely.
    const researcher = await signIn('researcher@niepmd.example');
    const response = await fetch(`${BASE}/videos/MUL-0001-a3/playback-url`, {
      method: 'POST',
      headers: authed(researcher),
    });
    expect(response.status).toBe(403);
  });

  it('keeps a parent out of the clinical workspace', async () => {
    const parent = await signIn('parent1@example.com');
    expect((await fetch(`${BASE}/dashboard`, { headers: authed(parent) })).status).toBe(403);
    expect((await fetch(`${BASE}/participants`, { headers: authed(parent) })).status).toBe(403);
  });

  it('restricts the audit log to administrators', async () => {
    const slp = await signIn('slp1@niepmd.example');
    expect((await fetch(`${BASE}/admin/audit`, { headers: authed(slp) })).status).toBe(403);
  });
});

describe('the demo dataset covers every edge state (build spec 1.4)', () => {
  it('has twelve participants across all three groups', async () => {
    const token = await signIn('slp1@niepmd.example');
    const response = await fetch(`${BASE}/participants`, { headers: authed(token) });
    const page = (await response.json()) as Paginated<ParticipantSummary>;

    expect(page.items).toHaveLength(12);
    expect(new Set(page.items.map((p) => p.group))).toEqual(new Set(['g1', 'g2', 'g3']));
  });

  it('includes a withdrawn participant', async () => {
    const token = await signIn('slp1@niepmd.example');
    const page = (await (
      await fetch(`${BASE}/participants`, { headers: authed(token) })
    ).json()) as Paginated<ParticipantSummary>;
    expect(page.items.some((p) => p.status === 'withdrawn')).toBe(true);
  });

  it('includes a re-record request and a session still processing', async () => {
    const token = await signIn('slp1@niepmd.example');
    const summary = (await (
      await fetch(`${BASE}/dashboard`, { headers: authed(token) })
    ).json()) as DashboardSummary;

    expect(summary.rerecord_requested).toBeGreaterThan(0);
    expect(summary.videos_processing).toBeGreaterThan(0);
  });

  it('includes a follow-up that is overdue', async () => {
    const token = await signIn('slp1@niepmd.example');
    const summary = (await (
      await fetch(`${BASE}/dashboard`, { headers: authed(token) })
    ).json()) as DashboardSummary;
    expect(summary.followups_overdue).toBeGreaterThan(0);
  });

  it('includes a participant with no profile yet, as a real empty state', async () => {
    const token = await signIn('slp1@niepmd.example');
    // MUL-0011 has a baseline but no recordings.
    const response = await fetch(`${BASE}/results/profile/MUL-0011`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    // 409, not 404: the participant exists, the profile does not. 404 would say
    // the participant is unknown, which is a different fact and a different
    // thing to tell a clinician. The API draws the same distinction.
    expect(response.status).toBe(409);
  });

  it('includes a low-confidence prediction, so the warning path is reachable', async () => {
    const token = await signIn('slp1@niepmd.example');
    const detail = (await (
      await fetch(`${BASE}/participants/MUL-0007`, { headers: authed(token) })
    ).json()) as ParticipantDetail;

    expect(detail.latest_profile?.overall_confidence).toBeLessThan(0.5);
  });
});

describe('capability masking reaches the UI (build spec 2.6)', () => {
  it('reports a masked domain with its flags and no rating', async () => {
    const token = await signIn('slp1@niepmd.example');
    // MUL-0002 cannot point or reach.
    const profile = (await (
      await fetch(`${BASE}/results/profile/MUL-0002`, { headers: authed(token) })
    ).json()) as ProfileResult;

    const masked = profile.domains.filter((d) => d.unrated_reason === 'masked');
    expect(masked.length).toBeGreaterThan(0);
    for (const domain of masked) {
      expect(domain.rating).toBeNull();
      expect(domain.confidence).toBeNull();
      expect(domain.masked_by.length).toBeGreaterThan(0);
    }
  });

  it('distinguishes thin evidence from masking', async () => {
    const token = await signIn('slp1@niepmd.example');
    // MUL-0003 lost an activity to a QC failure.
    const profile = (await (
      await fetch(`${BASE}/results/profile/MUL-0003`, { headers: authed(token) })
    ).json()) as ProfileResult;

    const thin = profile.domains.filter((d) => d.unrated_reason === 'insufficient_evidence');
    expect(thin.length).toBeGreaterThan(0);
    for (const domain of thin) {
      // Actionable, unlike masking: it names no capability flag.
      expect(domain.masked_by).toHaveLength(0);
    }
  });

  it('carries the verbatim disclaimer on every AI payload (build spec 2.10)', async () => {
    const token = await signIn('slp1@niepmd.example');
    const profile = (await (
      await fetch(`${BASE}/results/profile/MUL-0001`, { headers: authed(token) })
    ).json()) as ProfileResult;

    expect(profile.disclaimer).toBe(
      'Decision support — not a replacement for clinical assessment.',
    );
  });
});

describe('quality control (build spec 2.9)', () => {
  it('returns every declared dimension, so none reads as unchecked', async () => {
    const token = await signIn('slp1@niepmd.example');
    const qc = (await (
      await fetch(`${BASE}/videos/MUL-0001-a1/qc`, { headers: authed(token) })
    ).json()) as QcResult;

    const returned = new Set(qc.dimensions.map((d) => d.dimension));
    const declared = new Set(Object.keys(QC_DIMENSIONS));
    expect(returned).toEqual(declared);
  });

  it('marks hands-visible not applicable on an activity that does not need hands', async () => {
    const token = await signIn('slp1@niepmd.example');
    const qc = (await (
      await fetch(`${BASE}/videos/MUL-0001-a1/qc`, { headers: authed(token) })
    ).json()) as QcResult;

    const hands = qc.dimensions.find((d) => d.dimension === 'hands_visible');
    expect(hands?.outcome).toBe('not_applicable');
  });

  it('fails a recording that failed QC, with a parent-facing hint', async () => {
    const token = await signIn('slp1@niepmd.example');
    const qc = (await (
      await fetch(`${BASE}/videos/MUL-0003-a2/qc`, { headers: authed(token) })
    ).json()) as QcResult;

    expect(qc.overall_pass).toBe(false);
    expect(qc.parent_hints.length).toBeGreaterThan(0);
    expect(qc.parent_hints.every((hint) => hint.length > 0)).toBe(true);
  });
});

describe('participant filtering', () => {
  it('filters by group and by status', async () => {
    const token = await signIn('slp1@niepmd.example');

    const g1 = (await (
      await fetch(`${BASE}/participants?group=g1`, { headers: authed(token) })
    ).json()) as Paginated<ParticipantSummary>;
    expect(g1.items.every((p) => p.group === 'g1')).toBe(true);

    const active = (await (
      await fetch(`${BASE}/participants?status=active`, { headers: authed(token) })
    ).json()) as Paginated<ParticipantSummary>;
    expect(active.items.every((p) => p.status === 'active')).toBe(true);
  });

  it('searches by participant code', async () => {
    const token = await signIn('slp1@niepmd.example');
    const page = (await (
      await fetch(`${BASE}/participants?search=mul-0004`, { headers: authed(token) })
    ).json()) as Paginated<ParticipantSummary>;

    expect(page.items).toHaveLength(1);
    expect(page.items[0]?.participant_code).toBe('MUL-0004');
  });

  it('returns 404 for a participant that does not exist', async () => {
    const token = await signIn('slp1@niepmd.example');
    const response = await fetch(`${BASE}/participants/MUL-9999`, { headers: authed(token) });
    expect(response.status).toBe(404);
  });
});

describe('notifications', () => {
  it('reports unread notifications and can mark them all read', async () => {
    const token = await signIn('slp1@niepmd.example');

    const before = (await (
      await fetch(`${BASE}/notifications`, { headers: authed(token) })
    ).json()) as { items: { read_at: string | null }[] };
    expect(before.items.some((item) => item.read_at === null)).toBe(true);

    await fetch(`${BASE}/notifications/read-all`, { method: 'POST', headers: authed(token) });

    const after = (await (
      await fetch(`${BASE}/notifications`, { headers: authed(token) })
    ).json()) as { items: { read_at: string | null }[] };
    expect(after.items.every((item) => item.read_at !== null)).toBe(true);
  });
});
