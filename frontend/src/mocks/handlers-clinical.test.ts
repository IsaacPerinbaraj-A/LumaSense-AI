/**
 * The P9 clinical mock API.
 *
 * Tested through `msw/node` over real HTTP, like the P8 handlers: no browser,
 * no Service Worker, and the fixtures stay honest independently of whether a
 * given browser will register one.
 *
 * The tests that matter are the ones about masking. A screen reviewed against
 * these fixtures is only trustworthy if the fixtures themselves keep "not
 * physically demonstrable" and "not enough evidence" apart.
 */
import { DOMAIN_KEYS } from '@lumasense/shared';
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from 'vitest';

import { resetClinicalState } from './handlers-clinical';
import { server } from './server';

const BASE = 'http://localhost/api/v1';

beforeAll(() => {
  server.listen({ onUnhandledRequest: 'error' });
});
afterEach(() => {
  server.resetHandlers();
});
afterAll(() => {
  server.close();
});

let token = '';

beforeEach(async () => {
  resetClinicalState();
  const response = await fetch(`${BASE}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: 'slp1@niepmd.example', password: 'demo' }),
  });
  token = ((await response.json()) as { access_token: string }).access_token;
});

function auth(): HeadersInit {
  return { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };
}

describe('ratings', () => {
  it('returns every timepoint with the six domains in spec order', async () => {
    const response = await fetch(`${BASE}/participants/MUL-0001/ratings`, { headers: auth() });
    expect(response.status).toBe(200);

    const body = (await response.json()) as {
      timepoints: { timepoint: string; ratings: { domain: string }[] }[];
      evidence: { domain: string }[];
    };
    expect(body.timepoints.map((t) => t.timepoint)).toEqual(['baseline', 'm6', 'm12']);
    expect(body.evidence.map((e) => e.domain)).toEqual([...DOMAIN_KEYS]);
  });

  it('reports full evidence for a participant with no limitations', async () => {
    const response = await fetch(`${BASE}/participants/MUL-0001/masking`, { headers: auth() });
    const body = (await response.json()) as {
      coverage: number;
      would_be_unrated_as: string | null;
    }[];
    expect(body.every((item) => item.coverage === 1)).toBe(true);
    expect(body.every((item) => item.would_be_unrated_as === null)).toBe(true);
  });

  it('reduces evidence for a child who cannot point or reach', async () => {
    const response = await fetch(`${BASE}/participants/MUL-0002/masking`, { headers: auth() });
    const body = (await response.json()) as {
      coverage: number;
      masked_by: string[];
      available_features: number;
      total_features: number;
    }[];

    expect(body.some((item) => item.available_features < item.total_features)).toBe(true);
    const affected = body.filter((item) => item.masked_by.length > 0);
    expect(affected.length).toBeGreaterThan(0);
    // AAC use is context for interpretation. It never excludes anything.
    expect(affected.every((item) => !item.masked_by.includes('uses_aac'))).toBe(true);
  });

  it('names the physical limitation without implying absent communication', async () => {
    const response = await fetch(`${BASE}/participants/MUL-0002/masking/explanation`, {
      headers: auth(),
    });
    const { reason } = (await response.json()) as { reason: string };
    expect(reason.length).toBeGreaterThan(0);
    for (const forbidden of ['absent', 'no communication', 'cannot communicate']) {
      expect(reason.toLowerCase()).not.toContain(forbidden);
    }
  });

  it('persists a submitted rating within the session', async () => {
    const payload = {
      ratings: DOMAIN_KEYS.map((domain) => ({ domain, rating: 3, unrated_reason: null })),
    };
    const put = await fetch(`${BASE}/participants/MUL-0005/ratings/baseline`, {
      method: 'PUT',
      headers: auth(),
      body: JSON.stringify(payload),
    });
    expect(put.status).toBe(200);

    // A mock that discarded writes would let a broken form reach review
    // looking like it worked.
    const get = await fetch(`${BASE}/participants/MUL-0005/ratings`, { headers: auth() });
    const body = (await get.json()) as {
      timepoints: { timepoint: string; ratings: { rating: number | null }[] }[];
    };
    const baseline = body.timepoints.find((t) => t.timepoint === 'baseline');
    expect(baseline?.ratings.every((r) => r.rating === 3)).toBe(true);
  });

  it('keeps the six domains in spec order after a partial submission', async () => {
    await fetch(`${BASE}/participants/MUL-0005/ratings/baseline`, {
      method: 'PUT',
      headers: auth(),
      body: JSON.stringify({
        ratings: [{ domain: 'imitation', rating: 1, unrated_reason: null }],
      }),
    });
    const get = await fetch(`${BASE}/participants/MUL-0005/ratings`, { headers: auth() });
    const body = (await get.json()) as {
      timepoints: { timepoint: string; ratings: { domain: string }[] }[];
    };
    const baseline = body.timepoints.find((t) => t.timepoint === 'baseline');
    const order = baseline?.ratings.map((r) => r.domain) ?? [];
    // A clinician comparing two participants must not have to check which row
    // is which.
    expect(order).toEqual([...DOMAIN_KEYS].filter((d) => order.includes(d)));
  });

  it('does not derive the overall level from the domain ratings', async () => {
    interface Body {
      timepoints: { timepoint: string; overall_level: number | null }[];
    }
    const read = async (): Promise<number | null | undefined> => {
      const body = (await (
        await fetch(`${BASE}/participants/MUL-0005/ratings`, { headers: auth() })
      ).json()) as Body;
      return body.timepoints.find((t) => t.timepoint === 'baseline')?.overall_level;
    };

    const before = await read();

    // Six zeroes. If the level were an average of the domains, this would move
    // it — the clinical model is explicit that it is not.
    await fetch(`${BASE}/participants/MUL-0005/ratings/baseline`, {
      method: 'PUT',
      headers: auth(),
      body: JSON.stringify({
        ratings: DOMAIN_KEYS.map((domain) => ({ domain, rating: 0, unrated_reason: null })),
      }),
    });
    expect(await read()).toBe(before);
  });

  it('records an overall level that disagrees with the domain mean', async () => {
    await fetch(`${BASE}/participants/MUL-0005/ratings/baseline`, {
      method: 'PUT',
      headers: auth(),
      body: JSON.stringify({
        ratings: DOMAIN_KEYS.map((domain) => ({ domain, rating: 0, unrated_reason: null })),
      }),
    });
    await fetch(`${BASE}/participants/MUL-0005/overall-level/baseline`, {
      method: 'PUT',
      headers: auth(),
      body: JSON.stringify({ level: 5, rationale: 'Rich AAC use' }),
    });

    const body = (await (
      await fetch(`${BASE}/participants/MUL-0005/ratings`, { headers: auth() })
    ).json()) as { timepoints: { timepoint: string; overall_level: number | null }[] };
    // Six zeroes and an overall level of five: the clinician's judgement stands.
    expect(body.timepoints.find((t) => t.timepoint === 'baseline')?.overall_level).toBe(5);
  });

  it('refuses a rating from a researcher', async () => {
    const login = await fetch(`${BASE}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: 'researcher@niepmd.example', password: 'demo' }),
    });
    const researcher = ((await login.json()) as { access_token: string }).access_token;

    const response = await fetch(`${BASE}/participants/MUL-0005/ratings/baseline`, {
      method: 'PUT',
      headers: { Authorization: `Bearer ${researcher}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({ ratings: [{ domain: 'sharing', rating: 2, unrated_reason: null }] }),
    });
    expect(response.status).toBe(403);
  });

  it('refuses an unauthenticated read', async () => {
    const response = await fetch(`${BASE}/participants/MUL-0001/ratings`);
    expect(response.status).toBe(401);
  });
});

describe('follow-ups', () => {
  it('lists outstanding visits soonest first', async () => {
    const response = await fetch(`${BASE}/follow-ups`, { headers: auth() });
    const body = (await response.json()) as { items: { due_on: string }[] };
    const dates = body.items.map((item) => item.due_on);
    expect(dates).toEqual([...dates].sort((a, b) => a.localeCompare(b)));
  });

  it('reports an overdue visit', async () => {
    const response = await fetch(`${BASE}/follow-ups?overdue_only=true`, { headers: auth() });
    const body = (await response.json()) as { items: { overdue: boolean }[] };
    expect(body.items.length).toBeGreaterThan(0);
    expect(body.items.every((item) => item.overdue)).toBe(true);
  });

  it('never lists a withdrawn participant', async () => {
    // Leaving them on the list is how a clinic contacts a family that asked to
    // stop.
    const response = await fetch(`${BASE}/follow-ups`, { headers: auth() });
    const body = (await response.json()) as { items: { participant_code: string }[] };
    expect(body.items.some((item) => item.participant_code === 'MUL-0012')).toBe(false);
  });

  it('removes a visit once completed, and refuses a second completion', async () => {
    const listed = (await (await fetch(`${BASE}/follow-ups`, { headers: auth() })).json()) as {
      items: { participant_code: string; timepoint: string }[];
    };
    const [first] = listed.items;
    if (first === undefined) throw new Error('the demo data must schedule a follow-up');

    const path = `${BASE}/participants/${first.participant_code}/follow-ups/${first.timepoint}/complete`;
    expect((await fetch(path, { method: 'POST', headers: auth() })).status).toBe(200);
    expect((await fetch(path, { method: 'POST', headers: auth() })).status).toBe(409);
  });
});

describe('enrolment', () => {
  it('rejects a code already in use', async () => {
    const response = await fetch(`${BASE}/participants`, {
      method: 'POST',
      headers: auth(),
      body: JSON.stringify({ participant_code: 'MUL-0001' }),
    });
    expect(response.status).toBe(409);
  });

  it('accepts a new code', async () => {
    const response = await fetch(`${BASE}/participants`, {
      method: 'POST',
      headers: auth(),
      body: JSON.stringify({ participant_code: 'MUL-0500' }),
    });
    expect(response.status).toBe(201);
  });

  it('refuses withdrawal of an already-withdrawn participant', async () => {
    const response = await fetch(`${BASE}/participants/MUL-0012/withdraw`, {
      method: 'POST',
      headers: auth(),
      body: JSON.stringify({ reason: 'test' }),
    });
    expect(response.status).toBe(409);
  });
});

describe('opening a session', () => {
  async function tokenFor(email: string): Promise<string> {
    const response = await fetch(`${BASE}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password: 'demo' }),
    });
    return ((await response.json()) as { access_token: string }).access_token;
  }

  function as(other: string): HeadersInit {
    return { Authorization: `Bearer ${other}`, 'Content-Type': 'application/json' };
  }

  interface Session {
    id: string;
    participant_code: string;
    timepoint: string;
    session_date: string;
    uploaded_via: string;
    notes: string | null;
    videos: unknown[];
  }

  async function open(code: string, headers: HeadersInit, body: unknown): Promise<Response> {
    return fetch(`${BASE}/participants/${code}/sessions`, {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
    });
  }

  it('returns the created session, empty, at the timepoint that was asked for', async () => {
    const response = await open('MUL-0011', auth(), { timepoint: 'm6', uploaded_via: 'web' });
    expect(response.status).toBe(201);

    const created = (await response.json()) as Session;
    expect(created.timepoint).toBe('m6');
    expect(created.participant_code).toBe('MUL-0011');
    expect(created.uploaded_via).toBe('web');
    // Nothing has been recorded yet. A session that came back with videos
    // would send the recording flow looking for footage that does not exist.
    expect(created.videos).toEqual([]);
    expect(created.id.length).toBeGreaterThan(0);
  });

  it('persists it, so the participant with no recordings now has one', async () => {
    // The case that is broken in real mode: without this route nothing can open
    // a session, and MUL-0011 has none seeded, so the family has nothing to
    // record into.
    const created = (await (
      await open('MUL-0011', auth(), { timepoint: 'baseline' })
    ).json()) as Session;

    const listed = (await (
      await fetch(`${BASE}/participants/MUL-0011/sessions`, { headers: auth() })
    ).json()) as Session[];
    expect(listed.map((session) => session.id)).toEqual([created.id]);
  });

  it('lists a freshly opened session ahead of the seeded one', async () => {
    // `list_sessions` orders newest first, and the seeded session is a month
    // old: a clinician who just opened one must not have to scroll for it.
    const created = (await (
      await open('MUL-0001', auth(), { timepoint: 'm12' })
    ).json()) as Session;

    const listed = (await (
      await fetch(`${BASE}/participants/MUL-0001/sessions`, { headers: auth() })
    ).json()) as Session[];
    expect(listed.length).toBe(2);
    expect(listed[0]?.id).toBe(created.id);
  });

  it('defaults the upload source and the date the way the schema does', async () => {
    const created = (await (
      await open('MUL-0011', auth(), { timepoint: 'baseline' })
    ).json()) as Session;
    expect(created.uploaded_via).toBe('mobile');
    expect(created.session_date).toBe(new Date().toISOString().slice(0, 10));
    expect(created.notes).toBeNull();
  });

  it('refuses a researcher', async () => {
    // ClinicianDep, not ClinicalDep: a timepoint places the recording in the
    // study, which is not a read.
    const response = await open('MUL-0011', as(await tokenFor('researcher@niepmd.example')), {
      timepoint: 'baseline',
    });
    expect(response.status).toBe(403);
  });

  it('refuses a parent, including for their own child', async () => {
    // parent1 is MUL-0001's guardian, and still may not choose a timepoint.
    const response = await open('MUL-0001', as(await tokenFor('parent1@example.com')), {
      timepoint: 'baseline',
    });
    expect(response.status).toBe(403);
  });

  it('refuses an unauthenticated caller', async () => {
    const response = await open(
      'MUL-0011',
      { 'Content-Type': 'application/json' },
      { timepoint: 'baseline' },
    );
    expect(response.status).toBe(401);
  });

  it('answers an unknown participant with 404', async () => {
    const response = await open('MUL-9999', auth(), { timepoint: 'baseline' });
    expect(response.status).toBe(404);
  });

  it('refuses a withdrawn participant with 409', async () => {
    // A family that asked to stop must not have new footage collected.
    const response = await open('MUL-0012', auth(), { timepoint: 'm6' });
    expect(response.status).toBe(409);
    expect(((await response.json()) as { detail: string }).detail).toBe('participant_withdrawn');
  });

  it('rejects an unknown timepoint before it looks the participant up', async () => {
    const response = await open('MUL-9999', auth(), { timepoint: 'm18' });
    expect(response.status).toBe(422);
  });

  it('does not carry a session into the next test', async () => {
    // The pair to the one above it: `resetClinicalState` runs between tests,
    // and a session that survived it would make every later GET depend on
    // which tests ran first.
    const listed = (await (
      await fetch(`${BASE}/participants/MUL-0011/sessions`, { headers: auth() })
    ).json()) as Session[];
    expect(listed).toEqual([]);
  });
});
