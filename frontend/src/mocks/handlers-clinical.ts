/**
 * Mock handlers for the P4 clinical endpoints.
 *
 * Split from `handlers.ts` because that file already covers the P3 and P5
 * surface and was becoming the kind of module nobody reads before editing.
 *
 * The state here is **mutable within a session**: submitting ratings changes
 * what the next read returns. A mock that discarded writes would let a broken
 * form reach review looking like it worked.
 */
import {
  CAPABILITY_FLAG_KEYS,
  DOMAIN_KEYS,
  TIMEPOINT_KEYS,
  UPLOADED_VIA_KEYS,
} from '@lumasense/shared';
import { http, HttpResponse, type HttpHandler } from 'msw';

import { PARTICIPANTS } from './fixtures/dataset';
import { currentUser } from './token-store';
import type { DomainKey, TimepointKey, UploadedVia } from '@lumasense/shared';
import type {
  DomainEvidenceInfo,
  DomainRatingEntry,
  FollowUpEntry,
  OverallLevelEntry,
  ParticipantRatings,
  RatingsAtTimepoint,
} from '@/lib/api/clinical-types';
import type { RecordingSession } from '@/lib/api/types';

const BASE = '*/api/v1';

const CLINICAL_ROLES = new Set(['slp', 'admin', 'researcher']);
const WRITE_ROLES = new Set(['slp', 'admin']);

// Identity comes from the shared token store, not from pattern-matching the
// header. The local version here recognised a caller by finding their user id
// anywhere inside the Authorization value, so a token `POST /auth/logout` had
// already revoked still opened every clinical route — signing out worked in one
// half of the mock API and did nothing in this half.

function unauthorised(): HttpResponse {
  return HttpResponse.json({ detail: 'not_authenticated' }, { status: 401 });
}

function forbidden(): HttpResponse {
  return HttpResponse.json({ detail: 'forbidden' }, { status: 403 });
}

// --- mutable session state ---------------------------------------------------

/** Ratings keyed `CODE|timepoint`. Seeded lazily from the fixture detail. */
const ratingStore = new Map<string, DomainRatingEntry[]>();
const overallStore = new Map<string, OverallLevelEntry>();
const completedFollowUps = new Set<string>();

function ratingsKey(code: string, timepoint: string): string {
  return `${code.toUpperCase()}|${timepoint}`;
}

function seededRatings(code: string, timepoint: TimepointKey): DomainRatingEntry[] {
  const key = ratingsKey(code, timepoint);
  const held = ratingStore.get(key);
  if (held !== undefined) return held;

  const detail = PARTICIPANTS.get(code.toUpperCase());
  const at = detail?.ratings.find((entry) => entry.timepoint === timepoint);
  const seeded: DomainRatingEntry[] = (at?.ratings ?? []).map((entry) => ({
    domain: entry.domain,
    rating: entry.rating,
    unrated_reason: null,
    source: entry.source,
    rated_by: entry.rated_by,
    rated_at: entry.rated_at,
    notes: null,
  }));
  ratingStore.set(key, seeded);
  return seeded;
}

/**
 * Per-domain evidence, derived from the participant's capability flags.
 *
 * Mirrors the server's rule rather than inventing one: a flag that masks
 * removes features, and a domain reduced below a third of its features is
 * reported as short of evidence rather than as masked. The two are different
 * clinical facts and the UI must be able to tell them apart.
 */
function evidenceFor(code: string): DomainEvidenceInfo[] {
  const detail = PARTICIPANTS.get(code.toUpperCase());
  const flags = detail?.baseline?.capability_flags;

  const responsible = CAPABILITY_FLAG_KEYS.filter((flag) => {
    if (flag === 'uses_aac' || flags === undefined) return false;
    const value = flags[flag as keyof typeof flags];
    return flag === 'upper_limb_restricted' ? value : !value;
  });

  // Feature counts are illustrative in mock mode; the shapes and the reasoning
  // are what the screens are reviewed against.
  return DOMAIN_KEYS.map((domain, index) => {
    const total = 12 + index * 3;
    const masked = responsible.length === 0 ? 0 : Math.min(total, 3 + responsible.length * 4);
    const available = total - masked;
    const coverage = total === 0 ? 0 : available / total;
    return {
      domain,
      total_features: total,
      available_features: available,
      coverage: Number(coverage.toFixed(4)),
      fully_masked: available === 0,
      sufficient_for_automatic_rating: available > 0 && coverage >= 1 / 3,
      would_be_unrated_as:
        available === 0 ? 'masked' : coverage < 1 / 3 ? 'insufficient_evidence' : null,
      masked_by: masked > 0 ? responsible : [],
    };
  });
}

function timepointView(code: string, timepoint: TimepointKey): RatingsAtTimepoint {
  const ratings = seededRatings(code, timepoint);
  const overall = overallStore.get(ratingsKey(code, timepoint));
  const detail = PARTICIPANTS.get(code.toUpperCase());
  const seededOverall = detail?.ratings.find((entry) => entry.timepoint === timepoint);
  return {
    timepoint,
    ratings,
    overall_level: overall?.level ?? seededOverall?.overall_level ?? null,
    overall_source: overall?.source ?? seededOverall?.overall_source ?? null,
    rated_at: ratings.find((entry) => entry.rated_at !== null)?.rated_at ?? null,
  };
}

// --- follow-ups --------------------------------------------------------------

function followUps(): FollowUpEntry[] {
  const today = new Date();
  return [...PARTICIPANTS.values()]
    .filter((detail) => detail.participant.status === 'active')
    .filter((detail) => detail.participant.followup_due !== null)
    .map((detail) => {
      const overdue = detail.participant.followup_overdue;
      const due = new Date(today);
      due.setDate(due.getDate() + (overdue ? -45 : 20));
      return {
        participant_code: detail.participant.participant_code,
        timepoint: detail.participant.followup_due ?? 'm6',
        due_on: due.toISOString().slice(0, 10),
        completed_at: null,
        overdue,
        days_until_due: overdue ? -45 : 20,
      };
    })
    .filter((entry) => !completedFollowUps.has(`${entry.participant_code}|${entry.timepoint}`))
    .sort((a, b) => a.due_on.localeCompare(b.due_on));
}

/** Videos an analysis chain has been requested for, and when. */
const analysisRequests = new Map<string, string>();

// --- sessions opened during this run -----------------------------------------

/**
 * Sessions `POST /participants/:code/sessions` has opened, keyed by code.
 *
 * A Map beside the other stores rather than a push into the fixture map, for
 * the reason the enrolment handler gives below: the seeded cohort has to read
 * the same on the tenth screenshot as on the first. But it does have to be read
 * back — an opened session that vanished from the next GET would leave the
 * recording flow with no session to reserve an upload against, and the screen
 * that just said "opened" would show nothing to record into.
 */
const openedSessions = new Map<string, RecordingSession[]>();

/**
 * Sessions opened during this run for one participant, newest first.
 *
 * Exported because the guardian's view of this same route lives in
 * `handlers-parent.ts`: a family has to see the session their clinician just
 * opened, and a second store over there would drift from this one.
 *
 * @param code - the participant code, in any case.
 * @returns The sessions, newest first. Empty when none has been opened.
 */
export function openedSessionsFor(code: string): readonly RecordingSession[] {
  return openedSessions.get(code.toUpperCase()) ?? [];
}

function isTimepointKey(value: unknown): value is TimepointKey {
  return typeof value === 'string' && (TIMEPOINT_KEYS as readonly string[]).includes(value);
}

function isUploadedVia(value: unknown): value is UploadedVia {
  return typeof value === 'string' && (UPLOADED_VIA_KEYS as readonly string[]).includes(value);
}

export const clinicalHandlers: readonly HttpHandler[] = [
  http.get(`${BASE}/participants/:code/sessions`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!CLINICAL_ROLES.has(user.role)) return forbidden();

    const code = String(params['code']).toUpperCase();
    const detail = PARTICIPANTS.get(code);
    if (detail === undefined) {
      return HttpResponse.json({ detail: 'participant_not_found' }, { status: 404 });
    }
    // Metadata only. Knowing five recordings exist and what state they are in
    // is not identifying; the media itself is behind its own guard.
    const seeded = detail.sessions.map((session) => ({
      id: session.id,
      participant_code: detail.participant.participant_code,
      timepoint: 'baseline',
      session_date: session.session_date,
      uploaded_via: session.uploaded_via,
      notes: session.notes,
      videos: session.videos,
    }));
    // Newest first, as `list_sessions` orders them, so a session opened today
    // heads the list a clinician reads it back from. The sort is stable, which
    // keeps a same-day session ahead of the seeded one it was opened beside.
    return HttpResponse.json(
      [...openedSessionsFor(code), ...seeded].sort((a, b) =>
        b.session_date.localeCompare(a.session_date),
      ),
    );
  }),

  /**
   * `create_session`: opening a session is a clinical act.
   *
   * A session carries a timepoint, which places the recording in the study, so
   * the route is `ClinicianDep` — a researcher is refused as firmly as a
   * parent, and the family's own app cannot start one for itself.
   */
  http.post(`${BASE}/participants/:code/sessions`, async ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!WRITE_ROLES.has(user.role)) return forbidden();

    // Body validation before the participant lookup, because FastAPI rejects a
    // malformed payload before the route function ever runs: a bad timepoint on
    // an unknown code is a 422, not a 404.
    const body = (await request.json()) as {
      timepoint?: unknown;
      session_date?: string | null;
      uploaded_via?: unknown;
      notes?: string | null;
    };
    if (!isTimepointKey(body.timepoint)) {
      return HttpResponse.json({ detail: 'timepoint_invalid' }, { status: 422 });
    }
    if (body.uploaded_via !== undefined && !isUploadedVia(body.uploaded_via)) {
      return HttpResponse.json({ detail: 'uploaded_via_invalid' }, { status: 422 });
    }

    const code = String(params['code']).toUpperCase();
    const detail = PARTICIPANTS.get(code);
    if (detail === undefined) {
      return HttpResponse.json({ detail: 'participant_not_found' }, { status: 404 });
    }
    if (detail.participant.status === 'withdrawn') {
      // A family that asked to stop must not have new footage collected from
      // them, and the refusal belongs here rather than at the upload: a session
      // opened against them is already a plan to record.
      return HttpResponse.json({ detail: 'participant_withdrawn' }, { status: 409 });
    }

    const opened: RecordingSession = {
      id: crypto.randomUUID(),
      participant_code: detail.participant.participant_code,
      timepoint: body.timepoint,
      // `create_session` falls back to today, and the column is a date.
      session_date: body.session_date ?? new Date().toISOString().slice(0, 10),
      // The schema's default, not the caller's silence: a mobile client that
      // omits the field is exactly what that default is for.
      uploaded_via: isUploadedVia(body.uploaded_via) ? body.uploaded_via : 'mobile',
      notes: body.notes ?? null,
      // Nothing has been recorded into it yet. The recording flow reserves
      // slots against the id below, one activity at a time.
      videos: [],
    };
    openedSessions.set(code, [opened, ...openedSessionsFor(code)]);
    return HttpResponse.json(opened, { status: 201 });
  }),

  http.get(`${BASE}/videos/:videoId/jobs`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!CLINICAL_ROLES.has(user.role)) return forbidden();

    const videoId = String(params['videoId']);
    const queued = analysisRequests.get(videoId);
    if (queued === undefined) return HttpResponse.json([]);

    // Ordered, because each stage needs the one before it and a clinician
    // reading the list is reading a sequence.
    return HttpResponse.json(
      ['qc', 'detect', 'profile', 'report_refresh'].map((stage, index) => ({
        id: `${videoId}-${stage}`,
        video_id: videoId,
        stage,
        status: 'queued',
        attempts: 0,
        queued_at: queued,
        started_at: null,
        finished_at: null,
        error: null,
        position: index,
      })),
    );
  }),

  http.post(`${BASE}/videos/:videoId/analyse`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!WRITE_ROLES.has(user.role)) return forbidden();

    const videoId = String(params['videoId']);
    if (analysisRequests.has(videoId)) {
      return HttpResponse.json({ detail: 'analysis_already_running' }, { status: 409 });
    }
    analysisRequests.set(videoId, new Date().toISOString());
    return HttpResponse.json(
      {
        video_id: videoId,
        correlation_id: `mock-chain-${videoId}`,
        stages: ['qc', 'detect', 'profile', 'report_refresh'],
        mode: 'mock',
      },
      { status: 202 },
    );
  }),

  http.get(`${BASE}/participants/:code/ratings`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!CLINICAL_ROLES.has(user.role)) return forbidden();

    const code = String(params['code']).toUpperCase();
    if (!PARTICIPANTS.has(code)) {
      return HttpResponse.json({ detail: 'participant_not_found' }, { status: 404 });
    }
    const body: ParticipantRatings = {
      participant_code: code,
      timepoints: TIMEPOINT_KEYS.map((timepoint) => timepointView(code, timepoint)),
      evidence: evidenceFor(code),
    };
    return HttpResponse.json(body);
  }),

  http.put(`${BASE}/participants/:code/ratings/:timepoint`, async ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!WRITE_ROLES.has(user.role)) return forbidden();

    const code = String(params['code']).toUpperCase();
    const timepoint = String(params['timepoint']) as TimepointKey;
    const body = (await request.json()) as {
      ratings: { domain: string; rating: number | null; unrated_reason: string | null }[];
    };

    const evidence = evidenceFor(code);
    for (const entry of body.ratings) {
      const item = evidence.find((candidate) => (candidate.domain as string) === entry.domain);
      if (entry.rating !== null && item?.fully_masked === true) {
        // The safeguard: not physically demonstrable means not scoreable, and
        // a zero least of all.
        return HttpResponse.json(
          { detail: 'domain_not_demonstrable', code: entry.domain },
          { status: 409 },
        );
      }
    }

    const now = new Date().toISOString();
    const merged = new Map(seededRatings(code, timepoint).map((entry) => [entry.domain, entry]));
    for (const entry of body.ratings) {
      merged.set(entry.domain as DomainKey, {
        domain: entry.domain as DomainKey,
        rating: entry.rating,
        unrated_reason: entry.unrated_reason as DomainRatingEntry['unrated_reason'],
        source: 'slp',
        rated_by: user.name,
        rated_at: now,
        notes: null,
      });
    }
    // Fixed domain order, always: a clinician comparing two participants must
    // not have to check which row is which.
    ratingStore.set(
      ratingsKey(code, timepoint),
      DOMAIN_KEYS.map((domain) => merged.get(domain)).filter(
        (entry): entry is DomainRatingEntry => entry !== undefined,
      ),
    );
    return HttpResponse.json(timepointView(code, timepoint));
  }),

  http.put(`${BASE}/participants/:code/overall-level/:timepoint`, async ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!WRITE_ROLES.has(user.role)) return forbidden();

    const body = (await request.json()) as { level: number; rationale: string | null };
    const entry: OverallLevelEntry = {
      level: body.level,
      source: 'slp',
      rated_by: user.name,
      rated_at: new Date().toISOString(),
      rationale: body.rationale,
    };
    overallStore.set(ratingsKey(String(params['code']), String(params['timepoint'])), entry);
    return HttpResponse.json(entry);
  }),

  http.get(`${BASE}/participants/:code/masking`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!CLINICAL_ROLES.has(user.role)) return forbidden();
    return HttpResponse.json(evidenceFor(String(params['code'])));
  }),

  http.get(`${BASE}/participants/:code/masking/explanation`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    // The same guard its sibling above carries. ratings.py:366 is ClinicalDep,
    // so a parent is 403 there; without this the mock handed a guardian another
    // family's masking prose, and the web tests would never have noticed.
    if (!CLINICAL_ROLES.has(user.role)) return forbidden();

    const detail = PARTICIPANTS.get(String(params['code']).toUpperCase());
    const flags = detail?.baseline?.capability_flags;
    const reasons: string[] = [];
    if (flags?.pointing_possible === false) reasons.push('Pointing is not physically possible');
    if (flags?.reaching_possible === false) reasons.push('Reaching is not physically possible');
    if (flags?.upper_limb_restricted === true) reasons.push('Upper-limb movement is restricted');
    if (flags?.vision_adequate === false) reasons.push('Vision is not adequate for visual tasks');
    if (flags?.hearing_adequate === false) {
      reasons.push('Hearing is not adequate for auditory tasks');
    }
    return HttpResponse.json({ reason: reasons.join(', ') });
  }),

  http.get(`${BASE}/follow-ups`, ({ request }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!CLINICAL_ROLES.has(user.role)) return forbidden();

    const url = new URL(request.url);
    const overdueOnly = url.searchParams.get('overdue_only') === 'true';
    const items = followUps().filter((entry) => !overdueOnly || entry.overdue);
    return HttpResponse.json({ items, total: items.length, page: 1, page_size: items.length });
  }),

  http.post(`${BASE}/participants/:code/follow-ups/:timepoint/complete`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!WRITE_ROLES.has(user.role)) return forbidden();

    const code = String(params['code']).toUpperCase();
    const timepoint = String(params['timepoint']) as TimepointKey;
    const key = `${code}|${timepoint}`;
    if (completedFollowUps.has(key)) {
      return HttpResponse.json({ detail: 'follow_up_already_complete' }, { status: 409 });
    }
    completedFollowUps.add(key);
    return HttpResponse.json({
      participant_code: code,
      timepoint,
      due_on: new Date().toISOString().slice(0, 10),
      completed_at: new Date().toISOString(),
      overdue: false,
      days_until_due: 0,
    });
  }),

  http.post(`${BASE}/participants`, async ({ request }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!WRITE_ROLES.has(user.role)) return forbidden();

    const body = (await request.json()) as { participant_code?: string };
    const code = (body.participant_code ?? '').toUpperCase();
    if (PARTICIPANTS.has(code)) {
      return HttpResponse.json({ detail: 'participant_code_taken' }, { status: 409 });
    }
    // Not added to the fixture map: the wizard's success path is what is under
    // review, and a mock that mutated the seeded cohort would make every later
    // screenshot depend on what someone typed earlier.
    return HttpResponse.json(
      { participant: { participant_code: code }, baseline: null, consent: null },
      { status: 201 },
    );
  }),

  http.post(`${BASE}/participants/:code/withdraw`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!WRITE_ROLES.has(user.role)) return forbidden();

    const detail = PARTICIPANTS.get(String(params['code']).toUpperCase());
    if (detail === undefined) {
      return HttpResponse.json({ detail: 'participant_not_found' }, { status: 404 });
    }
    if (detail.participant.status === 'withdrawn') {
      return HttpResponse.json({ detail: 'already_withdrawn' }, { status: 409 });
    }
    return HttpResponse.json({
      ...detail,
      participant: { ...detail.participant, status: 'withdrawn', consent_given: false },
    });
  }),
];

/** Reset mutable state between tests, so one test's writes cannot reach another. */
export function resetClinicalState(): void {
  ratingStore.clear();
  overallStore.clear();
  completedFollowUps.clear();
  analysisRequests.clear();
  // A session leaked into the next test would show up in its GET as a session
  // nobody opened, and the test that reads a participant's recordings would be
  // reading the previous test's writes.
  openedSessions.clear();
}
