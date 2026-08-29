/**
 * The P10 media, results and admin surface.
 *
 * The tests that earn their place here are the boundaries: who may watch a
 * recording, what a masked result is allowed to contain, and whether an
 * at-ceiling domain can be mistaken for a low probability.
 */
import { DOMAIN_KEYS } from '@lumasense/shared';
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from 'vitest';

import { advanceMockAnalysis } from './analysis-store';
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

describe('an analysis a clinician starts', () => {
  /** The stage of each job row, in the order the chain runs them. */
  async function stagesOf(
    videoId: string,
  ): Promise<{ stage: string; status: string; error: string | null }[]> {
    const response = await fetch(`${BASE}/videos/${videoId}/jobs`, { headers: bearer(slp) });
    expect(response.status).toBe(200);
    return (await response.json()) as { stage: string; status: string; error: string | null }[];
  }

  async function statusesOf(videoId: string): Promise<string[]> {
    return (await stagesOf(videoId)).map((job) => job.status);
  }

  async function analyse(videoId: string, token = slp): Promise<Response> {
    return fetch(`${BASE}/videos/${videoId}/analyse`, { method: 'POST', headers: bearer(token) });
  }

  /** The recording's row as the clinician's own session listing serves it. */
  async function videoRow(videoId: string): Promise<{ status: string; qc_available: boolean }> {
    const sessions = (await (
      await fetch(`${BASE}/participants/MUL-0001/sessions`, { headers: bearer(slp) })
    ).json()) as { videos: { id: string; status: string; qc_available: boolean }[] }[];
    const video = sessions.flatMap((s) => s.videos).find((candidate) => candidate.id === videoId);
    if (video === undefined) throw new Error('the recording must be listed');
    return video;
  }

  /**
   * Footage a family sends now: a slot reserved, then bytes.
   *
   * The case the whole chain exists for. A fixture recording arrives with a QC
   * result already seeded, so it can hide a screen that shows nothing; this one
   * has no result, no jobs and nothing to render until the analysis runs.
   */
  async function uploadedVideoId(): Promise<string> {
    const sessions = (await (
      await fetch(`${BASE}/participants/MUL-0001/sessions`, { headers: bearer(slp) })
    ).json()) as { id: string }[];
    const [session] = sessions;
    if (session === undefined) throw new Error('the demo data must contain a session');

    const ticket = (await (
      await fetch(`${BASE}/sessions/${session.id}/uploads?activity=a1&transport=direct`, {
        method: 'POST',
        headers: bearer(parent),
      })
    ).json()) as { video_id: string; upload_endpoint: string };

    const sent = await fetch(
      `${BASE}${ticket.upload_endpoint}?duration_s=42&width=1920&height=1080&fps=30`,
      {
        method: 'PUT',
        headers: { Authorization: `Bearer ${parent}`, 'Content-Type': 'video/webm' },
        body: 'mock footage',
      },
    );
    expect(sent.status).toBe(200);
    return ticket.video_id;
  }

  it('advances a freshly uploaded recording stage by stage, in order', async () => {
    const videoId = await uploadedVideoId();
    // Nothing yet: `list_jobs` returns an empty list for a recording nobody has
    // analysed, which is not the same answer as an unknown id.
    expect(await stagesOf(videoId)).toEqual([]);

    expect((await analyse(videoId)).status).toBe(202);
    // Every row queued the instant the 202 lands, because that is what
    // `request_analysis` wrote: the chain is dispatched from a background task
    // after the response, so "accepted, nothing running" is a real state and
    // the screen has to be able to render it.
    expect(await statusesOf(videoId)).toEqual(['queued', 'queued', 'queued', 'queued']);

    // Time, not a timer. The chain is derived from how long ago it was asked
    // for, so a test moves the request further into the past instead of sitting
    // through thirteen seconds of it.
    advanceMockAnalysis(2_000);
    expect(await statusesOf(videoId)).toEqual(['running', 'queued', 'queued', 'queued']);

    advanceMockAnalysis(3_000);
    expect(await statusesOf(videoId)).toEqual(['succeeded', 'running', 'queued', 'queued']);

    advanceMockAnalysis(3_000);
    expect(await statusesOf(videoId)).toEqual(['succeeded', 'succeeded', 'running', 'queued']);

    advanceMockAnalysis(6_000);
    // The order is the contract: each stage reads what the one before it wrote.
    expect(await stagesOf(videoId)).toEqual([
      expect.objectContaining({ stage: 'qc', status: 'succeeded' }),
      expect.objectContaining({ stage: 'detect', status: 'succeeded' }),
      expect.objectContaining({ stage: 'profile', status: 'succeeded' }),
      expect.objectContaining({ stage: 'report_refresh', status: 'succeeded' }),
    ]);
  });

  it('ends with a quality-control result a recording did not have', async () => {
    const videoId = await uploadedVideoId();
    const before = await fetch(`${BASE}/videos/${videoId}/qc`, { headers: bearer(slp) });
    // 409, not an invented pass: nothing has checked this footage yet, and
    // `get_qc` says so with `qc_not_available`.
    expect(before.status).toBe(409);
    expect((await before.json()) as { detail: string }).toEqual({ detail: 'qc_not_available' });

    await analyse(videoId);
    advanceMockAnalysis(20_000);

    const after = await fetch(`${BASE}/videos/${videoId}/qc`, { headers: bearer(slp) });
    expect(after.status).toBe(200);
    const result = (await after.json()) as {
      overall_pass: boolean;
      dimensions: { dimension: string; outcome: string }[];
      analysed_at: string;
    };
    expect(result.overall_pass).toBe(true);
    // Every declared dimension, the ones that did not apply included. A missing
    // dimension reads as "not checked", which looks identical to "checked and
    // fine" to a clinician deciding whether to ask a family to record again.
    expect(result.dimensions.length).toBeGreaterThan(10);
    expect(result.dimensions.some((d) => d.outcome === 'not_applicable')).toBe(true);
    // Dated when the stage finished, not from the seeded fixture a month back.
    expect(Date.now() - new Date(result.analysed_at).getTime()).toBeLessThan(60_000);
  });

  it('shows the recording processing, then processed', async () => {
    const videoId = await uploadedVideoId();
    expect(await videoRow(videoId)).toMatchObject({ status: 'qc_pending', qc_available: false });

    await analyse(videoId);
    expect(await videoRow(videoId)).toMatchObject({ status: 'processing' });

    // Still processing once quality control has passed: `qc.py` is explicit
    // that marking it processed there would tell a clinician the recording is
    // done when no features exist. `detect.py` is what sets `processed`.
    advanceMockAnalysis(5_000);
    expect(await videoRow(videoId)).toMatchObject({ status: 'processing', qc_available: true });

    advanceMockAnalysis(3_000);
    expect(await videoRow(videoId)).toMatchObject({ status: 'processed', qc_available: true });
  });

  it('leaves a refused recording refused, and its later stages un-run', async () => {
    // MUL-0003's second activity failed quality control and the clinic has
    // asked for it again. Re-analysing it must not quietly clear that: a chain
    // that reported success would contradict the re-record request the family
    // can still see.
    const videoId = 'MUL-0003-a2';
    expect((await analyse(videoId)).status).toBe(202);
    advanceMockAnalysis(20_000);

    expect(await stagesOf(videoId)).toEqual([
      // Quality control succeeded: it ran and reached a verdict. A failing
      // verdict is a completed stage, not a failed one.
      expect.objectContaining({ stage: 'qc', status: 'succeeded', error: null }),
      expect.objectContaining({ stage: 'detect', status: 'cancelled' }),
      expect.objectContaining({ stage: 'profile', status: 'cancelled' }),
      expect.objectContaining({ stage: 'report_refresh', status: 'cancelled' }),
    ]);
    const [, detect] = await stagesOf(videoId);
    // A row that said only "cancelled" leaves the reader guessing which of
    // several reasons applied.
    expect(detect?.error).toBe('quality_control_failed');

    const qc = (await (
      await fetch(`${BASE}/videos/${videoId}/qc`, { headers: bearer(slp) })
    ).json()) as { overall_pass: boolean };
    expect(qc.overall_pass).toBe(false);
  });

  it('accepts a second analysis once the first chain is over', async () => {
    const videoId = await uploadedVideoId();
    expect((await analyse(videoId)).status).toBe(202);
    // `request_analysis` counts jobs that are queued or running, and refuses
    // only on those.
    expect((await analyse(videoId)).status).toBe(409);

    advanceMockAnalysis(20_000);
    // Re-recording and re-analysing is the loop the clinic works in; a mock
    // that remembered only that analysis had once been asked for would refuse
    // a clinician what the service accepts.
    expect((await analyse(videoId)).status).toBe(202);
    expect(await statusesOf(videoId)).toEqual(['queued', 'queued', 'queued', 'queued']);
  });

  it('answers 404 for an id that names no recording', async () => {
    // `_load_video`, on both routes: the same answer for an unknown id and for
    // one that is not an id at all, so probing teaches a caller nothing.
    const missing = await analyse('not-a-video');
    expect(missing.status).toBe(404);
    expect((await missing.json()) as { detail: string }).toEqual({ detail: 'video_not_found' });

    const jobs = await fetch(`${BASE}/videos/not-a-video/jobs`, { headers: bearer(slp) });
    expect(jobs.status).toBe(404);
  });

  it('refuses a researcher the ability to start one', async () => {
    // `ClinicianDep`, unchanged by any of the above: reading the chain is a
    // clinical read, starting one is a clinical write.
    const videoId = await uploadedVideoId();
    expect((await analyse(videoId, researcher)).status).toBe(403);
    expect(
      (await fetch(`${BASE}/videos/${videoId}/jobs`, { headers: bearer(parent) })).status,
    ).toBe(403);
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
