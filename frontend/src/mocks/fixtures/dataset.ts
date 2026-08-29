/**
 * The demo dataset MSW serves (build spec 1.4).
 *
 * Deliberately covers **every** state the UI has to render, not just the happy
 * path: a QC failure with a re-record pending, a session still processing, a
 * withdrawn participant, a low-confidence prognosis, a child whose profile is
 * partly masked, and a participant with nothing recorded at all.
 *
 * Twelve participants across G1–G3, matching the seed script P2 will produce, so
 * the UI reviewed here looks like the UI reviewed against a real database.
 *
 * Everything is derived from a fixed seed. Reviewing a screenshot is only useful
 * if the screen looks the same tomorrow.
 */
import {
  ACTIVITIES,
  ACTIVITY_KEYS,
  DISCLAIMER,
  DOMAIN_KEYS,
  QC_DIMENSIONS,
  type ActivityKey,
  type DomainKey,
  type ParticipantGroupKey,
  type QcDimensionKey,
} from '@lumasense/shared';

import type {
  AuditLogEntry,
  ClinicalBaseline,
  ConsentRecord,
  CurrentUser,
  NotificationItem,
  ParticipantDetail,
  ParticipantSummary,
  PredictionResult,
  ProfileResult,
  QcResult,
  RatingsAtTimepoint,
  RecordingSession,
  ReportSummary,
  RetentionJob,
  TimelineEvent,
  VideoSummary,
} from '@/lib/api/types';

/** A tiny deterministic generator, so the demo data never shifts between runs. */
function makeRng(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state * 1_664_525 + 1_013_904_223) >>> 0;
    return state / 0x1_0000_0000;
  };
}

const rng = makeRng(20_260_824);

function pick<T>(items: readonly T[]): T {
  return items[Math.min(Math.floor(rng() * items.length), items.length - 1)] as T;
}

function isoDaysAgo(days: number): string {
  const base = Date.UTC(2026, 7, 24, 9, 0, 0);
  return new Date(base - days * 86_400_000).toISOString();
}

// --- users -------------------------------------------------------------------

export const USERS: readonly (CurrentUser & { password: string })[] = [
  {
    id: 'usr-slp-1',
    email: 'slp1@niepmd.example',
    name: 'Dr. Anitha Raman',
    role: 'slp',
    active: true,
    password: 'demo',
  },
  {
    id: 'usr-slp-2',
    email: 'slp2@niepmd.example',
    name: 'Dr. Karthik Subramanian',
    role: 'slp',
    active: true,
    password: 'demo',
  },
  {
    id: 'usr-researcher',
    email: 'researcher@niepmd.example',
    name: 'Meera Krishnan',
    role: 'researcher',
    active: true,
    password: 'demo',
  },
  {
    id: 'usr-admin',
    email: 'admin@niepmd.example',
    name: 'System Administrator',
    role: 'admin',
    active: true,
    password: 'demo',
  },
  {
    id: 'usr-parent-1',
    email: 'parent1@example.com',
    name: 'Parent of MUL-0001',
    role: 'parent',
    active: true,
    password: 'demo',
  },
  {
    id: 'usr-parent-2',
    email: 'parent2@example.com',
    name: 'Parent of MUL-0002',
    role: 'parent',
    active: true,
    password: 'demo',
  },
  {
    id: 'usr-inactive',
    email: 'former.staff@niepmd.example',
    name: 'Former Staff Member',
    role: 'slp',
    active: false,
    password: 'demo',
  },
];

// --- participants ------------------------------------------------------------

/**
 * The twelve demo participants.
 *
 * The `scenario` on each is what makes this dataset worth reviewing against:
 * each one puts a different state on screen.
 */
interface ParticipantSeed {
  code: string;
  group: ParticipantGroupKey;
  scenario:
    | 'complete'
    | 'qc_failed'
    | 'processing'
    | 'masked_motor'
    | 'masked_vision'
    | 'no_recordings'
    | 'withdrawn'
    | 'followup_due'
    | 'followup_overdue'
    | 'low_confidence'
    | 'baseline_only'
    | 'partial_session';
}

const SEEDS: readonly ParticipantSeed[] = [
  { code: 'MUL-0001', group: 'g1', scenario: 'complete' },
  { code: 'MUL-0002', group: 'g1', scenario: 'masked_motor' },
  { code: 'MUL-0003', group: 'g1', scenario: 'qc_failed' },
  { code: 'MUL-0004', group: 'g2', scenario: 'complete' },
  { code: 'MUL-0005', group: 'g2', scenario: 'processing' },
  { code: 'MUL-0006', group: 'g2', scenario: 'followup_due' },
  { code: 'MUL-0007', group: 'g2', scenario: 'low_confidence' },
  { code: 'MUL-0008', group: 'g3', scenario: 'complete' },
  { code: 'MUL-0009', group: 'g3', scenario: 'masked_vision' },
  { code: 'MUL-0010', group: 'g3', scenario: 'followup_overdue' },
  { code: 'MUL-0011', group: 'g3', scenario: 'baseline_only' },
  { code: 'MUL-0012', group: 'g1', scenario: 'withdrawn' },
];

function capabilityFlags(scenario: ParticipantSeed['scenario']) {
  return {
    pointing_possible: scenario !== 'masked_motor',
    reaching_possible: scenario !== 'masked_motor',
    upper_limb_restricted: scenario === 'masked_motor',
    vision_adequate: scenario !== 'masked_vision',
    hearing_adequate: true,
    uses_aac: scenario === 'complete',
  };
}

function baselineFor(seed: ParticipantSeed): ClinicalBaseline | null {
  if (seed.scenario === 'no_recordings') return null;
  const flags = capabilityFlags(seed.scenario);
  return {
    age_months: 36 + Math.floor(rng() * 60),
    diagnosis_group: seed.group,
    developmental_level: pick(['mild', 'moderate', 'severe']),
    motor_status: flags.upper_limb_restricted ? 'dependent' : 'independent',
    upper_limb_functional_status: flags.upper_limb_restricted
      ? 'no_functional_use'
      : 'functional_both_hands',
    hearing_status: 'adequate',
    vision_status: flags.vision_adequate ? 'adequate' : 'profound_loss',
    current_communication_mode: flags.upper_limb_restricted
      ? ['eye_gaze', 'vocalization']
      : ['eye_gaze', 'reaching', 'vocalization'],
    aac_use_access: flags.uses_aac ? 'in_active_use' : 'none',
    capability_flags: flags,
    assessed_by: 'Dr. Anitha Raman',
    assessed_at: isoDaysAgo(120),
  };
}

function ratingsFor(seed: ParticipantSeed): readonly RatingsAtTimepoint[] {
  if (seed.scenario === 'no_recordings') return [];

  const base = 1 + Math.floor(rng() * 2);
  const baseline: RatingsAtTimepoint = {
    timepoint: 'baseline',
    ratings: DOMAIN_KEYS.map((domain, index) => ({
      domain,
      rating: Math.min(3, Math.max(0, base + ((index + Math.floor(rng() * 3)) % 3) - 1)) as
        0 | 1 | 2 | 3,
      source: 'slp' as const,
      rated_by: 'Dr. Anitha Raman',
      rated_at: isoDaysAgo(120),
    })),
    overall_level: Math.min(5, Math.max(1, base + 1)) as 1 | 2 | 3 | 4 | 5,
    overall_source: 'slp',
    rated_at: isoDaysAgo(120),
  };

  // Only the follow-up scenarios have an m6 entered; the rest are still due.
  if (seed.scenario === 'followup_overdue' || seed.scenario === 'complete') {
    const m6: RatingsAtTimepoint = {
      timepoint: 'm6',
      ratings: baseline.ratings.map((entry) => ({
        ...entry,
        rating: Math.min(3, entry.rating + (rng() > 0.5 ? 1 : 0)) as 0 | 1 | 2 | 3,
        rated_at: isoDaysAgo(20),
      })),
      overall_level: baseline.overall_level,
      overall_source: 'slp',
      rated_at: isoDaysAgo(20),
    };
    return [baseline, m6];
  }
  return [baseline];
}

function videosFor(seed: ParticipantSeed, sessionId: string): readonly VideoSummary[] {
  if (seed.scenario === 'no_recordings' || seed.scenario === 'baseline_only') return [];

  const activities: readonly ActivityKey[] =
    seed.scenario === 'partial_session' ? ACTIVITY_KEYS.slice(0, 3) : ACTIVITY_KEYS;

  return activities.map((activity, index) => {
    let status: VideoSummary['status'] = 'processed';
    let rerecord = false;

    if (seed.scenario === 'qc_failed' && index === 1) {
      status = 'qc_failed';
      rerecord = true;
    } else if (seed.scenario === 'processing' && index >= 3) {
      status = index === 3 ? 'processing' : 'qc_pending';
    }

    const info = ACTIVITIES[activity];
    return {
      id: `${seed.code}-${activity}`,
      session_id: sessionId,
      activity,
      status,
      rerecord_requested: rerecord,
      // The sentence a parent reads about what to do differently. Seeded only
      // where a re-record was actually asked for: a reason attached to a video
      // nobody asked about would render as guidance for a recording that was
      // fine.
      rerecord_reason: rerecord ? 'The room was too dark to see your child clearly.' : null,
      duration_s: info.targetDurationS + Math.floor(rng() * 20) - 10,
      resolution: '1920x1080',
      fps: 30,
      uploaded_at: isoDaysAgo(30 - index),
      // Every video in the demo set has reached at least QC, so a QC result
      // always exists to open in the drawer.
      qc_available: true,
    };
  });
}

function sessionsFor(seed: ParticipantSeed): readonly RecordingSession[] {
  if (seed.scenario === 'no_recordings' || seed.scenario === 'baseline_only') return [];
  const sessionId = `${seed.code}-s1`;
  return [
    {
      id: sessionId,
      participant_code: seed.code,
      timepoint: 'baseline',
      session_date: isoDaysAgo(30),
      uploaded_via: 'mobile',
      notes: null,
      videos: videosFor(seed, sessionId),
    },
  ];
}

function profileFor(seed: ParticipantSeed): ProfileResult | null {
  if (
    seed.scenario === 'no_recordings' ||
    seed.scenario === 'baseline_only' ||
    seed.scenario === 'processing'
  ) {
    return null;
  }

  const flags = capabilityFlags(seed.scenario);
  const lowConfidence = seed.scenario === 'low_confidence';

  const domains = DOMAIN_KEYS.map((domain, index) => {
    const motorMasked =
      flags.upper_limb_restricted && (domain === 'requesting' || domain === 'imitation');
    const visionMasked = !flags.vision_adequate && domain === 'rja';

    if (motorMasked || visionMasked) {
      return {
        domain,
        rating: null,
        confidence: null,
        unrated_reason: 'masked' as const,
        masked_by: motorMasked
          ? (['pointing_possible', 'upper_limb_restricted'] as const)
          : (['vision_adequate'] as const),
        masked_feature_keys: motorMasked
          ? ['a3.point.count', 'a3.reach.count']
          : ['a2b.gaze_shift.count'],
        explanation: [],
      };
    }

    // The QC-failed participant lost the activity that feeds sharing, so that
    // domain is unrated for want of evidence rather than for masking.
    if (seed.scenario === 'qc_failed' && domain === 'sharing') {
      return {
        domain,
        rating: null,
        confidence: null,
        unrated_reason: 'insufficient_evidence' as const,
        masked_by: [] as const,
        masked_feature_keys: [],
        explanation: [],
      };
    }

    const rating = Math.min(3, Math.max(0, 1 + ((index + 1) % 3))) as 0 | 1 | 2 | 3;
    return {
      domain,
      rating,
      confidence: lowConfidence ? 0.33 + rng() * 0.1 : 0.68 + rng() * 0.2,
      unrated_reason: null,
      masked_by: [] as const,
      masked_feature_keys: [],
      explanation: [
        {
          feature_key: 'a3.vocalization.count',
          plain_language: 'The model weighed number of vocalizations (7) toward a higher rating.',
          direction: 'increases' as const,
          magnitude: 1,
        },
        {
          feature_key: 'a3.request.latency_first_s',
          plain_language:
            'The model weighed latency of the first communicative request of any modality (12.4 s) toward a lower rating.',
          direction: 'decreases' as const,
          magnitude: 0.62,
        },
      ],
    };
  });

  return {
    participant_code: seed.code,
    session_id: `${seed.code}-s1`,
    domains,
    overall_level: lowConfidence ? 2 : 3,
    overall_confidence: lowConfidence ? 0.36 : 0.74,
    overall_uncertainty_band: lowConfidence ? [1, 3] : [3, 3],
    capability_flags: flags,
    model_version: 'profile-demo-1',
    mode: 'mock',
    disclaimer: DISCLAIMER,
    created_at: isoDaysAgo(28),
  };
}

function predictionsFor(seed: ParticipantSeed): readonly PredictionResult[] {
  const profile = profileFor(seed);
  if (profile === null) return [];

  const lowConfidence = seed.scenario === 'low_confidence';
  const flags = capabilityFlags(seed.scenario);

  return (['m6', 'm12'] as const).map((horizon) => ({
    participant_code: seed.code,
    horizon,
    p_improve_overall: lowConfidence ? 0.31 : horizon === 'm6' ? 0.18 : 0.42,
    overall_lower: lowConfidence ? 0.09 : horizon === 'm6' ? 0.06 : 0.24,
    overall_upper: lowConfidence ? 0.58 : horizon === 'm6' ? 0.34 : 0.61,
    domains: DOMAIN_KEYS.map((domain) => {
      const masked =
        (flags.upper_limb_restricted && (domain === 'requesting' || domain === 'imitation')) ||
        (!flags.vision_adequate && domain === 'rja');
      if (masked) {
        return {
          domain,
          probability: null,
          lower: null,
          upper: null,
          masked_by: flags.upper_limb_restricted
            ? (['upper_limb_restricted'] as const)
            : (['vision_adequate'] as const),
          at_ceiling: false,
        };
      }
      // Already at the top of the scale: improvement is not a meaningful
      // question, which is neither masked nor a low probability. Without a
      // participant in this state the distinction never renders on screen.
      const established = profile.domains.find((entry) => entry.domain === domain)?.rating === 3;
      if (established) {
        return {
          domain,
          probability: null,
          lower: null,
          upper: null,
          masked_by: [] as const,
          at_ceiling: true,
        };
      }

      const probability = 0.15 + rng() * 0.4;
      return {
        domain,
        probability,
        lower: Math.max(0, probability - 0.16),
        upper: Math.min(1, probability + 0.16),
        masked_by: [] as const,
        at_ceiling: false,
      };
    }),
    model_version: 'predict-demo-1',
    mode: 'mock' as const,
    disclaimer: DISCLAIMER,
    created_at: isoDaysAgo(28),
  }));
}

function reportsFor(seed: ParticipantSeed): readonly ReportSummary[] {
  if (seed.scenario !== 'complete' && seed.scenario !== 'followup_overdue') return [];
  return [
    {
      id: `${seed.code}-r1`,
      participant_code: seed.code,
      generated_by: 'Dr. Anitha Raman',
      locale: 'en',
      created_at: isoDaysAgo(25),
      pdf_available: true,
    },
  ];
}

function summaryFor(seed: ParticipantSeed): ParticipantSummary {
  const sessions = sessionsFor(seed);
  const videos = sessions.flatMap((session) => session.videos);
  return {
    id: seed.code.toLowerCase(),
    participant_code: seed.code,
    group: seed.group,
    status: seed.scenario === 'withdrawn' ? 'withdrawn' : 'active',
    dob_month_year: `20${String(18 + Math.floor(rng() * 4))}-0${String(1 + Math.floor(rng() * 9))}`,
    consent_given: seed.scenario !== 'withdrawn',
    baseline_complete: seed.scenario !== 'no_recordings',
    followup_due:
      seed.scenario === 'followup_due' || seed.scenario === 'followup_overdue' ? 'm6' : null,
    followup_overdue: seed.scenario === 'followup_overdue',
    last_session_at: sessions[0]?.session_date ?? null,
    videos_awaiting_qc: videos.filter((v) => v.status === 'qc_pending').length,
    rerecord_requested: videos.filter((v) => v.rerecord_requested).length,
  };
}

function timelineFor(seed: ParticipantSeed): readonly TimelineEvent[] {
  const events: TimelineEvent[] = [
    { at: isoDaysAgo(125), kind: 'consent_give', summary: 'Consent given', actor: 'Guardian' },
    {
      at: isoDaysAgo(120),
      kind: 'baseline_create',
      summary: 'Clinical baseline recorded',
      actor: 'Dr. Anitha Raman',
    },
  ];
  if (seed.scenario !== 'baseline_only' && seed.scenario !== 'no_recordings') {
    events.push({
      at: isoDaysAgo(30),
      kind: 'upload_received',
      summary: 'Recording session uploaded',
      actor: 'Parent',
    });
  }
  if (seed.scenario === 'qc_failed') {
    events.push({
      at: isoDaysAgo(29),
      kind: 'rerecord_request',
      summary: 'Re-record requested after quality control',
      actor: 'System',
    });
  }
  if (seed.scenario === 'withdrawn') {
    events.push({
      at: isoDaysAgo(10),
      kind: 'participant_withdraw',
      summary: 'Participant withdrawn; retention job scheduled',
      actor: 'System Administrator',
    });
  }
  return events.sort((a, b) => b.at.localeCompare(a.at));
}

function consentFor(seed: ParticipantSeed): ConsentRecord | null {
  if (seed.scenario === 'no_recordings') return null;
  return {
    consent_version: '2026-01-v1',
    given_by: 'Guardian',
    given_at: isoDaysAgo(125),
    withdrawn_at: seed.scenario === 'withdrawn' ? isoDaysAgo(10) : null,
    withdrawal_reason: seed.scenario === 'withdrawn' ? 'Family relocated' : null,
  };
}

/** Every participant, keyed by code. */
export const PARTICIPANTS: ReadonlyMap<string, ParticipantDetail> = new Map(
  SEEDS.map((seed) => [
    seed.code,
    {
      participant: summaryFor(seed),
      baseline: baselineFor(seed),
      consent: consentFor(seed),
      ratings: ratingsFor(seed),
      sessions: sessionsFor(seed),
      latest_profile: profileFor(seed),
      predictions: predictionsFor(seed),
      reports: reportsFor(seed),
      timeline: timelineFor(seed),
    } satisfies ParticipantDetail,
  ]),
);

export const PARTICIPANT_LIST: readonly ParticipantSummary[] = [...PARTICIPANTS.values()].map(
  (detail) => detail.participant,
);

// --- guardians ---------------------------------------------------------------

/** One row of `participant_guardians`: which account may record for which child. */
export interface GuardianLink {
  user_id: string;
  participant_code: string;
  /** Nullable in the API, and left null here for one link on purpose. */
  relationship_to_child: string | null;
}

/**
 * Who is guardian of whom.
 *
 * **Two families, not one.** A single-parent fixture makes every cross-family
 * test vacuous: a handler that forgot to scope by guardian would pass, because
 * there would be nothing else to reach. `parent1` and `parent2` have no child in
 * common, so "another family's child is a 404" is a claim the suite can actually
 * falsify. The split follows the seed script and the API tests, where `parent1`
 * is guardian of MUL-0001 and **not** of MUL-0002.
 *
 * `parent1`'s three children are the three states the child list has to render,
 * one each: nothing outstanding, an activity the clinic has asked for again, and
 * a child withdrawn from the study who must stay visible so the family can see
 * why recording has stopped.
 */
export const GUARDIAN_LINKS: readonly GuardianLink[] = [
  // Five of five recorded and no re-record outstanding: no open session.
  { user_id: 'usr-parent-1', participant_code: 'MUL-0001', relationship_to_child: 'mother' },
  // One activity failed quality control and was asked for again, which is what
  // holds this session open. Nothing in the API ever clears that flag.
  { user_id: 'usr-parent-1', participant_code: 'MUL-0003', relationship_to_child: 'mother' },
  // Withdrawn: listed, never invited to record.
  { user_id: 'usr-parent-1', participant_code: 'MUL-0012', relationship_to_child: 'mother' },
  // A different family entirely. The relationship is null because the column is
  // nullable and a screen that assumed a value would render a dangling label.
  { user_id: 'usr-parent-2', participant_code: 'MUL-0002', relationship_to_child: null },
];

// --- QC ----------------------------------------------------------------------

const BLOCKING_FAILURES: readonly QcDimensionKey[] = ['lighting', 'face_visible'];

/** A complete QC result for one video: every declared dimension, always. */
export function qcResultFor(videoId: string, activity: ActivityKey, failed: boolean): QcResult {
  const info = ACTIVITIES[activity];
  const dimensions = Object.values(QC_DIMENSIONS).map((dimension) => {
    if (dimension.key === 'hands_visible' && !info.handsVisibleRequired) {
      return {
        dimension: dimension.key,
        outcome: 'not_applicable' as const,
        measured_value: null,
        detail: null,
      };
    }
    const isFailing = failed && BLOCKING_FAILURES.includes(dimension.key);
    return {
      dimension: dimension.key,
      outcome: isFailing ? ('fail' as const) : ('pass' as const),
      measured_value: isFailing ? 0.14 : 0.86,
      detail: isFailing ? dimension.failureReason : null,
    };
  });

  return {
    video_id: videoId,
    activity,
    overall_pass: !failed,
    dimensions,
    failure_reasons: failed
      ? dimensions
          .filter((d) => d.outcome === 'fail')
          .map((d) => d.detail)
          .filter((detail): detail is string => detail !== null)
      : [],
    // QC_DIMENSIONS is keyed by QcDimensionKey, so every lookup resolves.
    parent_hints: failed ? BLOCKING_FAILURES.map((key) => QC_DIMENSIONS[key].parentHint) : [],
    analysed_at: isoDaysAgo(29),
  };
}

// --- notifications, audit, retention -----------------------------------------

/**
 * A notification row, with the column the served shape does not carry.
 *
 * `Notification.user_id` exists on the table and is what `/notifications`
 * filters on; `NotificationItem` is what the caller is handed, and it names no
 * user because a caller only ever receives their own. A fixture without an
 * owner can only be served unscoped, which is how the mock came to show one
 * family another family's participant codes.
 */
export interface MockNotification extends NotificationItem {
  user_id: string;
}

/**
 * Who is told what.
 *
 * A notification names a participant, so the owner is the whole of the access
 * rule — there is no role that makes one safe to show. The rows are split
 * across four accounts on purpose: a guardian, two clinicians, and nobody
 * holding the whole set. `slp1` reaching `slp2`'s follow-up would be as much a
 * disclosure as a parent reaching either.
 *
 * A guardian is told only what a guardian is asked to act on — here, an
 * activity the clinic wants recorded again. A report is discussed with a
 * clinician rather than announced by a bell, so `report_ready` belongs to the
 * clinician who asked for it, even for a child this guardian is linked to.
 */
export const NOTIFICATIONS: readonly MockNotification[] = [
  {
    id: 'ntf-1',
    user_id: 'usr-parent-1',
    type: 'rerecord',
    payload: { participant_code: 'MUL-0003', activity: 'a2' },
    created_at: isoDaysAgo(29),
    read_at: null,
  },
  {
    id: 'ntf-2',
    user_id: 'usr-slp-1',
    type: 'followup_due',
    payload: { participant_code: 'MUL-0006', timepoint: 'm6' },
    created_at: isoDaysAgo(3),
    read_at: null,
  },
  {
    id: 'ntf-3',
    user_id: 'usr-slp-2',
    type: 'followup_due',
    payload: { participant_code: 'MUL-0010', timepoint: 'm6' },
    created_at: isoDaysAgo(40),
    read_at: null,
  },
  {
    id: 'ntf-4',
    user_id: 'usr-slp-1',
    type: 'report_ready',
    payload: { participant_code: 'MUL-0001' },
    created_at: isoDaysAgo(25),
    read_at: isoDaysAgo(24),
  },
  {
    id: 'ntf-5',
    user_id: 'usr-slp-1',
    type: 'upload_received',
    payload: { participant_code: 'MUL-0005' },
    created_at: isoDaysAgo(2),
    read_at: null,
  },
];

export const AUDIT_LOG: readonly AuditLogEntry[] = [
  {
    id: 'aud-1',
    user_email: 'admin@niepmd.example',
    action: 'identity_read',
    entity_type: 'participant',
    entity_id: 'MUL-0001',
    ip: '10.0.0.14',
    at: isoDaysAgo(1),
  },
  {
    id: 'aud-2',
    user_email: 'slp1@niepmd.example',
    action: 'video_view',
    entity_type: 'video',
    entity_id: 'MUL-0001-a3',
    ip: '10.0.0.22',
    at: isoDaysAgo(2),
  },
  {
    id: 'aud-3',
    user_email: 'slp1@niepmd.example',
    action: 'report_generate',
    entity_type: 'report',
    entity_id: 'MUL-0001-r1',
    ip: '10.0.0.22',
    at: isoDaysAgo(25),
  },
  {
    id: 'aud-4',
    user_email: 'admin@niepmd.example',
    action: 'participant_withdraw',
    entity_type: 'participant',
    entity_id: 'MUL-0012',
    ip: '10.0.0.14',
    at: isoDaysAgo(10),
  },
  {
    id: 'aud-5',
    user_email: 'slp2@niepmd.example',
    action: 'login',
    entity_type: 'user',
    entity_id: 'usr-slp-2',
    ip: '10.0.0.31',
    at: isoDaysAgo(0),
  },
];

export const RETENTION_JOBS: readonly RetentionJob[] = [
  {
    id: 'ret-1',
    participant_code: 'MUL-0012',
    scheduled_purge_at: isoDaysAgo(-80),
    executed_at: null,
  },
];

/** Domain keys re-exported so handlers do not import the shared package twice. */
export const DEMO_DOMAINS: readonly DomainKey[] = DOMAIN_KEYS;
