// ---------------------------------------------------------------------------
// GENERATED FILE - DO NOT EDIT.
//
// Source of truth : shared/spec/*.json
// Generator       : shared/codegen/emit_typescript.py
// Spec digest     : 804ea9d5fdd4dff4
//
// Regenerate with : python shared/codegen/generate.py
// Verify in CI    : python shared/codegen/generate.py --check
// ---------------------------------------------------------------------------

// --- system metadata -------------------------------------------------------

export const PRODUCT_NAME = 'LumaSense AI';
export const PROTOCOL_SYSTEM_NAME = 'MULCOM-AI';
export const INSTITUTION = 'NIEPMD - National Institute for Empowerment of Persons with Multiple Disabilities, Chennai, India';
export const SPEC_VERSION = '1.0.0';
export const FEATURE_SCHEMA_VERSION = 'v1';
export const REPORT_TITLE = 'LumaSense AI Communication Report';
export const PARTICIPANT_CODE_PREFIX_DEFAULT = 'MUL';
export const PARTICIPANT_CODE_PATTERN = '^[A-Z]{2,5}-[0-9]{4,6}$';
export const DEFAULT_LOCALE = 'en';
export const SPEC_DIGEST = '804ea9d5fdd4dff4';
export const LOCALES = ['en', 'ta'] as const;
export type Locale = (typeof LOCALES)[number];

// --- verbatim clinical wording (build spec 2.6, 2.9, 2.10, 2.11) -----------
//
// Contractual strings. Rendered character-for-character on every AI output
// screen, in every report and in every generated PDF.

export const DISCLAIMER = 'Decision support — not a replacement for clinical assessment.';
export const INTERVENTION_PRIORITIES_TITLE = 'Suggested intervention priorities for SLP review';
export const RERECORD_MESSAGE = 'Please record this activity again.';
export const NOT_PHYSICALLY_DEMONSTRABLE = 'Not physically demonstrable';

// --- key unions ------------------------------------------------------------

/** Role-based access control roles. */
export const ROLE_KEYS = ['parent', 'slp', 'researcher', 'admin'] as const;
export type Role = (typeof ROLE_KEYS)[number];

/** The six communication domains, in canonical order (build spec 2.1). */
export const DOMAIN_KEYS = ['requesting', 'sharing', 'rja', 'intentionality', 'imitation', 'social_engagement'] as const;
export type DomainKey = (typeof DOMAIN_KEYS)[number];

/** Participant groups (build spec 2.4). */
export const PARTICIPANT_GROUP_KEYS = ['g1', 'g2', 'g3'] as const;
export type ParticipantGroupKey = (typeof PARTICIPANT_GROUP_KEYS)[number];

/** Assessment timepoints (build spec 2.7). */
export const TIMEPOINT_KEYS = ['baseline', 'm6', 'm12'] as const;
export type TimepointKey = (typeof TIMEPOINT_KEYS)[number];

/** Prognostic horizons. */
export const PREDICTION_HORIZON_KEYS = ['m6', 'm12'] as const;
export type PredictionHorizon = (typeof PREDICTION_HORIZON_KEYS)[number];

/** Motor and sensory safeguard flags (build spec 2.6). */
export const CAPABILITY_FLAG_KEYS = ['pointing_possible', 'reaching_possible', 'upper_limb_restricted', 'vision_adequate', 'hearing_adequate', 'uses_aac'] as const;
export type CapabilityFlagKey = (typeof CAPABILITY_FLAG_KEYS)[number];

/** Named capability requirements a feature may declare. */
export const CAPABILITY_TAG_KEYS = ['requires_pointing', 'requires_reaching', 'requires_upper_limb', 'requires_vision', 'requires_hearing'] as const;
export type CapabilityTagKey = (typeof CAPABILITY_TAG_KEYS)[number];

/** The five protocol activities (build spec 2.8). */
export const ACTIVITY_KEYS = ['a1', 'a2', 'a3', 'a4', 'a5'] as const;
export type ActivityKey = (typeof ACTIVITY_KEYS)[number];

/** Activity parts, plus session-level metadata. */
export const ACTIVITY_PART_KEYS = ['a1', 'a2a', 'a2b', 'a3', 'a4a', 'a4b', 'a5', 'session'] as const;
export type ActivityPartKey = (typeof ACTIVITY_PART_KEYS)[number];

/** Participant status. */
export const PARTICIPANT_STATUS_KEYS = ['active', 'withdrawn'] as const;
export type ParticipantStatus = (typeof PARTICIPANT_STATUS_KEYS)[number];

/** Video status. */
export const VIDEO_STATUS_KEYS = ['uploaded', 'qc_pending', 'qc_failed', 'processing', 'processed', 'error'] as const;
export type VideoStatus = (typeof VIDEO_STATUS_KEYS)[number];

/** Upload source. */
export const UPLOADED_VIA_KEYS = ['mobile', 'web'] as const;
export type UploadedVia = (typeof UPLOADED_VIA_KEYS)[number];

/** Rating source. */
export const RATING_SOURCE_KEYS = ['slp', 'ai'] as const;
export type RatingSource = (typeof RATING_SOURCE_KEYS)[number];

/** Analysis job status. */
export const JOB_STATUS_KEYS = ['queued', 'running', 'succeeded', 'failed', 'cancelled'] as const;
export type JobStatus = (typeof JOB_STATUS_KEYS)[number];

/** Analysis pipeline stage. */
export const JOB_STAGE_KEYS = ['qc', 'detect', 'profile', 'report_refresh'] as const;
export type JobStage = (typeof JOB_STAGE_KEYS)[number];

/** Notification type. */
export const NOTIFICATION_TYPE_KEYS = ['rerecord', 'followup_due', 'report_ready', 'upload_received'] as const;
export type NotificationType = (typeof NOTIFICATION_TYPE_KEYS)[number];

/** Audited action. */
export const AUDIT_ACTION_KEYS = ['login', 'login_failed', 'identity_read', 'identity_write', 'video_view', 'video_download', 'report_generate', 'report_view', 'consent_give', 'consent_withdraw', 'participant_withdraw', 'rating_create', 'rating_edit', 'overall_level_create', 'overall_level_edit', 'baseline_create', 'baseline_edit', 'rerecord_request', 'analysis_trigger', 'user_create', 'user_update', 'user_deactivate', 'password_reset', 'retention_purge', 'settings_change'] as const;
export type AuditAction = (typeof AUDIT_ACTION_KEYS)[number];

/** Why a domain carries no rating. */
export const UNRATED_REASON_KEYS = ['masked', 'insufficient_evidence'] as const;
export type UnratedReason = (typeof UNRATED_REASON_KEYS)[number];

/** Developmental level (build spec 2.5). */
export const DEVELOPMENTAL_LEVEL_KEYS = ['mild', 'moderate', 'severe', 'profound', 'not_assessed'] as const;
export type DevelopmentalLevel = (typeof DEVELOPMENTAL_LEVEL_KEYS)[number];

/** Motor status (build spec 2.5). */
export const MOTOR_STATUS_KEYS = ['independent', 'minimal_support', 'moderate_support', 'dependent', 'not_assessed'] as const;
export type MotorStatus = (typeof MOTOR_STATUS_KEYS)[number];

/** Upper-limb functional status (build spec 2.5). */
export const UPPER_LIMB_FUNCTIONAL_STATUS_KEYS = ['functional_both_hands', 'functional_one_hand', 'limited_function', 'no_functional_use', 'not_assessed'] as const;
export type UpperLimbFunctionalStatus = (typeof UPPER_LIMB_FUNCTIONAL_STATUS_KEYS)[number];

/** Hearing status (build spec 2.5). */
export const HEARING_STATUS_KEYS = ['adequate', 'impaired_aided', 'impaired_unaided', 'profound_loss', 'not_assessed'] as const;
export type HearingStatus = (typeof HEARING_STATUS_KEYS)[number];

/** Vision status (build spec 2.5). */
export const VISION_STATUS_KEYS = ['adequate', 'impaired_corrected', 'impaired_uncorrected', 'profound_loss', 'not_assessed'] as const;
export type VisionStatus = (typeof VISION_STATUS_KEYS)[number];

/** Current communication mode (build spec 2.5). */
export const CURRENT_COMMUNICATION_MODE_KEYS = ['pre_intentional_behaviour', 'eye_gaze', 'body_movement', 'reaching', 'pointing', 'gestures', 'vocalization', 'showing_giving', 'sign', 'aac_low_tech', 'aac_high_tech', 'single_words', 'word_combinations'] as const;
export type CurrentCommunicationMode = (typeof CURRENT_COMMUNICATION_MODE_KEYS)[number];

/** AAC use / access (build spec 2.5). */
export const AAC_USE_ACCESS_KEYS = ['none', 'assessed_not_provided', 'provided_not_used', 'in_active_use', 'not_assessed'] as const;
export type AacUseAccess = (typeof AAC_USE_ACCESS_KEYS)[number];

/** Automatic video QC dimension groups (build spec 2.9). */
export const QC_DIMENSION_GROUP_KEYS = ['video', 'child', 'environment', 'audio'] as const;
export type QcDimensionGroupKey = (typeof QC_DIMENSION_GROUP_KEYS)[number];

/** Every automatic video QC dimension. */
export const QC_DIMENSION_KEYS = ['orientation', 'duration', 'integrity', 'resolution', 'frame_rate', 'child_detected', 'face_visible', 'body_visible', 'hands_visible', 'parent_visible', 'lighting', 'excessive_movement', 'background_activity', 'audio_available', 'background_noise', 'multiple_speakers'] as const;
export type QcDimensionKey = (typeof QC_DIMENSION_KEYS)[number];

/** Machine-readable QC failure reasons. */
export const QC_FAILURE_CODE_KEYS = ['video_orientation', 'video_duration', 'video_integrity', 'video_resolution', 'video_frame_rate', 'child_not_detected', 'face_not_visible', 'body_not_visible', 'hands_not_visible', 'parent_not_visible', 'poor_lighting', 'excessive_movement', 'background_activity', 'audio_missing', 'background_noise', 'multiple_speakers'] as const;
export type QcFailureCode = (typeof QC_FAILURE_CODE_KEYS)[number];

/** Outcome of a single QC dimension. */
export const QC_OUTCOME_KEYS = ['pass', 'warn', 'fail', 'not_applicable'] as const;
export type QcOutcome = (typeof QC_OUTCOME_KEYS)[number];

/** Whether a QC failure blocks analysis. */
export const QC_SEVERITY_KEYS = ['blocking', 'warning'] as const;
export type QcSeverity = (typeof QC_SEVERITY_KEYS)[number];

/** Feature measurement kind. */
export const FEATURE_KIND_KEYS = ['count', 'rate_per_min', 'duration_s', 'latency_s', 'ratio', 'consistency', 'similarity', 'index', 'boolean', 'ordinal'] as const;
export type FeatureKind = (typeof FEATURE_KIND_KEYS)[number];

/** Global mock/real switch. */
export const ANALYSIS_MODE_KEYS = ['mock', 'real'] as const;
export type AnalysisMode = (typeof ANALYSIS_MODE_KEYS)[number];

// --- rating scales (build spec 2.2, 2.3) -----------------------------------

/** Domain rating (build spec 2.2). */
export const DOMAIN_RATING_VALUES = [0, 1, 2, 3] as const;
export type DomainRating = (typeof DOMAIN_RATING_VALUES)[number];

/** Overall communication level (build spec 2.3). */
export const OVERALL_LEVEL_VALUES = [1, 2, 3, 4, 5] as const;
export type OverallLevel = (typeof OVERALL_LEVEL_VALUES)[number];

/** Prompt level required (build spec 2.8-A3, 2.8-A4). */
export const PROMPT_LEVEL_VALUES = [0, 1, 2, 3] as const;
export type PromptLevel = (typeof PROMPT_LEVEL_VALUES)[number];

/** Model confidence. */
export const CONFIDENCE_BAND_KEYS = ['low', 'moderate', 'high'] as const;
export type ConfidenceBand = (typeof CONFIDENCE_BAND_KEYS)[number];

// --- record types ----------------------------------------------------------

/** One communication domain and its clinical metadata. */
export interface DomainInfo {
  readonly number: number;
  readonly key: DomainKey;
  readonly label: string;
  readonly reportLabel: string;
  readonly shortLabel: string;
  readonly colorToken: string;
  readonly description: string;
  readonly includes: readonly string[];
  readonly primaryActivities: readonly ActivityKey[];
  readonly contributingActivities: readonly ActivityKey[];
}

/** One participant group. */
export interface GroupInfo {
  readonly key: ParticipantGroupKey;
  readonly code: string;
  readonly label: string;
  readonly shortLabel: string;
  readonly order: number;
  readonly clinicalNote: string;
}

/** One assessment timepoint. */
export interface TimepointInfo {
  readonly key: TimepointKey;
  readonly label: string;
  readonly order: number;
  readonly offsetMonths: number;
  readonly isGroundTruthSource: boolean;
  readonly description: string;
}

/** One motor or sensory safeguard flag. */
export interface CapabilityFlagInfo {
  readonly key: CapabilityFlagKey;
  readonly order: number;
  readonly label: string;
  readonly slpQuestion: string;
  readonly role: 'mask' | 'context';
  readonly polarity: 'ability' | 'restriction' | 'context';
  readonly masksWhen: boolean | null;
  readonly maskedReason: string | null;
  readonly defaultValue: boolean;
  readonly uiNote: string;
}

/** A named capability requirement, satisfied only when every condition holds. */
export interface CapabilityTagInfo {
  readonly key: CapabilityTagKey;
  readonly label: string;
  readonly conditions: readonly { readonly flag: CapabilityFlagKey; readonly mustBe: boolean }[];
}

/** One part of a protocol activity. */
export interface ActivityPartInfo {
  readonly key: ActivityPartKey;
  readonly label: string;
  readonly description: string;
}

/** One activity of the five-activity video protocol. */
export interface ActivityInfo {
  readonly number: number;
  readonly key: ActivityKey;
  readonly title: string;
  readonly shortTitle: string;
  readonly approxDurationLabel: string;
  readonly targetDurationS: number;
  readonly minDurationS: number;
  readonly maxDurationS: number;
  readonly purpose: readonly string[];
  readonly parentInstructions: readonly string[];
  readonly parentWarnings: readonly string[];
  readonly parts: readonly ActivityPartInfo[];
  readonly primaryDomains: readonly DomainKey[];
  readonly secondaryDomains: readonly DomainKey[];
  readonly handsVisibleRequired: boolean;
  readonly audioRequired: boolean;
}

/** One point on a rating scale, or one band of a banded scale. */
export interface ScaleValueInfo {
  readonly key: string;
  readonly label: string;
  readonly shortLabel: string | null;
  readonly value: number | null;
  readonly colorToken: string;
  readonly minProbability: number | null;
  readonly maxProbability: number | null;
}

/** One rating scale. */
export interface ScaleInfo {
  readonly key: string;
  readonly label: string;
  readonly kind: string;
  readonly minimum: number | null;
  readonly maximum: number | null;
  readonly provisional: boolean;
  readonly values: readonly ScaleValueInfo[];
}

/** One permitted value of a clinical variable. */
export interface EnumValueInfo {
  readonly key: string;
  readonly label: string;
  readonly order: number;
  readonly isUnknown: boolean;
}

/** One of the nine baseline clinical variables. */
export interface ClinicalVariableInfo {
  readonly order: number;
  readonly key: string;
  readonly label: string;
  readonly type: 'integer' | 'enum' | 'enum_multi';
  readonly required: boolean;
  readonly provisional: boolean;
  readonly enumSource: string | null;
  readonly values: readonly EnumValueInfo[];
  readonly informsFlags: readonly CapabilityFlagKey[];
}

/** One automatic video QC dimension. */
export interface QcDimensionInfo {
  readonly key: QcDimensionKey;
  readonly group: QcDimensionGroupKey;
  readonly label: string;
  readonly severity: QcSeverity;
  readonly failureCode: QcFailureCode;
  readonly failureReason: string;
  readonly parentHint: string;
  readonly measure: string;
  readonly appliesWhen: string | null;
}

/** One declared behavioural feature of schema v1. */
export interface FeatureInfo {
  readonly key: string;
  readonly label: string;
  readonly activity: string;
  readonly part: ActivityPartKey;
  readonly kind: FeatureKind;
  readonly domains: readonly DomainKey[];
  readonly requires: readonly CapabilityTagKey[];
  readonly protocolFeature: string;
  readonly scale: string | null;
  readonly mockMin: number;
  readonly mockMax: number;
}

// --- tables ----------------------------------------------------------------

/** The six domains. DOMAIN_KEY_KEYS holds the canonical display order. */
export const DOMAINS: Readonly<Record<DomainKey, DomainInfo>> = {
  ['requesting']: { number: 1, key: 'requesting', label: 'Requesting / Proto-imperative communication', reportLabel: 'Requesting', shortLabel: 'Requesting', colorToken: 'domain-requesting', description: 'Communicating a need or want, and acting to obtain a desired object.', includes: ['requesting', 'reaching', 'pointing', 'obtaining desired objects', 'communicating a need or want'], primaryActivities: ['a3'], contributingActivities: ['a3', 'a5', 'a2'] },
  ['sharing']: { number: 2, key: 'sharing', label: 'Sharing / Proto-declarative communication', reportLabel: 'Declarative communication', shortLabel: 'Sharing', colorToken: 'domain-sharing', description: 'Communicating for the sake of sharing experience rather than obtaining an object.', includes: ['sharing attention', 'showing', 'directing another person\'s attention', 'sharing an object/event', 'alternating attention between person and object'], primaryActivities: ['a2'], contributingActivities: ['a2', 'a5'] },
  ['rja']: { number: 3, key: 'rja', label: 'Responding to Joint Attention (RJA)', reportLabel: 'Joint attention', shortLabel: 'RJA', colorToken: 'domain-rja', description: 'Following another person\'s gaze or point, and shifting and maintaining attention on what they indicate.', includes: ['following gaze', 'following pointing', 'shifting attention toward an indicated object', 'maintaining attention', 'returning attention to the communication partner'], primaryActivities: ['a2'], contributingActivities: ['a2', 'a5'] },
  ['intentionality']: { number: 4, key: 'intentionality', label: 'Communicative Intentionality', reportLabel: 'Intentionality', shortLabel: 'Intentionality', colorToken: 'domain-intentionality', description: 'Whether communication is directed, purposeful and repaired when it fails.', includes: ['initiation', 'persistence', 'response', 'repeated communication attempts', 'communication repair'], primaryActivities: ['a5'], contributingActivities: ['a1', 'a3', 'a4', 'a5'] },
  ['imitation']: { number: 5, key: 'imitation', label: 'Imitation / Symbolic Foundations', reportLabel: 'Imitation/symbolic foundations', shortLabel: 'Imitation', colorToken: 'domain-imitation', description: 'Reproducing modelled actions, and the functional and emerging symbolic use of objects.', includes: ['motor imitation', 'gesture imitation', 'object imitation', 'functional object use', 'emerging symbolic behaviours'], primaryActivities: ['a4'], contributingActivities: ['a4', 'a5'] },
  ['social_engagement']: { number: 6, key: 'social_engagement', label: 'Social Engagement', reportLabel: 'Social engagement', shortLabel: 'Social engagement', colorToken: 'domain-social-engagement', description: 'Orientation to, and reciprocal exchange with, a communication partner.', includes: ['social orientation', 'social gaze', 'shared engagement', 'turn-taking', 'reciprocity', 'social responsiveness'], primaryActivities: ['a1', 'a4'], contributingActivities: ['a1', 'a2', 'a4', 'a5'] },
} as const;

/** Participant groups. */
export const GROUPS: Readonly<Record<ParticipantGroupKey, GroupInfo>> = {
  ['g1']: { key: 'g1', code: 'G1', label: 'Intellectual Disability + Cerebral Palsy', shortLabel: 'ID + CP', order: 1, clinicalNote: 'Motor and upper-limb capability flags are most often relevant in this group: communicative intent may be present while pointing or reaching is not physically demonstrable.' },
  ['g2']: { key: 'g2', code: 'G2', label: 'Intellectual Disability + Autism Spectrum Disorder', shortLabel: 'ID + ASD', order: 2, clinicalNote: 'Joint attention and declarative communication are typically the discriminating domains in this group.' },
  ['g3']: { key: 'g3', code: 'G3', label: 'Intellectual Disability + Speech/Language Developmental Delay', shortLabel: 'ID + SLDD', order: 3, clinicalNote: 'Vocal and speech-like behaviour features carry more signal in this group.' },
} as const;

/** Assessment timepoints. */
export const TIMEPOINTS: Readonly<Record<TimepointKey, TimepointInfo>> = {
  ['baseline']: { key: 'baseline', label: 'Baseline', order: 1, offsetMonths: 0, isGroundTruthSource: false, description: 'First assessment. Clinical baseline, capability flags, six domain ratings and overall level are captured here.' },
  ['m6']: { key: 'm6', label: '6 months', order: 2, offsetMonths: 6, isGroundTruthSource: true, description: 'Follow-up at baseline + 6 months. The SLP re-enters the six domain ratings and the overall level.' },
  ['m12']: { key: 'm12', label: '12 months', order: 3, offsetMonths: 12, isGroundTruthSource: true, description: 'Follow-up at baseline + 12 months. The SLP re-enters the six domain ratings and the overall level.' },
} as const;

export const FOLLOWUP_WINDOW_DAYS = 30;
export const FOLLOWUP_OVERDUE_AFTER_DAYS = 30;

/** The six capability flags (build spec 2.6). */
export const CAPABILITY_FLAGS: Readonly<Record<CapabilityFlagKey, CapabilityFlagInfo>> = {
  ['pointing_possible']: { key: 'pointing_possible', order: 1, label: 'Pointing is physically possible', slpQuestion: 'Is the child physically able to point?', role: 'mask', polarity: 'ability', masksWhen: false, maskedReason: 'Pointing is not physically possible', defaultValue: true, uiNote: 'When false, every pointing feature and every pointing-dependent behaviour is masked and shown as \'Not physically demonstrable\'.' },
  ['reaching_possible']: { key: 'reaching_possible', order: 2, label: 'Reaching is physically possible', slpQuestion: 'Is the child physically able to reach for an object?', role: 'mask', polarity: 'ability', masksWhen: false, maskedReason: 'Reaching is not physically possible', defaultValue: true, uiNote: 'When false, reaching, showing, giving and object-transfer features are masked.' },
  ['upper_limb_restricted']: { key: 'upper_limb_restricted', order: 3, label: 'Upper-limb movement is restricted', slpQuestion: 'Is the child\'s upper-limb movement restricted?', role: 'mask', polarity: 'restriction', masksWhen: true, maskedReason: 'Upper-limb movement is restricted', defaultValue: false, uiNote: 'INVERTED POLARITY: this flag masks when TRUE. When true, manual gesture, clapping, tapping, stacking and object-manipulation features are masked.' },
  ['vision_adequate']: { key: 'vision_adequate', order: 4, label: 'Vision is adequate for the assessment', slpQuestion: 'Is the child\'s vision adequate to see the toys and the parent during the activities?', role: 'mask', polarity: 'ability', masksWhen: false, maskedReason: 'Vision is not adequate for this observation', defaultValue: true, uiNote: 'When false, all gaze-based and gaze-shift features are masked. A child with visual impairment may demonstrate communicative intent without conventional gaze behaviours - the profile must not penalise this.' },
  ['hearing_adequate']: { key: 'hearing_adequate', order: 5, label: 'Hearing is adequate for the assessment', slpQuestion: 'Is the child\'s hearing adequate to hear their name being called?', role: 'mask', polarity: 'ability', masksWhen: false, maskedReason: 'Hearing is not adequate for this observation', defaultValue: true, uiNote: 'When false, the entire A1 response-to-name construct is masked: a child who cannot hear their name cannot be scored on responding to it.' },
  ['uses_aac']: { key: 'uses_aac', order: 6, label: 'Uses AAC', slpQuestion: 'Does the child use or have access to AAC?', role: 'context', polarity: 'context', masksWhen: null, maskedReason: null, defaultValue: false, uiNote: 'CONTEXT ONLY - this flag never masks anything. It tells the profile that requesting, sharing and intentionality may legitimately be expressed through an AAC device rather than through speech or gesture, and it is surfaced to the SLP alongside the profile.' },
} as const;

/** Capability requirements referenced by behavioural features. */
export const CAPABILITY_TAGS: Readonly<Record<CapabilityTagKey, CapabilityTagInfo>> = {
  ['requires_pointing']: { key: 'requires_pointing', label: 'Requires that pointing is physically possible', conditions: [{ flag: 'pointing_possible', mustBe: true }, { flag: 'upper_limb_restricted', mustBe: false }] },
  ['requires_reaching']: { key: 'requires_reaching', label: 'Requires that reaching is physically possible', conditions: [{ flag: 'reaching_possible', mustBe: true }, { flag: 'upper_limb_restricted', mustBe: false }] },
  ['requires_upper_limb']: { key: 'requires_upper_limb', label: 'Requires unrestricted upper-limb movement', conditions: [{ flag: 'upper_limb_restricted', mustBe: false }] },
  ['requires_vision']: { key: 'requires_vision', label: 'Requires adequate vision', conditions: [{ flag: 'vision_adequate', mustBe: true }] },
  ['requires_hearing']: { key: 'requires_hearing', label: 'Requires adequate hearing', conditions: [{ flag: 'hearing_adequate', mustBe: true }] },
} as const;

/** The five-activity video protocol (build spec 2.8). */
export const ACTIVITIES: Readonly<Record<ActivityKey, ActivityInfo>> = {
  ['a1']: { number: 1, key: 'a1', title: 'Response to Name & Social Orientation', shortTitle: 'Response to name', approxDurationLabel: 'about 1 minute', targetDurationS: 60, minDurationS: 40, maxDurationS: 120, purpose: ['social orientation', 'responsiveness', 'response latency', 'attention to communication partner', 'social response'], parentInstructions: ['Let your child play naturally with a toy.', 'Call your child\'s name 2 to 3 times, leaving a clear pause between each call.', 'Do not touch or physically guide your child.', 'Wait after each call and let your child respond in their own time.'], parentWarnings: ['Do not touch or guide your child during this activity.', 'Do not repeat the name immediately - leave a pause so a slow response can still be seen.'], parts: [{ key: 'a1', label: 'Response to name', description: 'The parent calls the child\'s name 2 to 3 times with sufficient intervals.' }], primaryDomains: ['social_engagement', 'intentionality'], secondaryDomains: [], handsVisibleRequired: false, audioRequired: true },
  ['a2']: { number: 2, key: 'a2', title: 'Toy Presentation, Sharing & Joint Attention', shortTitle: 'Toy presentation and joint attention', approxDurationLabel: 'about 1 to 1.5 minutes', targetDurationS: 90, minDurationS: 60, maxDurationS: 180, purpose: ['proto-declarative communication', 'responding to joint attention', 'social engagement'], parentInstructions: ['Part 1: show your child a toy they really like, and then wait.', 'Give your child time to react in their own way - do not prompt or ask questions.', 'Part 2: look at an object away from your child and point to it.', 'Do not physically turn your child or guide their hand.'], parentWarnings: ['Wait after presenting the toy. The pause is what the assessment measures.', 'Do not physically guide your child toward the object you point at.'], parts: [{ key: 'a2a', label: 'Part A - Toy presentation', description: 'The parent presents an attractive or preferred toy and waits for the child\'s spontaneous response.' }, { key: 'a2b', label: 'Part B - Embedded RJA probe', description: 'The parent looks toward and points toward an object. The child is not physically guided.' }], primaryDomains: ['sharing', 'rja', 'social_engagement'], secondaryDomains: [], handsVisibleRequired: true, audioRequired: true },
  ['a3']: { number: 3, key: 'a3', title: 'Requesting a Desired Object', shortTitle: 'Requesting', approxDurationLabel: 'about 1 to 1.5 minutes', targetDurationS: 90, minDurationS: 60, maxDurationS: 180, purpose: ['requesting', 'communicative intent', 'reaching', 'pointing', 'persistence', 'vocal requesting'], parentInstructions: ['Place a toy your child likes where they can see it but cannot quite reach it.', 'Wait, and let your child try to ask for it in their own way.', 'Do not immediately ask "What do you want?".', 'If your child does not respond at all, one short standard prompt is allowed.'], parentWarnings: ['Do not immediately ask "What do you want?" - wait first.', 'Do not hand the toy over before your child has had time to communicate.'], parts: [{ key: 'a3', label: 'Requesting', description: 'A preferred toy is visible but placed just beyond the child\'s immediate reach. The parent waits. A standardized minimal prompt is allowed if required.' }], primaryDomains: ['requesting'], secondaryDomains: ['intentionality'], handsVisibleRequired: true, audioRequired: true },
  ['a4']: { number: 4, key: 'a4', title: 'Social Play, Turn-Taking & Imitation', shortTitle: 'Turn-taking and imitation', approxDurationLabel: 'about 1 to 1.5 minutes', targetDurationS: 90, minDurationS: 60, maxDurationS: 180, purpose: ['turn-taking', 'reciprocity', 'motor imitation', 'object imitation', 'gesture imitation'], parentInstructions: ['Part 1: play a back-and-forth game, for example roll a ball to your child, wait for them to respond, then offer another turn.', 'Part 2: show your child 2 to 3 simple actions and wait to see whether they copy you.', 'Try one action with your hands (clap or tap), one with an object (push the car or stack a block), and one gesture (wave).', 'Wait after each demonstration. Do not move your child\'s hands for them.'], parentWarnings: ['Wait for your child\'s turn - do not fill the pause.', 'Do not move your child\'s hands through the action for them.'], parts: [{ key: 'a4a', label: 'Part A - Turn-taking', description: 'Parent rolls the ball, the child responds, the parent waits, and another opportunity is offered.' }, { key: 'a4b', label: 'Part B - Embedded imitation probe', description: 'The parent demonstrates 2 to 3 simple actions: motor (clap, tap), object (push car, stack block) and gesture (wave).' }], primaryDomains: ['imitation', 'social_engagement', 'intentionality'], secondaryDomains: [], handsVisibleRequired: true, audioRequired: true },
  ['a5']: { number: 5, key: 'a5', title: 'Naturalistic Free Play', shortTitle: 'Free play', approxDurationLabel: 'about 2 to 3 minutes', targetDurationS: 150, minDurationS: 120, maxDurationS: 240, purpose: ['spontaneous communication across all six domains'], parentInstructions: ['Put out a few age-appropriate toys.', 'Play with your child naturally. Follow your child\'s interests and respond to their communication.', 'Avoid asking a lot of questions or giving repeated commands.'], parentWarnings: ['Avoid excessive questioning and repeated commands - let your child lead.'], parts: [{ key: 'a5', label: 'Naturalistic free play', description: 'Standardized age-appropriate toys, with the parent following the child\'s interests and responding to their communication.' }], primaryDomains: ['requesting', 'sharing', 'rja', 'intentionality', 'imitation', 'social_engagement'], secondaryDomains: [], handsVisibleRequired: true, audioRequired: true },
} as const;

// --- recording specification (build spec 2.8) ------------------------------
//
// The same numbers the mobile camera screen enforces. The browser recorder in
// the web app checks against these before upload, so a parent recording from a
// laptop is held to the protocol rather than to whatever the webcam defaulted to.

export const RECORDING_ORIENTATION = 'landscape';
export const RECORDING_MIN_HEIGHT_PX = 1080;
export const RECORDING_TARGET_FPS = 30;
export const RECORDING_FPS_TOLERANCE = 5;

/** What every recording must show, in the order the parent is told. */
export const RECORDING_MUST_CAPTURE = ['the child\'s face', 'the child\'s upper body', 'the child\'s hands when relevant', 'the parent', 'the relevant objects'] as const;

/** What the recording environment must be like. */
export const RECORDING_ENVIRONMENT = ['adequate lighting', 'relatively quiet', 'uncluttered', 'no television', 'no unnecessary people', 'no pets where possible'] as const;

/** Every rating scale. */
export const SCALES: Readonly<Record<string, ScaleInfo>> = {
  ['domain_rating']: { key: 'domain_rating', label: 'Domain rating', kind: 'ordinal', minimum: 0, maximum: 3, provisional: false, values: [{ key: 'not_observed', label: 'Not observed / not yet demonstrated', shortLabel: 'Not observed', value: 0, colorToken: 'rating-0', minProbability: null, maxProbability: null }, { key: 'emerging', label: 'Emerging', shortLabel: 'Emerging', value: 1, colorToken: 'rating-1', minProbability: null, maxProbability: null }, { key: 'developing', label: 'Developing', shortLabel: 'Developing', value: 2, colorToken: 'rating-2', minProbability: null, maxProbability: null }, { key: 'established', label: 'Established', shortLabel: 'Established', value: 3, colorToken: 'rating-3', minProbability: null, maxProbability: null }] },
  ['overall_level']: { key: 'overall_level', label: 'Overall communication level', kind: 'ordinal', minimum: 1, maximum: 5, provisional: true, values: [{ key: 'pre_intentional', label: 'Pre-intentional', shortLabel: null, value: 1, colorToken: 'level-1', minProbability: null, maxProbability: null }, { key: 'intentional_pre_symbolic', label: 'Intentional pre-symbolic', shortLabel: null, value: 2, colorToken: 'level-2', minProbability: null, maxProbability: null }, { key: 'conventional_gesture', label: 'Conventional gesture communication', shortLabel: null, value: 3, colorToken: 'level-3', minProbability: null, maxProbability: null }, { key: 'symbolic_aac', label: 'Symbolic/AAC communication', shortLabel: null, value: 4, colorToken: 'level-4', minProbability: null, maxProbability: null }, { key: 'emerging_spoken', label: 'Emerging spoken communication', shortLabel: null, value: 5, colorToken: 'level-5', minProbability: null, maxProbability: null }] },
  ['prompt_level']: { key: 'prompt_level', label: 'Prompt level required', kind: 'ordinal', minimum: 0, maximum: 3, provisional: true, values: [{ key: 'none', label: 'No prompt - spontaneous', shortLabel: null, value: 0, colorToken: 'prompt-0', minProbability: null, maxProbability: null }, { key: 'minimal_verbal', label: 'Standardized minimal verbal prompt', shortLabel: null, value: 1, colorToken: 'prompt-1', minProbability: null, maxProbability: null }, { key: 'model', label: 'Demonstration / model', shortLabel: null, value: 2, colorToken: 'prompt-2', minProbability: null, maxProbability: null }, { key: 'physical', label: 'Physical assistance', shortLabel: null, value: 3, colorToken: 'prompt-3', minProbability: null, maxProbability: null }] },
  ['confidence_band']: { key: 'confidence_band', label: 'Model confidence', kind: 'banded', minimum: null, maximum: null, provisional: true, values: [{ key: 'low', label: 'Low confidence', shortLabel: null, value: null, colorToken: 'confidence-low', minProbability: 0.0, maxProbability: 0.5 }, { key: 'moderate', label: 'Moderate confidence', shortLabel: null, value: null, colorToken: 'confidence-moderate', minProbability: 0.5, maxProbability: 0.75 }, { key: 'high', label: 'High confidence', shortLabel: null, value: null, colorToken: 'confidence-high', minProbability: 0.75, maxProbability: 1.0 }] },
} as const;

/** The nine required baseline clinical variables (build spec 2.5), in form order. */
export const CLINICAL_VARIABLES: Readonly<Record<string, ClinicalVariableInfo>> = {
  ['age_months']: { order: 1, key: 'age_months', label: 'Age', type: 'integer', required: true, provisional: true, enumSource: null, values: [], informsFlags: [] },
  ['diagnosis_group']: { order: 2, key: 'diagnosis_group', label: 'Diagnosis / group', type: 'enum', required: true, provisional: false, enumSource: 'groups', values: [], informsFlags: [] },
  ['developmental_level']: { order: 3, key: 'developmental_level', label: 'Developmental level', type: 'enum', required: true, provisional: true, enumSource: null, values: [{ key: 'mild', label: 'Mild', order: 1, isUnknown: false }, { key: 'moderate', label: 'Moderate', order: 2, isUnknown: false }, { key: 'severe', label: 'Severe', order: 3, isUnknown: false }, { key: 'profound', label: 'Profound', order: 4, isUnknown: false }, { key: 'not_assessed', label: 'Not formally assessed', order: 5, isUnknown: true }], informsFlags: [] },
  ['motor_status']: { order: 4, key: 'motor_status', label: 'Motor status', type: 'enum', required: true, provisional: true, enumSource: null, values: [{ key: 'independent', label: 'Independent mobility', order: 1, isUnknown: false }, { key: 'minimal_support', label: 'Mobile with minimal support', order: 2, isUnknown: false }, { key: 'moderate_support', label: 'Mobile with moderate support or assistive device', order: 3, isUnknown: false }, { key: 'dependent', label: 'Dependent for mobility', order: 4, isUnknown: false }, { key: 'not_assessed', label: 'Not formally assessed', order: 5, isUnknown: true }], informsFlags: ['pointing_possible', 'reaching_possible'] },
  ['upper_limb_functional_status']: { order: 5, key: 'upper_limb_functional_status', label: 'Upper-limb functional status', type: 'enum', required: true, provisional: true, enumSource: null, values: [{ key: 'functional_both_hands', label: 'Functional use of both hands', order: 1, isUnknown: false }, { key: 'functional_one_hand', label: 'Functional use of one hand', order: 2, isUnknown: false }, { key: 'limited_function', label: 'Limited functional use', order: 3, isUnknown: false }, { key: 'no_functional_use', label: 'No functional use', order: 4, isUnknown: false }, { key: 'not_assessed', label: 'Not formally assessed', order: 5, isUnknown: true }], informsFlags: ['pointing_possible', 'reaching_possible', 'upper_limb_restricted'] },
  ['hearing_status']: { order: 6, key: 'hearing_status', label: 'Hearing status', type: 'enum', required: true, provisional: true, enumSource: null, values: [{ key: 'adequate', label: 'Adequate for assessment', order: 1, isUnknown: false }, { key: 'impaired_aided', label: 'Impaired, adequately aided', order: 2, isUnknown: false }, { key: 'impaired_unaided', label: 'Impaired, not aided', order: 3, isUnknown: false }, { key: 'profound_loss', label: 'Profound hearing loss', order: 4, isUnknown: false }, { key: 'not_assessed', label: 'Not formally assessed', order: 5, isUnknown: true }], informsFlags: ['hearing_adequate'] },
  ['vision_status']: { order: 7, key: 'vision_status', label: 'Vision status', type: 'enum', required: true, provisional: true, enumSource: null, values: [{ key: 'adequate', label: 'Adequate for assessment', order: 1, isUnknown: false }, { key: 'impaired_corrected', label: 'Impaired, adequately corrected', order: 2, isUnknown: false }, { key: 'impaired_uncorrected', label: 'Impaired, not corrected', order: 3, isUnknown: false }, { key: 'profound_loss', label: 'Blindness or profound visual impairment', order: 4, isUnknown: false }, { key: 'not_assessed', label: 'Not formally assessed', order: 5, isUnknown: true }], informsFlags: ['vision_adequate'] },
  ['current_communication_mode']: { order: 8, key: 'current_communication_mode', label: 'Current communication mode', type: 'enum_multi', required: true, provisional: true, enumSource: null, values: [{ key: 'pre_intentional_behaviour', label: 'Pre-intentional behaviour', order: 1, isUnknown: false }, { key: 'eye_gaze', label: 'Eye gaze', order: 2, isUnknown: false }, { key: 'body_movement', label: 'Body movement', order: 3, isUnknown: false }, { key: 'reaching', label: 'Reaching', order: 4, isUnknown: false }, { key: 'pointing', label: 'Pointing', order: 5, isUnknown: false }, { key: 'gestures', label: 'Gestures', order: 6, isUnknown: false }, { key: 'vocalization', label: 'Vocalization', order: 7, isUnknown: false }, { key: 'showing_giving', label: 'Showing / giving / object exchange', order: 8, isUnknown: false }, { key: 'sign', label: 'Sign', order: 9, isUnknown: false }, { key: 'aac_low_tech', label: 'Low-tech AAC (picture board, symbols)', order: 10, isUnknown: false }, { key: 'aac_high_tech', label: 'High-tech AAC (speech-generating device)', order: 11, isUnknown: false }, { key: 'single_words', label: 'Single words', order: 12, isUnknown: false }, { key: 'word_combinations', label: 'Word combinations', order: 13, isUnknown: false }], informsFlags: ['uses_aac'] },
  ['aac_use_access']: { order: 9, key: 'aac_use_access', label: 'AAC use / access', type: 'enum', required: true, provisional: true, enumSource: null, values: [{ key: 'none', label: 'No AAC access', order: 1, isUnknown: false }, { key: 'assessed_not_provided', label: 'Assessed for AAC, not yet provided', order: 2, isUnknown: false }, { key: 'provided_not_used', label: 'AAC provided, not in regular use', order: 3, isUnknown: false }, { key: 'in_active_use', label: 'AAC in active use', order: 4, isUnknown: false }, { key: 'not_assessed', label: 'Not formally assessed', order: 5, isUnknown: true }], informsFlags: ['uses_aac'] },
} as const;

/** Every automatic QC dimension (build spec 2.9). All of them are stored and displayed. */
export const QC_DIMENSIONS: Readonly<Record<QcDimensionKey, QcDimensionInfo>> = {
  ['orientation']: { key: 'orientation', group: 'video', label: 'Orientation', severity: 'blocking', failureCode: 'video_orientation', failureReason: 'The video is not in landscape orientation.', parentHint: 'Please hold the phone sideways (landscape) when recording.', measure: 'boolean', appliesWhen: null },
  ['duration']: { key: 'duration', group: 'video', label: 'Duration', severity: 'blocking', failureCode: 'video_duration', failureReason: 'The recording is shorter or longer than this activity allows.', parentHint: 'Please record this activity for about the length shown on screen.', measure: 'seconds', appliesWhen: null },
  ['integrity']: { key: 'integrity', group: 'video', label: 'File integrity', severity: 'blocking', failureCode: 'video_integrity', failureReason: 'The video file is truncated, corrupt or undecodable.', parentHint: 'The video did not upload correctly. Please record and upload it again.', measure: 'boolean', appliesWhen: null },
  ['resolution']: { key: 'resolution', group: 'video', label: 'Resolution', severity: 'warning', failureCode: 'video_resolution', failureReason: 'The recording is below the 1080p minimum.', parentHint: 'Please set the camera to its highest quality if you can.', measure: 'pixels', appliesWhen: null },
  ['frame_rate']: { key: 'frame_rate', group: 'video', label: 'Frame rate', severity: 'warning', failureCode: 'video_frame_rate', failureReason: 'The frame rate is outside the expected range around 30 fps.', parentHint: 'No action needed - this is recorded for the clinical team.', measure: 'fps', appliesWhen: null },
  ['child_detected']: { key: 'child_detected', group: 'child', label: 'Child detected', severity: 'blocking', failureCode: 'child_not_detected', failureReason: 'No child could be detected in the recording.', parentHint: 'Please make sure your child is in the picture for the whole recording.', measure: 'proportion_of_frames', appliesWhen: null },
  ['face_visible']: { key: 'face_visible', group: 'child', label: 'Face visible', severity: 'blocking', failureCode: 'face_not_visible', failureReason: 'The child\'s face was not visible often enough to assess gaze and head orientation.', parentHint: 'Please place the camera so your child\'s face can be seen.', measure: 'proportion_of_frames', appliesWhen: null },
  ['body_visible']: { key: 'body_visible', group: 'child', label: 'Body visible', severity: 'blocking', failureCode: 'body_not_visible', failureReason: 'The child\'s upper body was not visible often enough.', parentHint: 'Please move the camera back so your child\'s head and body are both in the picture.', measure: 'proportion_of_frames', appliesWhen: null },
  ['hands_visible']: { key: 'hands_visible', group: 'child', label: 'Hands visible when required', severity: 'blocking', failureCode: 'hands_not_visible', failureReason: 'The child\'s hands were not visible often enough for an activity that depends on them.', parentHint: 'Please make sure your child\'s hands are in the picture.', measure: 'proportion_of_frames', appliesWhen: 'the activity sets hands_visible_required' },
  ['parent_visible']: { key: 'parent_visible', group: 'child', label: 'Parent visible', severity: 'warning', failureCode: 'parent_not_visible', failureReason: 'The parent was not visible often enough to score partner-directed behaviours.', parentHint: 'Please make sure you are also in the picture, not only your child.', measure: 'proportion_of_frames', appliesWhen: null },
  ['lighting']: { key: 'lighting', group: 'environment', label: 'Lighting', severity: 'blocking', failureCode: 'poor_lighting', failureReason: 'The recording is too dark or too strongly backlit to analyse.', parentHint: 'Please record in a brighter room, and avoid recording with a bright window behind your child.', measure: 'score_0_1', appliesWhen: null },
  ['excessive_movement']: { key: 'excessive_movement', group: 'environment', label: 'Camera movement', severity: 'blocking', failureCode: 'excessive_movement', failureReason: 'The camera moved too much for reliable analysis.', parentHint: 'Please rest the phone on a stand or a stable surface.', measure: 'score_0_1', appliesWhen: null },
  ['background_activity']: { key: 'background_activity', group: 'environment', label: 'Background activity', severity: 'warning', failureCode: 'background_activity', failureReason: 'Other people or activity in the background may affect the analysis.', parentHint: 'If you can, record where no one else is moving around.', measure: 'score_0_1', appliesWhen: null },
  ['audio_available']: { key: 'audio_available', group: 'audio', label: 'Audio available', severity: 'blocking', failureCode: 'audio_missing', failureReason: 'The recording has no usable audio track.', parentHint: 'Please check that the microphone is not covered or muted.', measure: 'boolean', appliesWhen: 'the activity sets audio_required' },
  ['background_noise']: { key: 'background_noise', group: 'audio', label: 'Background noise', severity: 'warning', failureCode: 'background_noise', failureReason: 'Background noise may affect vocalization detection.', parentHint: 'Please record in a quieter place, and switch off the television.', measure: 'score_0_1', appliesWhen: null },
  ['multiple_speakers']: { key: 'multiple_speakers', group: 'audio', label: 'Multiple speakers', severity: 'warning', failureCode: 'multiple_speakers', failureReason: 'More than the child and one parent were speaking, which may affect vocal turn-taking measures.', parentHint: 'If you can, record with only you and your child in the room.', measure: 'count', appliesWhen: null },
} as const;

/** Localisation key for a QC dimension's parent-facing hint. */
export const QC_PARENT_HINT_KEYS: Readonly<Record<QcDimensionKey, string>> = {
  ['orientation']: 'qc.video.orientation.parent_hint',
  ['duration']: 'qc.video.duration.parent_hint',
  ['integrity']: 'qc.video.integrity.parent_hint',
  ['resolution']: 'qc.video.resolution.parent_hint',
  ['frame_rate']: 'qc.video.frame_rate.parent_hint',
  ['child_detected']: 'qc.child.child_detected.parent_hint',
  ['face_visible']: 'qc.child.face_visible.parent_hint',
  ['body_visible']: 'qc.child.body_visible.parent_hint',
  ['hands_visible']: 'qc.child.hands_visible.parent_hint',
  ['parent_visible']: 'qc.child.parent_visible.parent_hint',
  ['lighting']: 'qc.environment.lighting.parent_hint',
  ['excessive_movement']: 'qc.environment.excessive_movement.parent_hint',
  ['background_activity']: 'qc.environment.background_activity.parent_hint',
  ['audio_available']: 'qc.audio.audio_available.parent_hint',
  ['background_noise']: 'qc.audio.background_noise.parent_hint',
  ['multiple_speakers']: 'qc.audio.multiple_speakers.parent_hint',
} as const;

/** Whether a failing QC dimension blocks analysis and forces a re-record. */
export const QC_DIMENSION_IS_BLOCKING: Readonly<Record<QcDimensionKey, boolean>> = {
  ['orientation']: true,
  ['duration']: true,
  ['integrity']: true,
  ['resolution']: false,
  ['frame_rate']: false,
  ['child_detected']: true,
  ['face_visible']: true,
  ['body_visible']: true,
  ['hands_visible']: true,
  ['parent_visible']: false,
  ['lighting']: true,
  ['excessive_movement']: true,
  ['background_activity']: false,
  ['audio_available']: true,
  ['background_noise']: false,
  ['multiple_speakers']: false,
} as const;

/** Behavioural feature schema v1: the contract between pipeline/, ml/ and the UI. */
export const FEATURES: Readonly<Record<string, FeatureInfo>> = {
  ['session.duration_analysed_s']: { key: 'session.duration_analysed_s', label: 'Duration analysed', activity: 'any', part: 'session', kind: 'duration_s', domains: [], requires: [], protocolFeature: 'session metadata', scale: null, mockMin: 45.0, mockMax: 180.0 },
  ['session.sampling_fps']: { key: 'session.sampling_fps', label: 'Vision sampling rate', activity: 'any', part: 'session', kind: 'rate_per_min', domains: [], requires: [], protocolFeature: 'session metadata', scale: null, mockMin: 12.0, mockMax: 12.0 },
  ['session.frames_sampled']: { key: 'session.frames_sampled', label: 'Frames sampled', activity: 'any', part: 'session', kind: 'count', domains: [], requires: [], protocolFeature: 'session metadata', scale: null, mockMin: 540.0, mockMax: 2160.0 },
  ['session.child_track_coverage']: { key: 'session.child_track_coverage', label: 'Proportion of sampled frames with the child tracked', activity: 'any', part: 'session', kind: 'ratio', domains: [], requires: [], protocolFeature: 'session metadata', scale: null, mockMin: 0.72, mockMax: 0.99 },
  ['session.parent_track_coverage']: { key: 'session.parent_track_coverage', label: 'Proportion of sampled frames with the parent tracked', activity: 'any', part: 'session', kind: 'ratio', domains: [], requires: [], protocolFeature: 'session metadata', scale: null, mockMin: 0.6, mockMax: 0.98 },
  ['session.audio_duration_s']: { key: 'session.audio_duration_s', label: 'Usable audio duration', activity: 'any', part: 'session', kind: 'duration_s', domains: [], requires: [], protocolFeature: 'session metadata', scale: null, mockMin: 45.0, mockMax: 180.0 },
  ['a1.name_call.count']: { key: 'a1.name_call.count', label: 'Number of name calls by the parent', activity: 'a1', part: 'a1', kind: 'count', domains: [], requires: [], protocolFeature: 'consistency across trials', scale: null, mockMin: 2.0, mockMax: 3.0 },
  ['a1.response.responded']: { key: 'a1.response.responded', label: 'Responded to name at least once', activity: 'a1', part: 'a1', kind: 'boolean', domains: ['social_engagement', 'intentionality'], requires: ['requires_hearing'], protocolFeature: 'response/no response', scale: null, mockMin: 0.0, mockMax: 1.0 },
  ['a1.response.count']: { key: 'a1.response.count', label: 'Number of responses to name', activity: 'a1', part: 'a1', kind: 'count', domains: ['social_engagement', 'intentionality'], requires: ['requires_hearing'], protocolFeature: 'response/no response', scale: null, mockMin: 0.0, mockMax: 3.0 },
  ['a1.response.rate']: { key: 'a1.response.rate', label: 'Proportion of name calls responded to', activity: 'a1', part: 'a1', kind: 'ratio', domains: ['social_engagement', 'intentionality'], requires: ['requires_hearing'], protocolFeature: 'consistency across trials', scale: null, mockMin: 0.0, mockMax: 1.0 },
  ['a1.response.latency_first_s']: { key: 'a1.response.latency_first_s', label: 'Latency of the first response to name', activity: 'a1', part: 'a1', kind: 'latency_s', domains: ['social_engagement', 'intentionality'], requires: ['requires_hearing'], protocolFeature: 'response latency', scale: null, mockMin: 0.6, mockMax: 6.0 },
  ['a1.response.latency_mean_s']: { key: 'a1.response.latency_mean_s', label: 'Mean response latency across name calls', activity: 'a1', part: 'a1', kind: 'latency_s', domains: ['social_engagement', 'intentionality'], requires: ['requires_hearing'], protocolFeature: 'response latency', scale: null, mockMin: 0.8, mockMax: 7.0 },
  ['a1.head_turn.count']: { key: 'a1.head_turn.count', label: 'Number of head turns toward the parent', activity: 'a1', part: 'a1', kind: 'count', domains: ['social_engagement'], requires: ['requires_hearing'], protocolFeature: 'head turn', scale: null, mockMin: 0.0, mockMax: 3.0 },
  ['a1.head_turn.latency_mean_s']: { key: 'a1.head_turn.latency_mean_s', label: 'Mean latency of head turn after a name call', activity: 'a1', part: 'a1', kind: 'latency_s', domains: ['social_engagement'], requires: ['requires_hearing'], protocolFeature: 'head turn', scale: null, mockMin: 0.5, mockMax: 5.0 },
  ['a1.head_orientation.toward_parent_ratio']: { key: 'a1.head_orientation.toward_parent_ratio', label: 'Proportion of time the head was oriented toward the parent', activity: 'a1', part: 'a1', kind: 'ratio', domains: ['social_engagement'], requires: [], protocolFeature: 'head orientation', scale: null, mockMin: 0.02, mockMax: 0.6 },
  ['a1.gaze.toward_parent_count']: { key: 'a1.gaze.toward_parent_count', label: 'Number of gazes toward the parent', activity: 'a1', part: 'a1', kind: 'count', domains: ['social_engagement'], requires: ['requires_vision', 'requires_hearing'], protocolFeature: 'gaze toward parent', scale: null, mockMin: 0.0, mockMax: 5.0 },
  ['a1.gaze.toward_parent_duration_s']: { key: 'a1.gaze.toward_parent_duration_s', label: 'Total time gazing toward the parent', activity: 'a1', part: 'a1', kind: 'duration_s', domains: ['social_engagement'], requires: ['requires_vision', 'requires_hearing'], protocolFeature: 'gaze toward parent', scale: null, mockMin: 0.0, mockMax: 12.0 },
  ['a1.gaze.toward_parent_latency_first_s']: { key: 'a1.gaze.toward_parent_latency_first_s', label: 'Latency of the first gaze toward the parent', activity: 'a1', part: 'a1', kind: 'latency_s', domains: ['social_engagement'], requires: ['requires_vision', 'requires_hearing'], protocolFeature: 'gaze toward parent', scale: null, mockMin: 0.5, mockMax: 8.0 },
  ['a1.vocal.response_count']: { key: 'a1.vocal.response_count', label: 'Number of vocal responses to name', activity: 'a1', part: 'a1', kind: 'count', domains: ['social_engagement', 'intentionality'], requires: ['requires_hearing'], protocolFeature: 'vocal response', scale: null, mockMin: 0.0, mockMax: 3.0 },
  ['a1.vocal.response_latency_mean_s']: { key: 'a1.vocal.response_latency_mean_s', label: 'Mean latency of vocal response', activity: 'a1', part: 'a1', kind: 'latency_s', domains: ['social_engagement', 'intentionality'], requires: ['requires_hearing'], protocolFeature: 'vocal response', scale: null, mockMin: 0.6, mockMax: 6.0 },
  ['a1.behavioural.response_count']: { key: 'a1.behavioural.response_count', label: 'Number of non-vocal behavioural responses to name', activity: 'a1', part: 'a1', kind: 'count', domains: ['social_engagement', 'intentionality'], requires: ['requires_hearing'], protocolFeature: 'behavioural response', scale: null, mockMin: 0.0, mockMax: 3.0 },
  ['a1.consistency.across_trials']: { key: 'a1.consistency.across_trials', label: 'Consistency of responding across name-call trials', activity: 'a1', part: 'a1', kind: 'consistency', domains: ['social_engagement', 'intentionality'], requires: ['requires_hearing'], protocolFeature: 'consistency across trials', scale: null, mockMin: 0.0, mockMax: 1.0 },
  ['a2a.gaze.to_toy_count']: { key: 'a2a.gaze.to_toy_count', label: 'Number of gazes to the presented toy', activity: 'a2', part: 'a2a', kind: 'count', domains: ['sharing'], requires: ['requires_vision'], protocolFeature: 'gaze to toy', scale: null, mockMin: 0.0, mockMax: 12.0 },
  ['a2a.gaze.to_toy_duration_s']: { key: 'a2a.gaze.to_toy_duration_s', label: 'Total time gazing at the presented toy', activity: 'a2', part: 'a2a', kind: 'duration_s', domains: ['sharing'], requires: ['requires_vision'], protocolFeature: 'gaze to toy', scale: null, mockMin: 0.0, mockMax: 40.0 },
  ['a2a.gaze.to_toy_latency_s']: { key: 'a2a.gaze.to_toy_latency_s', label: 'Latency of the first gaze to the presented toy', activity: 'a2', part: 'a2a', kind: 'latency_s', domains: ['sharing'], requires: ['requires_vision'], protocolFeature: 'gaze to toy', scale: null, mockMin: 0.2, mockMax: 8.0 },
  ['a2a.gaze.to_parent_count']: { key: 'a2a.gaze.to_parent_count', label: 'Number of gazes to the parent', activity: 'a2', part: 'a2a', kind: 'count', domains: ['sharing', 'social_engagement'], requires: ['requires_vision'], protocolFeature: 'gaze to parent', scale: null, mockMin: 0.0, mockMax: 8.0 },
  ['a2a.gaze.to_parent_duration_s']: { key: 'a2a.gaze.to_parent_duration_s', label: 'Total time gazing at the parent', activity: 'a2', part: 'a2a', kind: 'duration_s', domains: ['sharing', 'social_engagement'], requires: ['requires_vision'], protocolFeature: 'gaze to parent', scale: null, mockMin: 0.0, mockMax: 20.0 },
  ['a2a.gaze.alternating_count']: { key: 'a2a.gaze.alternating_count', label: 'Number of alternating gaze sequences between toy and parent', activity: 'a2', part: 'a2a', kind: 'count', domains: ['sharing'], requires: ['requires_vision'], protocolFeature: 'alternating gaze', scale: null, mockMin: 0.0, mockMax: 6.0 },
  ['a2a.gaze.alternating_rate_per_min']: { key: 'a2a.gaze.alternating_rate_per_min', label: 'Rate of alternating gaze', activity: 'a2', part: 'a2a', kind: 'rate_per_min', domains: ['sharing'], requires: ['requires_vision'], protocolFeature: 'alternating gaze', scale: null, mockMin: 0.0, mockMax: 6.0 },
  ['a2a.reach.count']: { key: 'a2a.reach.count', label: 'Number of reaches toward the toy', activity: 'a2', part: 'a2a', kind: 'count', domains: ['sharing', 'requesting'], requires: ['requires_reaching'], protocolFeature: 'reaching', scale: null, mockMin: 0.0, mockMax: 8.0 },
  ['a2a.reach.latency_first_s']: { key: 'a2a.reach.latency_first_s', label: 'Latency of the first reach', activity: 'a2', part: 'a2a', kind: 'latency_s', domains: ['sharing', 'requesting'], requires: ['requires_reaching'], protocolFeature: 'reaching', scale: null, mockMin: 0.4, mockMax: 12.0 },
  ['a2a.point.count']: { key: 'a2a.point.count', label: 'Number of points', activity: 'a2', part: 'a2a', kind: 'count', domains: ['sharing'], requires: ['requires_pointing'], protocolFeature: 'pointing', scale: null, mockMin: 0.0, mockMax: 5.0 },
  ['a2a.point.latency_first_s']: { key: 'a2a.point.latency_first_s', label: 'Latency of the first point', activity: 'a2', part: 'a2a', kind: 'latency_s', domains: ['sharing'], requires: ['requires_pointing'], protocolFeature: 'pointing', scale: null, mockMin: 0.6, mockMax: 15.0 },
  ['a2a.vocalization.count']: { key: 'a2a.vocalization.count', label: 'Number of vocalizations', activity: 'a2', part: 'a2a', kind: 'count', domains: ['sharing', 'intentionality'], requires: [], protocolFeature: 'vocalization', scale: null, mockMin: 0.0, mockMax: 15.0 },
  ['a2a.vocalization.total_duration_s']: { key: 'a2a.vocalization.total_duration_s', label: 'Total vocalization time', activity: 'a2', part: 'a2a', kind: 'duration_s', domains: ['sharing', 'intentionality'], requires: [], protocolFeature: 'vocalization', scale: null, mockMin: 0.0, mockMax: 20.0 },
  ['a2a.show.count']: { key: 'a2a.show.count', label: 'Number of showing behaviours', activity: 'a2', part: 'a2a', kind: 'count', domains: ['sharing'], requires: ['requires_reaching'], protocolFeature: 'showing', scale: null, mockMin: 0.0, mockMax: 4.0 },
  ['a2a.share.count']: { key: 'a2a.share.count', label: 'Number of sharing or giving behaviours', activity: 'a2', part: 'a2a', kind: 'count', domains: ['sharing'], requires: ['requires_reaching'], protocolFeature: 'sharing', scale: null, mockMin: 0.0, mockMax: 4.0 },
  ['a2b.probe.count']: { key: 'a2b.probe.count', label: 'Number of RJA probes presented by the parent', activity: 'a2', part: 'a2b', kind: 'count', domains: [], requires: [], protocolFeature: 'embedded RJA probe', scale: null, mockMin: 1.0, mockMax: 3.0 },
  ['a2b.gaze_shift.count']: { key: 'a2b.gaze_shift.count', label: 'Number of gaze shifts toward the indicated object', activity: 'a2', part: 'a2b', kind: 'count', domains: ['rja'], requires: ['requires_vision'], protocolFeature: 'gaze shift', scale: null, mockMin: 0.0, mockMax: 3.0 },
  ['a2b.gaze_shift.latency_mean_s']: { key: 'a2b.gaze_shift.latency_mean_s', label: 'Mean latency of gaze shift after the probe', activity: 'a2', part: 'a2b', kind: 'latency_s', domains: ['rja'], requires: ['requires_vision'], protocolFeature: 'response latency', scale: null, mockMin: 0.4, mockMax: 6.0 },
  ['a2b.head_orientation.toward_target_ratio']: { key: 'a2b.head_orientation.toward_target_ratio', label: 'Proportion of probe time with the head oriented toward the indicated object', activity: 'a2', part: 'a2b', kind: 'ratio', domains: ['rja'], requires: [], protocolFeature: 'head orientation', scale: null, mockMin: 0.0, mockMax: 0.8 },
  ['a2b.attention_to_target.success_count']: { key: 'a2b.attention_to_target.success_count', label: 'Number of probes where attention reached the indicated object', activity: 'a2', part: 'a2b', kind: 'count', domains: ['rja'], requires: ['requires_vision'], protocolFeature: 'attention to indicated object', scale: null, mockMin: 0.0, mockMax: 3.0 },
  ['a2b.attention_to_target.success_rate']: { key: 'a2b.attention_to_target.success_rate', label: 'Proportion of probes responded to', activity: 'a2', part: 'a2b', kind: 'ratio', domains: ['rja'], requires: ['requires_vision'], protocolFeature: 'attention to indicated object', scale: null, mockMin: 0.0, mockMax: 1.0 },
  ['a2b.attention_to_target.duration_mean_s']: { key: 'a2b.attention_to_target.duration_mean_s', label: 'Mean duration of attention to the indicated object', activity: 'a2', part: 'a2b', kind: 'duration_s', domains: ['rja'], requires: ['requires_vision'], protocolFeature: 'duration of attention', scale: null, mockMin: 0.0, mockMax: 8.0 },
  ['a2b.return_to_parent.count']: { key: 'a2b.return_to_parent.count', label: 'Number of returns of attention to the parent after the probe', activity: 'a2', part: 'a2b', kind: 'count', domains: ['rja', 'social_engagement'], requires: ['requires_vision'], protocolFeature: 'return of attention to parent', scale: null, mockMin: 0.0, mockMax: 3.0 },
  ['a2b.return_to_parent.latency_mean_s']: { key: 'a2b.return_to_parent.latency_mean_s', label: 'Mean latency of returning attention to the parent', activity: 'a2', part: 'a2b', kind: 'latency_s', domains: ['rja', 'social_engagement'], requires: ['requires_vision'], protocolFeature: 'return of attention to parent', scale: null, mockMin: 0.5, mockMax: 8.0 },
  ['a3.gaze.to_object_count']: { key: 'a3.gaze.to_object_count', label: 'Number of gazes to the desired object', activity: 'a3', part: 'a3', kind: 'count', domains: ['requesting'], requires: ['requires_vision'], protocolFeature: 'gaze to object', scale: null, mockMin: 0.0, mockMax: 14.0 },
  ['a3.gaze.to_object_duration_s']: { key: 'a3.gaze.to_object_duration_s', label: 'Total time gazing at the desired object', activity: 'a3', part: 'a3', kind: 'duration_s', domains: ['requesting'], requires: ['requires_vision'], protocolFeature: 'gaze to object', scale: null, mockMin: 0.0, mockMax: 45.0 },
  ['a3.gaze.to_parent_count']: { key: 'a3.gaze.to_parent_count', label: 'Number of gazes to the parent', activity: 'a3', part: 'a3', kind: 'count', domains: ['requesting', 'intentionality'], requires: ['requires_vision'], protocolFeature: 'gaze to parent', scale: null, mockMin: 0.0, mockMax: 8.0 },
  ['a3.gaze.alternating_count']: { key: 'a3.gaze.alternating_count', label: 'Number of alternating gaze sequences between object and parent', activity: 'a3', part: 'a3', kind: 'count', domains: ['requesting', 'intentionality'], requires: ['requires_vision'], protocolFeature: 'gaze to object, gaze to parent', scale: null, mockMin: 0.0, mockMax: 6.0 },
  ['a3.point.count']: { key: 'a3.point.count', label: 'Number of points toward the desired object', activity: 'a3', part: 'a3', kind: 'count', domains: ['requesting'], requires: ['requires_pointing'], protocolFeature: 'pointing', scale: null, mockMin: 0.0, mockMax: 6.0 },
  ['a3.point.latency_first_s']: { key: 'a3.point.latency_first_s', label: 'Latency of the first point', activity: 'a3', part: 'a3', kind: 'latency_s', domains: ['requesting'], requires: ['requires_pointing'], protocolFeature: 'pointing', scale: null, mockMin: 0.8, mockMax: 20.0 },
  ['a3.reach.count']: { key: 'a3.reach.count', label: 'Number of reaches toward the desired object', activity: 'a3', part: 'a3', kind: 'count', domains: ['requesting'], requires: ['requires_reaching'], protocolFeature: 'reaching', scale: null, mockMin: 0.0, mockMax: 10.0 },
  ['a3.reach.latency_first_s']: { key: 'a3.reach.latency_first_s', label: 'Latency of the first reach', activity: 'a3', part: 'a3', kind: 'latency_s', domains: ['requesting'], requires: ['requires_reaching'], protocolFeature: 'reaching', scale: null, mockMin: 0.3, mockMax: 15.0 },
  ['a3.hand_gesture.count']: { key: 'a3.hand_gesture.count', label: 'Number of other hand gestures', activity: 'a3', part: 'a3', kind: 'count', domains: ['requesting'], requires: ['requires_upper_limb'], protocolFeature: 'hand gesture', scale: null, mockMin: 0.0, mockMax: 6.0 },
  ['a3.vocalization.count']: { key: 'a3.vocalization.count', label: 'Number of vocalizations', activity: 'a3', part: 'a3', kind: 'count', domains: ['requesting', 'intentionality'], requires: [], protocolFeature: 'vocalization', scale: null, mockMin: 0.0, mockMax: 18.0 },
  ['a3.vocalization.total_duration_s']: { key: 'a3.vocalization.total_duration_s', label: 'Total vocalization time', activity: 'a3', part: 'a3', kind: 'duration_s', domains: ['requesting', 'intentionality'], requires: [], protocolFeature: 'vocalization', scale: null, mockMin: 0.0, mockMax: 25.0 },
  ['a3.vocalization.latency_first_s']: { key: 'a3.vocalization.latency_first_s', label: 'Latency of the first vocalization', activity: 'a3', part: 'a3', kind: 'latency_s', domains: ['requesting', 'intentionality'], requires: [], protocolFeature: 'vocalization', scale: null, mockMin: 0.5, mockMax: 20.0 },
  ['a3.movement_toward_object.count']: { key: 'a3.movement_toward_object.count', label: 'Number of whole-body movements toward the object', activity: 'a3', part: 'a3', kind: 'count', domains: ['requesting'], requires: [], protocolFeature: 'movement toward object', scale: null, mockMin: 0.0, mockMax: 6.0 },
  ['a3.request.latency_first_s']: { key: 'a3.request.latency_first_s', label: 'Latency of the first communicative request of any modality', activity: 'a3', part: 'a3', kind: 'latency_s', domains: ['requesting', 'intentionality'], requires: [], protocolFeature: 'request latency', scale: null, mockMin: 0.5, mockMax: 25.0 },
  ['a3.request.repeated_attempts_count']: { key: 'a3.request.repeated_attempts_count', label: 'Number of repeated request attempts', activity: 'a3', part: 'a3', kind: 'count', domains: ['requesting', 'intentionality'], requires: [], protocolFeature: 'repeated attempts', scale: null, mockMin: 0.0, mockMax: 8.0 },
  ['a3.persistence.duration_s']: { key: 'a3.persistence.duration_s', label: 'Total time spent persisting with the request', activity: 'a3', part: 'a3', kind: 'duration_s', domains: ['intentionality'], requires: [], protocolFeature: 'persistence', scale: null, mockMin: 0.0, mockMax: 40.0 },
  ['a3.prompt.level_required']: { key: 'a3.prompt.level_required', label: 'Lowest prompt level at which the child requested', activity: 'a3', part: 'a3', kind: 'ordinal', domains: ['requesting', 'intentionality'], requires: [], protocolFeature: 'response to prompt', scale: 'prompt_level', mockMin: 0.0, mockMax: 3.0 },
  ['a3.prompt.responded']: { key: 'a3.prompt.responded', label: 'Responded after the standardized minimal prompt', activity: 'a3', part: 'a3', kind: 'boolean', domains: ['requesting', 'intentionality'], requires: [], protocolFeature: 'response to prompt', scale: null, mockMin: 0.0, mockMax: 1.0 },
  ['a4a.turns.count']: { key: 'a4a.turns.count', label: 'Number of completed turns', activity: 'a4', part: 'a4a', kind: 'count', domains: ['social_engagement'], requires: [], protocolFeature: 'number of turns', scale: null, mockMin: 0.0, mockMax: 12.0 },
  ['a4a.turns.child_initiated_count']: { key: 'a4a.turns.child_initiated_count', label: 'Number of turns initiated by the child', activity: 'a4', part: 'a4a', kind: 'count', domains: ['social_engagement', 'intentionality'], requires: [], protocolFeature: 'initiation', scale: null, mockMin: 0.0, mockMax: 6.0 },
  ['a4a.turns.child_responded_count']: { key: 'a4a.turns.child_responded_count', label: 'Number of parent turns the child responded to', activity: 'a4', part: 'a4a', kind: 'count', domains: ['social_engagement', 'intentionality'], requires: [], protocolFeature: 'response', scale: null, mockMin: 0.0, mockMax: 10.0 },
  ['a4a.response.latency_mean_s']: { key: 'a4a.response.latency_mean_s', label: 'Mean latency of the child\'s turn response', activity: 'a4', part: 'a4a', kind: 'latency_s', domains: ['social_engagement'], requires: [], protocolFeature: 'response latency', scale: null, mockMin: 0.5, mockMax: 8.0 },
  ['a4a.gaze.to_parent_count']: { key: 'a4a.gaze.to_parent_count', label: 'Number of gazes to the parent during turn-taking', activity: 'a4', part: 'a4a', kind: 'count', domains: ['social_engagement'], requires: ['requires_vision'], protocolFeature: 'gaze', scale: null, mockMin: 0.0, mockMax: 12.0 },
  ['a4a.gaze.to_parent_duration_s']: { key: 'a4a.gaze.to_parent_duration_s', label: 'Total time gazing at the parent during turn-taking', activity: 'a4', part: 'a4a', kind: 'duration_s', domains: ['social_engagement'], requires: ['requires_vision'], protocolFeature: 'gaze', scale: null, mockMin: 0.0, mockMax: 30.0 },
  ['a4a.engagement.duration_s']: { key: 'a4a.engagement.duration_s', label: 'Total time engaged in the turn-taking game', activity: 'a4', part: 'a4a', kind: 'duration_s', domains: ['social_engagement'], requires: [], protocolFeature: 'engagement', scale: null, mockMin: 0.0, mockMax: 70.0 },
  ['a4a.reciprocity.index']: { key: 'a4a.reciprocity.index', label: 'Reciprocity of the exchange', activity: 'a4', part: 'a4a', kind: 'index', domains: ['social_engagement'], requires: [], protocolFeature: 'reciprocity', scale: null, mockMin: 0.0, mockMax: 1.0 },
  ['a4b.demonstration.count']: { key: 'a4b.demonstration.count', label: 'Number of actions demonstrated by the parent', activity: 'a4', part: 'a4b', kind: 'count', domains: [], requires: [], protocolFeature: 'embedded imitation probe', scale: null, mockMin: 2.0, mockMax: 3.0 },
  ['a4b.imitation.any']: { key: 'a4b.imitation.any', label: 'Imitated at least one demonstrated action', activity: 'a4', part: 'a4b', kind: 'boolean', domains: ['imitation'], requires: [], protocolFeature: 'imitation/no imitation', scale: null, mockMin: 0.0, mockMax: 1.0 },
  ['a4b.imitation.attempt_count']: { key: 'a4b.imitation.attempt_count', label: 'Number of imitation attempts', activity: 'a4', part: 'a4b', kind: 'count', domains: ['imitation', 'intentionality'], requires: [], protocolFeature: 'imitation/no imitation', scale: null, mockMin: 0.0, mockMax: 5.0 },
  ['a4b.imitation.success_count']: { key: 'a4b.imitation.success_count', label: 'Number of successful imitations', activity: 'a4', part: 'a4b', kind: 'count', domains: ['imitation'], requires: [], protocolFeature: 'successful imitations', scale: null, mockMin: 0.0, mockMax: 3.0 },
  ['a4b.imitation.success_rate']: { key: 'a4b.imitation.success_rate', label: 'Proportion of demonstrations successfully imitated', activity: 'a4', part: 'a4b', kind: 'ratio', domains: ['imitation'], requires: [], protocolFeature: 'successful imitations', scale: null, mockMin: 0.0, mockMax: 1.0 },
  ['a4b.imitation.latency_mean_s']: { key: 'a4b.imitation.latency_mean_s', label: 'Mean latency of imitation after a demonstration', activity: 'a4', part: 'a4b', kind: 'latency_s', domains: ['imitation'], requires: [], protocolFeature: 'response latency', scale: null, mockMin: 0.6, mockMax: 9.0 },
  ['a4b.imitation.movement_similarity_mean']: { key: 'a4b.imitation.movement_similarity_mean', label: 'Mean similarity of the child\'s movement to the demonstrated movement', activity: 'a4', part: 'a4b', kind: 'similarity', domains: ['imitation'], requires: ['requires_upper_limb'], protocolFeature: 'movement similarity', scale: null, mockMin: 0.0, mockMax: 1.0 },
  ['a4b.imitation.motor_success_count']: { key: 'a4b.imitation.motor_success_count', label: 'Successful motor imitations (clap, tap)', activity: 'a4', part: 'a4b', kind: 'count', domains: ['imitation'], requires: ['requires_upper_limb'], protocolFeature: 'motor imitation', scale: null, mockMin: 0.0, mockMax: 2.0 },
  ['a4b.imitation.object_success_count']: { key: 'a4b.imitation.object_success_count', label: 'Successful object imitations (push car, stack block)', activity: 'a4', part: 'a4b', kind: 'count', domains: ['imitation'], requires: ['requires_reaching'], protocolFeature: 'object imitation', scale: null, mockMin: 0.0, mockMax: 2.0 },
  ['a4b.imitation.gesture_success_count']: { key: 'a4b.imitation.gesture_success_count', label: 'Successful gesture imitations (wave)', activity: 'a4', part: 'a4b', kind: 'count', domains: ['imitation'], requires: ['requires_upper_limb'], protocolFeature: 'gesture imitation', scale: null, mockMin: 0.0, mockMax: 2.0 },
  ['a4b.prompt.level_required']: { key: 'a4b.prompt.level_required', label: 'Lowest prompt level at which the child imitated', activity: 'a4', part: 'a4b', kind: 'ordinal', domains: ['imitation'], requires: [], protocolFeature: 'prompt level', scale: 'prompt_level', mockMin: 0.0, mockMax: 3.0 },
  ['a4b.engagement.duration_s']: { key: 'a4b.engagement.duration_s', label: 'Total time engaged during the imitation probe', activity: 'a4', part: 'a4b', kind: 'duration_s', domains: ['imitation', 'social_engagement'], requires: [], protocolFeature: 'engagement', scale: null, mockMin: 0.0, mockMax: 50.0 },
  ['a5.request.spontaneous_count']: { key: 'a5.request.spontaneous_count', label: 'Number of spontaneous requests', activity: 'a5', part: 'a5', kind: 'count', domains: ['requesting', 'intentionality'], requires: [], protocolFeature: 'spontaneous requests', scale: null, mockMin: 0.0, mockMax: 12.0 },
  ['a5.reach.count']: { key: 'a5.reach.count', label: 'Number of reaches', activity: 'a5', part: 'a5', kind: 'count', domains: ['requesting'], requires: ['requires_reaching'], protocolFeature: 'reaching', scale: null, mockMin: 0.0, mockMax: 20.0 },
  ['a5.point.count']: { key: 'a5.point.count', label: 'Number of points', activity: 'a5', part: 'a5', kind: 'count', domains: ['requesting', 'sharing'], requires: ['requires_pointing'], protocolFeature: 'pointing', scale: null, mockMin: 0.0, mockMax: 10.0 },
  ['a5.gaze.to_object_count']: { key: 'a5.gaze.to_object_count', label: 'Number of object-directed gazes', activity: 'a5', part: 'a5', kind: 'count', domains: ['requesting'], requires: ['requires_vision'], protocolFeature: 'gaze', scale: null, mockMin: 0.0, mockMax: 40.0 },
  ['a5.show.count']: { key: 'a5.show.count', label: 'Number of showing behaviours', activity: 'a5', part: 'a5', kind: 'count', domains: ['sharing'], requires: ['requires_reaching'], protocolFeature: 'showing', scale: null, mockMin: 0.0, mockMax: 8.0 },
  ['a5.share.count']: { key: 'a5.share.count', label: 'Number of sharing or giving behaviours', activity: 'a5', part: 'a5', kind: 'count', domains: ['sharing'], requires: ['requires_reaching'], protocolFeature: 'sharing', scale: null, mockMin: 0.0, mockMax: 8.0 },
  ['a5.direct_attention.count']: { key: 'a5.direct_attention.count', label: 'Number of behaviours directing the adult\'s attention', activity: 'a5', part: 'a5', kind: 'count', domains: ['sharing', 'intentionality'], requires: [], protocolFeature: 'directing adult attention', scale: null, mockMin: 0.0, mockMax: 8.0 },
  ['a5.gaze.alternating_count']: { key: 'a5.gaze.alternating_count', label: 'Number of alternating gaze sequences', activity: 'a5', part: 'a5', kind: 'count', domains: ['sharing'], requires: ['requires_vision'], protocolFeature: 'alternating gaze', scale: null, mockMin: 0.0, mockMax: 12.0 },
  ['a5.rja.response_to_gaze_count']: { key: 'a5.rja.response_to_gaze_count', label: 'Number of responses to the adult\'s gaze', activity: 'a5', part: 'a5', kind: 'count', domains: ['rja'], requires: ['requires_vision'], protocolFeature: 'response to adult gaze', scale: null, mockMin: 0.0, mockMax: 6.0 },
  ['a5.rja.response_to_point_count']: { key: 'a5.rja.response_to_point_count', label: 'Number of responses to the adult\'s pointing', activity: 'a5', part: 'a5', kind: 'count', domains: ['rja'], requires: ['requires_vision'], protocolFeature: 'response to pointing', scale: null, mockMin: 0.0, mockMax: 6.0 },
  ['a5.attention_shift.count']: { key: 'a5.attention_shift.count', label: 'Number of attention shifts', activity: 'a5', part: 'a5', kind: 'count', domains: ['rja'], requires: ['requires_vision'], protocolFeature: 'attention shifts', scale: null, mockMin: 0.0, mockMax: 20.0 },
  ['a5.initiation.count']: { key: 'a5.initiation.count', label: 'Number of communicative initiations', activity: 'a5', part: 'a5', kind: 'count', domains: ['intentionality'], requires: [], protocolFeature: 'initiation', scale: null, mockMin: 0.0, mockMax: 16.0 },
  ['a5.persistence.mean_duration_s']: { key: 'a5.persistence.mean_duration_s', label: 'Mean duration of persistence per communicative attempt', activity: 'a5', part: 'a5', kind: 'duration_s', domains: ['intentionality'], requires: [], protocolFeature: 'persistence', scale: null, mockMin: 0.0, mockMax: 15.0 },
  ['a5.repeated_attempts.count']: { key: 'a5.repeated_attempts.count', label: 'Number of repeated communicative attempts', activity: 'a5', part: 'a5', kind: 'count', domains: ['intentionality'], requires: [], protocolFeature: 'repeated attempts', scale: null, mockMin: 0.0, mockMax: 12.0 },
  ['a5.response.count']: { key: 'a5.response.count', label: 'Number of responses to the parent', activity: 'a5', part: 'a5', kind: 'count', domains: ['intentionality', 'social_engagement'], requires: [], protocolFeature: 'response', scale: null, mockMin: 0.0, mockMax: 20.0 },
  ['a5.repair.count']: { key: 'a5.repair.count', label: 'Number of communication repairs after a failed attempt', activity: 'a5', part: 'a5', kind: 'count', domains: ['intentionality'], requires: [], protocolFeature: 'communication repair', scale: null, mockMin: 0.0, mockMax: 6.0 },
  ['a5.imitation.spontaneous_count']: { key: 'a5.imitation.spontaneous_count', label: 'Number of spontaneous imitations', activity: 'a5', part: 'a5', kind: 'count', domains: ['imitation'], requires: [], protocolFeature: 'spontaneous imitation', scale: null, mockMin: 0.0, mockMax: 6.0 },
  ['a5.imitation.object_count']: { key: 'a5.imitation.object_count', label: 'Number of object imitations', activity: 'a5', part: 'a5', kind: 'count', domains: ['imitation'], requires: ['requires_reaching'], protocolFeature: 'object imitation', scale: null, mockMin: 0.0, mockMax: 5.0 },
  ['a5.imitation.gesture_count']: { key: 'a5.imitation.gesture_count', label: 'Number of gesture imitations', activity: 'a5', part: 'a5', kind: 'count', domains: ['imitation'], requires: ['requires_upper_limb'], protocolFeature: 'gesture imitation', scale: null, mockMin: 0.0, mockMax: 5.0 },
  ['a5.turn_taking.turns_count']: { key: 'a5.turn_taking.turns_count', label: 'Number of turn-taking exchanges', activity: 'a5', part: 'a5', kind: 'count', domains: ['social_engagement'], requires: [], protocolFeature: 'turn-taking', scale: null, mockMin: 0.0, mockMax: 18.0 },
  ['a5.shared_engagement.duration_s']: { key: 'a5.shared_engagement.duration_s', label: 'Total time in shared engagement', activity: 'a5', part: 'a5', kind: 'duration_s', domains: ['social_engagement'], requires: [], protocolFeature: 'shared engagement', scale: null, mockMin: 0.0, mockMax: 140.0 },
  ['a5.social_gaze.count']: { key: 'a5.social_gaze.count', label: 'Number of social gazes to the parent', activity: 'a5', part: 'a5', kind: 'count', domains: ['social_engagement'], requires: ['requires_vision'], protocolFeature: 'social gaze', scale: null, mockMin: 0.0, mockMax: 25.0 },
  ['a5.social_gaze.duration_s']: { key: 'a5.social_gaze.duration_s', label: 'Total time in social gaze', activity: 'a5', part: 'a5', kind: 'duration_s', domains: ['social_engagement'], requires: ['requires_vision'], protocolFeature: 'social gaze', scale: null, mockMin: 0.0, mockMax: 60.0 },
  ['a5.reciprocity.index']: { key: 'a5.reciprocity.index', label: 'Reciprocity of the interaction', activity: 'a5', part: 'a5', kind: 'index', domains: ['social_engagement'], requires: [], protocolFeature: 'reciprocity', scale: null, mockMin: 0.0, mockMax: 1.0 },
  ['a5.vocalization.count']: { key: 'a5.vocalization.count', label: 'Number of vocalizations', activity: 'a5', part: 'a5', kind: 'count', domains: ['intentionality', 'social_engagement'], requires: [], protocolFeature: 'vocalization frequency', scale: null, mockMin: 0.0, mockMax: 60.0 },
  ['a5.vocalization.total_duration_s']: { key: 'a5.vocalization.total_duration_s', label: 'Total vocalization time', activity: 'a5', part: 'a5', kind: 'duration_s', domains: ['intentionality', 'social_engagement'], requires: [], protocolFeature: 'vocalization duration', scale: null, mockMin: 0.0, mockMax: 70.0 },
  ['a5.vocalization.mean_duration_s']: { key: 'a5.vocalization.mean_duration_s', label: 'Mean vocalization duration', activity: 'a5', part: 'a5', kind: 'duration_s', domains: ['intentionality'], requires: [], protocolFeature: 'vocalization duration', scale: null, mockMin: 0.0, mockMax: 2.5 },
  ['a5.response_vocalization.count']: { key: 'a5.response_vocalization.count', label: 'Number of vocalizations produced in response to the parent', activity: 'a5', part: 'a5', kind: 'count', domains: ['intentionality', 'social_engagement'], requires: [], protocolFeature: 'response vocalization', scale: null, mockMin: 0.0, mockMax: 25.0 },
  ['a5.speech_like.count']: { key: 'a5.speech_like.count', label: 'Number of speech-like productions', activity: 'a5', part: 'a5', kind: 'count', domains: ['intentionality'], requires: [], protocolFeature: 'speech-like productions', scale: null, mockMin: 0.0, mockMax: 20.0 },
  ['a5.speech_like.ratio']: { key: 'a5.speech_like.ratio', label: 'Proportion of vocalizations that were speech-like', activity: 'a5', part: 'a5', kind: 'ratio', domains: ['intentionality'], requires: [], protocolFeature: 'speech-like productions', scale: null, mockMin: 0.0, mockMax: 1.0 },
} as const;

/** Semantic colour token per status value, so status colouring is consistent everywhere. */
export const STATUS_COLOR_TOKENS: Readonly<Record<string, string>> = {
  ['participant_status.active']: 'status-active',
  ['participant_status.withdrawn']: 'status-withdrawn',
  ['video_status.uploaded']: 'status-neutral',
  ['video_status.qc_pending']: 'status-pending',
  ['video_status.qc_failed']: 'status-error',
  ['video_status.processing']: 'status-progress',
  ['video_status.processed']: 'status-success',
  ['video_status.error']: 'status-error',
  ['video_status.rerecord_requested']: 'status-warning',
  ['uploaded_via.mobile']: 'status-neutral',
  ['uploaded_via.web']: 'status-neutral',
  ['rating_source.slp']: 'source-slp',
  ['rating_source.ai']: 'source-ai',
  ['job_status.queued']: 'status-pending',
  ['job_status.running']: 'status-progress',
  ['job_status.succeeded']: 'status-success',
  ['job_status.failed']: 'status-error',
  ['job_status.cancelled']: 'status-neutral',
  ['job_stage.qc']: 'status-neutral',
  ['job_stage.detect']: 'status-neutral',
  ['job_stage.profile']: 'status-neutral',
  ['job_stage.report_refresh']: 'status-neutral',
  ['notification_type.rerecord']: 'status-warning',
  ['notification_type.followup_due']: 'status-pending',
  ['notification_type.report_ready']: 'status-success',
  ['notification_type.upload_received']: 'status-neutral',
  ['audit_action.login']: 'status-neutral',
  ['audit_action.login_failed']: 'status-neutral',
  ['audit_action.identity_read']: 'status-neutral',
  ['audit_action.identity_write']: 'status-neutral',
  ['audit_action.video_view']: 'status-neutral',
  ['audit_action.video_download']: 'status-neutral',
  ['audit_action.report_generate']: 'status-neutral',
  ['audit_action.report_view']: 'status-neutral',
  ['audit_action.consent_give']: 'status-neutral',
  ['audit_action.consent_withdraw']: 'status-neutral',
  ['audit_action.participant_withdraw']: 'status-neutral',
  ['audit_action.rating_create']: 'status-neutral',
  ['audit_action.rating_edit']: 'status-neutral',
  ['audit_action.overall_level_create']: 'status-neutral',
  ['audit_action.overall_level_edit']: 'status-neutral',
  ['audit_action.baseline_create']: 'status-neutral',
  ['audit_action.baseline_edit']: 'status-neutral',
  ['audit_action.rerecord_request']: 'status-neutral',
  ['audit_action.analysis_trigger']: 'status-neutral',
  ['audit_action.user_create']: 'status-neutral',
  ['audit_action.user_update']: 'status-neutral',
  ['audit_action.user_deactivate']: 'status-neutral',
  ['audit_action.password_reset']: 'status-neutral',
  ['audit_action.retention_purge']: 'status-neutral',
  ['audit_action.settings_change']: 'status-neutral',
  ['unrated_reason.masked']: 'status-neutral',
  ['unrated_reason.insufficient_evidence']: 'status-pending',
} as const;

/** Translatable message keys, mirrored from the spec i18n inventory. */
export type MessageKey = string;
