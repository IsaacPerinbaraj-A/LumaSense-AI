/**
 * The P10 media, results and admin surface.
 *
 * The tests that earn their place here are the boundaries: who may watch a
 * recording, what a masked result is allowed to contain, and whether an
 * at-ceiling domain can be mistaken for a low probability.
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

async function signIn(email: string): Promise<string> {
  const response = await fetch(`${BASE}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password: 'demo' }),
  });
  return ((await response.json()) as { access_token: string }).access_token;
}

function bearer(token: string): HeadersInit {
  return { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };
}

let slp = '';
let researcher = '';
let admin = '';
/** The guardian of MUL-0001 — the child every recording below belongs to. */
let parent = '';

beforeEach(async () => {
  resetClinicalState();
  slp = await signIn('slp1@niepmd.example');
  researcher = await signIn('researcher@niepmd.example');
  admin = await signIn('admin@niepmd.example');
  parent = await signIn('parent1@example.com');
});

async function firstVideoId(): Promise<string> {
  const sessions = (await (
    await fetch(`${BASE}/participants/MUL-0001/sessions`, { headers: bearer(slp) })
  ).json()) as { videos: { id: string }[] }[];
  const [session] = sessions;
  const video = session?.videos[0];
  if (video === undefined) throw new Error('the demo data must contain a recording');
  return video.id;
}

describe('recordings', () => {
  it('lists the five-activity protocol in order', async () => {
    const sessions = (await (
      await fetch(`${BASE}/participants/MUL-0001/sessions`, { headers: bearer(slp) })
    ).json()) as { videos: { activity: string }[] }[];
    expect(sessions[0]?.videos.map((v) => v.activity)).toEqual(['a1', 'a2', 'a3', 'a4', 'a5']);
  });

  it('lets a researcher see that recordings exist', async () => {
    // Metadata, not media: five recordings and their states is not identifying.
    const response = await fetch(`${BASE}/participants/MUL-0001/sessions`, {
      headers: bearer(researcher),
    });
    expect(response.status).toBe(200);
  });

  it('never returns a URL in a session listing', async () => {
    // A stored URL outlives its signature and reaches logs and exports.
    const text = await (
      await fetch(`${BASE}/participants/MUL-0001/sessions`, { headers: bearer(slp) })
    ).text();
    expect(text).not.toContain('http');
  });

  it('gives a clinician a playback URL that expires', async () => {
    const response = await fetch(`${BASE}/videos/${await firstVideoId()}/playback-url`, {
      method: 'POST',
      headers: bearer(slp),
    });
    expect(response.status).toBe(200);

    const body = (await response.json()) as { url: string; expires_at: string };
    expect(body.url).toBeTruthy();
    const remaining = new Date(body.expires_at).getTime() - Date.now();
    expect(remaining).toBeGreaterThan(0);
    expect(remaining).toBeLessThanOrEqual(60 * 60 * 1000);
  });

  it('refuses a researcher a playback URL', async () => {
    // The boundary the whole media guard exists for.
    const response = await fetch(`${BASE}/videos/${await firstVideoId()}/playback-url`, {
      method: 'POST',
      headers: bearer(researcher),
    });
    expect(response.status).toBe(403);
  });

  it('refuses a guardian a playback URL for their own child’s recording', async () => {
    // MUL-0001 is this caller's child, so nothing about the link refuses them:
    // `MediaDep` does. What a family is shown of an assessment is the clinic's
    // decision, and the route that signs the URL is keyed by video id alone —
    // admitting the role at all would put every other household's recordings
    // one guessed id away.
    const response = await fetch(`${BASE}/videos/${await firstVideoId()}/playback-url`, {
      method: 'POST',
      headers: bearer(parent),
    });
    expect(response.status).toBe(403);
  });

  it('refuses a guardian a quality-control result for their own child', async () => {
    // `ClinicalDep` on `get_qc`, for the same reason: a QC result is an
    // assessment, and the route has no guardian scoping to fall back on.
    const response = await fetch(`${BASE}/videos/${await firstVideoId()}/qc`, {
      headers: bearer(parent),
    });
    expect(response.status).toBe(403);
  });

  it('reports every declared quality-control dimension', async () => {
    const response = await fetch(`${BASE}/videos/${await firstVideoId()}/qc`, {
      headers: bearer(slp),
    });
    const body = (await response.json()) as { dimensions: { dimension: string }[] };
    // A missing dimension reads as "not checked", which looks the same as
    // "checked and fine" and means something very different.
    expect(body.dimensions.length).toBeGreaterThan(10);
  });

  it('queues an analysis chain once and refuses a second', async () => {
    const videoId = await firstVideoId();
    const first = await fetch(`${BASE}/videos/${videoId}/analyse`, {
      method: 'POST',
      headers: bearer(slp),
    });
    expect(first.status).toBe(202);
    expect(((await first.json()) as { stages: string[] }).stages).toEqual([
      'qc',
      'detect',
      'profile',
      'report_refresh',
    ]);

    const again = await fetch(`${BASE}/videos/${videoId}/analyse`, {
      method: 'POST',
      headers: bearer(slp),
    });
    expect(again.status).toBe(409);
  });

  it('refuses a researcher the ability to trigger analysis', async () => {
    const response = await fetch(`${BASE}/videos/${await firstVideoId()}/analyse`, {
      method: 'POST',
      headers: bearer(researcher),
    });
    expect(response.status).toBe(403);
  });
});

describe('model results', () => {
  it('carries a disclaimer on every profile', async () => {
    const body = (await (
      await fetch(`${BASE}/results/profile/MUL-0001`, { headers: bearer(slp) })
    ).json()) as { disclaimer: string };
    expect(body.disclaimer.length).toBeGreaterThan(0);
  });

  it('returns masked domains with no rating and no confidence', async () => {
    const body = (await (
      await fetch(`${BASE}/results/profile/MUL-0002`, { headers: bearer(slp) })
    ).json()) as {
      domains: {
        unrated_reason: string | null;
        rating: number | null;
        confidence: number | null;
        masked_by: string[];
      }[];
    };

    const masked = body.domains.filter((d) => d.unrated_reason === 'masked');
    expect(masked.length).toBeGreaterThan(0);
    for (const domain of masked) {
      expect(domain.rating).toBeNull();
      expect(domain.confidence).toBeNull();
      // A domain that says only "unrated" is not explainable to a family.
      expect(domain.masked_by.length).toBeGreaterThan(0);
    }
  });

  it('returns profile domains in the spec order', async () => {
    const body = (await (
      await fetch(`${BASE}/results/profile/MUL-0001`, { headers: bearer(slp) })
    ).json()) as { domains: { domain: string }[] };
    const order = body.domains.map((d) => d.domain);
    expect(order).toEqual([...DOMAIN_KEYS].filter((d) => order.includes(d)));
  });

  it('keeps an at-ceiling domain distinct from a masked one', async () => {
    const body = (await (
      await fetch(`${BASE}/results/prediction/MUL-0004`, { headers: bearer(slp) })
    ).json()) as {
      domains: { at_ceiling: boolean; probability: number | null; masked_by: string[] }[];
    };

    const ceiling = body.domains.filter((d) => d.at_ceiling);
    expect(ceiling.length).toBeGreaterThan(0);
    for (const domain of ceiling) {
      // "Already at the top of the scale" is not "expected not to improve",
      // and it is not "not physically demonstrable".
      expect(domain.probability).toBeNull();
      expect(domain.masked_by).toHaveLength(0);
    }
  });

  it('reports a prediction interval around every estimate', async () => {
    const body = (await (
      await fetch(`${BASE}/results/prediction/MUL-0007`, { headers: bearer(slp) })
    ).json()) as {
      p_improve_overall: number;
      overall_lower: number;
      overall_upper: number;
    };
    expect(body.overall_lower).toBeLessThanOrEqual(body.p_improve_overall);
    expect(body.overall_upper).toBeGreaterThanOrEqual(body.p_improve_overall);
  });
});

describe('administration', () => {
  it('lets only an administrator read the account list', async () => {
    expect((await fetch(`${BASE}/admin/users`, { headers: bearer(slp) })).status).toBe(403);
    expect((await fetch(`${BASE}/admin/users`, { headers: bearer(admin) })).status).toBe(200);
  });

  it('lets only an administrator read the audit log', async () => {
    expect((await fetch(`${BASE}/admin/audit`, { headers: bearer(slp) })).status).toBe(403);
    expect((await fetch(`${BASE}/admin/audit`, { headers: bearer(admin) })).status).toBe(200);
  });

  it('never puts a child name in the audit log', async () => {
    // An entry records that access happened, never the data it returned.
    const text = await (await fetch(`${BASE}/admin/audit`, { headers: bearer(admin) })).text();
    for (const name of ['Aarav', 'Krishnan', 'Divya', 'Ananya']) {
      expect(text).not.toContain(name);
    }
  });

  it('lists a pending retention job for the withdrawn participant', async () => {
    const body = (await (
      await fetch(`${BASE}/admin/retention`, { headers: bearer(admin) })
    ).json()) as { items: { participant_code: string; executed_at: string | null }[] };
    expect(body.items.some((job) => job.participant_code === 'MUL-0012')).toBe(true);
  });
});
