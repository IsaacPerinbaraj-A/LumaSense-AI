/**
 * The API contract, as the web app sees it (build spec Section 5).
 *
 * Hand-written for now, deliberately. The build spec calls for an
 * OpenAPI-generated client, but the FastAPI service does not exist yet (P3–P5),
 * so there is no schema to generate from. These types are written to match
 * Section 5 exactly and are structured so `openapi-typescript` output can replace
 * this file wholesale without touching a single call site.
 *
 * Every clinical enum is imported from `@lumasense/shared` rather than restated,
 * so a rating outside 0–3 or an unknown status is a compile error here just as it
 * is a validation error in the API.
 */
import type {
  ActivityKey,
  CapabilityFlagKey,
  DomainKey,
  DomainRating,
  JobStage,
  JobStatus,
  NotificationType,
  OverallLevel,
  ParticipantGroupKey,
  ParticipantStatus,
  PredictionHorizon,
  QcDimensionKey,
  QcOutcome,
  RatingSource,
  Role,
  TimepointKey,
  UnratedReason,
  UploadedVia,
  VideoStatus,
} from '@lumasense/shared';

// --- auth --------------------------------------------------------------------

export interface LoginRequest {
  email: string;
  password: string;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: 'bearer';
  expires_in: number;
}

export interface CurrentUser {
  id: string;
  email: string;
  name: string;
  role: Role;
  active: boolean;
}

/**
 * A user changing their own password.
 *
 * The current password is part of the body even though the caller is already
 * authenticated, because the route requires it: without it an unattended
 * session on a shared clinical workstation would be enough to take the account
 * over permanently. A form that collects only the new password would be
 * rejected with 422 and the parent told nothing useful about why.
 *
 * The API enforces a length floor on `new_password` and no composition rules.
 * Neither is restated here — a constraint copied into two places is a
 * constraint that will disagree with itself.
 */
export interface PasswordChange {
  current_password: string;
  new_password: string;
}

// --- participants ------------------------------------------------------------

export interface ParticipantSummary {
  id: string;
  participant_code: string;
  group: ParticipantGroupKey;
  status: ParticipantStatus;
  dob_month_year: string;
  consent_given: boolean;
  baseline_complete: boolean;
  followup_due: TimepointKey | null;
  followup_overdue: boolean;
  last_session_at: string | null;
  videos_awaiting_qc: number;
  rerecord_requested: number;
}

export interface CapabilityFlags {
  pointing_possible: boolean;
  reaching_possible: boolean;
  upper_limb_restricted: boolean;
  vision_adequate: boolean;
  hearing_adequate: boolean;
  uses_aac: boolean;
}

export interface ClinicalBaseline {
  age_months: number;
  diagnosis_group: ParticipantGroupKey;
  developmental_level: string;
  motor_status: string;
  upper_limb_functional_status: string;
  hearing_status: string;
  vision_status: string;
  current_communication_mode: readonly string[];
  aac_use_access: string;
  capability_flags: CapabilityFlags;
  assessed_by: string | null;
  assessed_at: string | null;
}

export interface ConsentRecord {
  consent_version: string;
  given_by: string;
  given_at: string;
  withdrawn_at: string | null;
  withdrawal_reason: string | null;
}

export interface DomainRatingEntry {
  domain: DomainKey;
  rating: DomainRating;
  source: RatingSource;
  rated_by: string | null;
  rated_at: string | null;
}

export interface RatingsAtTimepoint {
  timepoint: TimepointKey;
  ratings: readonly DomainRatingEntry[];
  overall_level: OverallLevel | null;
  overall_source: RatingSource | null;
  rated_at: string | null;
}

export interface TimelineEvent {
  at: string;
  kind: string;
  summary: string;
  actor: string | null;
}

/** One call returns everything the workspace page needs (build spec Section 5). */
export interface ParticipantDetail {
  participant: ParticipantSummary;
  baseline: ClinicalBaseline | null;
  consent: ConsentRecord | null;
  ratings: readonly RatingsAtTimepoint[];
  sessions: readonly RecordingSession[];
  latest_profile: ProfileResult | null;
  predictions: readonly PredictionResult[];
  reports: readonly ReportSummary[];
  timeline: readonly TimelineEvent[];
}

// --- media -------------------------------------------------------------------

/**
 * What is needed to open a recording session.
 *
 * Only the timepoint is required, because only the timepoint is a clinical
 * decision: it places the recording in the study and cannot be inferred later
 * from the file. The rest the API fills in — the session date defaults to
 * today, the source to the mobile app — so a web caller that means "now, from
 * this browser" says so by sending `uploaded_via: 'web'` and nothing else.
 *
 * Every optional field is written `| undefined` because
 * `exactOptionalPropertyTypes` is on: a form that leaves the notes empty passes
 * `undefined`, which a bare `?:` would reject.
 */
export interface SessionCreate {
  timepoint: TimepointKey;
  session_date?: string | null | undefined;
  uploaded_via?: UploadedVia | undefined;
  notes?: string | null | undefined;
}

export interface RecordingSession {
  id: string;
  participant_code: string;
  timepoint: TimepointKey;
  session_date: string;
  uploaded_via: UploadedVia;
  notes: string | null;
  videos: readonly VideoSummary[];
}

export interface VideoSummary {
  id: string;
  session_id: string;
  activity: ActivityKey;
  status: VideoStatus;
  rerecord_requested: boolean;
  /** What to do differently, written by a clinician and read by a parent. */
  rerecord_reason: string | null;
  duration_s: number | null;
  resolution: string | null;
  fps: number | null;
  uploaded_at: string;
  qc_available: boolean;
}

export interface QcDimensionResult {
  dimension: QcDimensionKey;
  outcome: QcOutcome;
  measured_value: number | boolean | null;
  detail: string | null;
}

export interface QcResult {
  video_id: string;
  activity: ActivityKey;
  overall_pass: boolean;
  dimensions: readonly QcDimensionResult[];
  failure_reasons: readonly string[];
  parent_hints: readonly string[];
  analysed_at: string | null;
}

export interface AnalysisJob {
  id: string;
  video_id: string;
  stage: JobStage;
  status: JobStatus;
  queued_at: string;
  started_at: string | null;
  finished_at: string | null;
  error: string | null;
}

export interface PlaybackUrl {
  url: string;
  expires_at: string;
}

/**
 * Where to send one recording, and by which transport.
 *
 * `upload_mode` exists because the destination is not always the same kind of
 * thing. With a tusd sidecar the endpoint is an absolute, resumable tus URL; in
 * the single-machine deployment there is no sidecar and the API takes the bytes
 * itself at `/uploads/{id}/content`. The direct endpoint is relative to the API
 * base — no scheme and no `/api/v1` prefix — so the same string works behind
 * nginx, against the dev server and under MSW.
 */
export interface UploadTicket {
  video_id: string;
  activity: ActivityKey;
  upload_endpoint: string;
  upload_mode: 'tus' | 'direct';
  upload_metadata: Record<string, string>;
  expires_at: string;
}

// --- guardians ---------------------------------------------------------------

/**
 * One child, as their own guardian sees them.
 *
 * Deliberately thin. A parent may add footage of their own child and read the
 * progress of doing so; a rating, a profile, a prognosis and another family's
 * anything are all absent from this shape because they are absent from the
 * response. Anything richer belongs to `ParticipantDetail`, which a parent
 * cannot reach.
 *
 * A withdrawn child still appears, with `withdrawn` true and no open session,
 * so the family can see why recording has stopped rather than finding the child
 * missing.
 */
export interface LinkedChild {
  participant_code: string;
  relationship_to_child: string | null;
  has_open_session: boolean;
  open_session_id: string | null;
  open_session_timepoint: TimepointKey | null;
  /** Distinct activities in the open session that already have a video. */
  activities_recorded: number;
  /** How many activities a session has in total, from the catalogue. */
  activities_total: number;
  /** Re-record requests outstanding across every session for this child. */
  rerecord_requested: number;
  withdrawn: boolean;
}

// --- AI results --------------------------------------------------------------

export interface ExplanationFactor {
  feature_key: string;
  plain_language: string;
  direction: 'increases' | 'decreases';
  magnitude: number;
}

export interface DomainProfileResult {
  domain: DomainKey;
  rating: DomainRating | null;
  confidence: number | null;
  unrated_reason: UnratedReason | null;
  masked_by: readonly CapabilityFlagKey[];
  masked_feature_keys: readonly string[];
  explanation: readonly ExplanationFactor[];
}

export interface ProfileResult {
  participant_code: string;
  session_id: string | null;
  domains: readonly DomainProfileResult[];
  overall_level: OverallLevel | null;
  overall_confidence: number | null;
  overall_uncertainty_band: readonly [OverallLevel, OverallLevel] | null;
  capability_flags: CapabilityFlags;
  model_version: string;
  mode: 'mock' | 'real';
  /** Verbatim, from the clinical spec. Rendered exactly as received. */
  disclaimer: string;
  created_at: string;
}

export interface DomainImprovementProbability {
  domain: DomainKey;
  probability: number | null;
  lower: number | null;
  upper: number | null;
  masked_by: readonly CapabilityFlagKey[];
  at_ceiling: boolean;
}

export interface PredictionResult {
  participant_code: string;
  horizon: PredictionHorizon;
  p_improve_overall: number | null;
  overall_lower: number | null;
  overall_upper: number | null;
  domains: readonly DomainImprovementProbability[];
  model_version: string;
  mode: 'mock' | 'real';
  disclaimer: string;
  created_at: string;
}

// --- reports -----------------------------------------------------------------

export interface ReportSummary {
  id: string;
  participant_code: string;
  generated_by: string | null;
  locale: string;
  created_at: string;
  pdf_available: boolean;
}

// --- notifications -----------------------------------------------------------

export interface NotificationItem {
  id: string;
  type: NotificationType;
  payload: Record<string, string>;
  created_at: string;
  read_at: string | null;
}

// --- admin -------------------------------------------------------------------

export interface AuditLogEntry {
  id: string;
  user_email: string;
  action: string;
  entity_type: string;
  /** Nullable: a sign-in names a session, which has no subject id. */
  entity_id: string | null;
  ip: string | null;
  at: string;
}

export interface RetentionJob {
  id: string;
  participant_code: string;
  scheduled_purge_at: string;
  executed_at: string | null;
}

export interface DashboardSummary {
  participants_by_group: Record<ParticipantGroupKey, number>;
  active_participants: number;
  withdrawn_participants: number;
  followups_due: number;
  followups_overdue: number;
  videos_awaiting_qc: number;
  videos_processing: number;
  rerecord_requested: number;
  recent_reports: readonly ReportSummary[];
}

// --- errors ------------------------------------------------------------------

/** The error envelope every endpoint uses. */
export interface ApiErrorBody {
  detail: string;
  /** Nullable, not merely optional: the API omits it or sends null. */
  code?: string | null;
}

export interface Paginated<T> {
  items: readonly T[];
  total: number;
  page: number;
  page_size: number;
}
