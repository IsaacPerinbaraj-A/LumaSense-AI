/**
 * The P4 clinical contract.
 *
 * Kept beside `types.ts` rather than inside it: that file is the P8 Section 5
 * contract, and mixing the two would blur which shapes predate the API and
 * which were generated from it. `parity.ts` holds both to the schema.
 */
import type {
  CapabilityFlagKey,
  DomainKey,
  ParticipantGroupKey,
  RatingSource,
  TimepointKey,
  UnratedReason,
} from '@lumasense/shared';

/** A recorded domain rating. Either a rating or a reason — never both. */
export interface DomainRatingEntry {
  domain: DomainKey;
  rating: number | null;
  unrated_reason: UnratedReason | null;
  source: RatingSource;
  rated_by: string | null;
  rated_at: string | null;
  notes: string | null;
}

/** One domain's rating as an SLP submits it. */
export interface DomainRatingInput {
  domain: DomainKey;
  rating: number | null;
  unrated_reason: UnratedReason | null;
  notes?: string | null;
}

/**
 * How much evidence survives masking for one domain.
 *
 * `fully_masked` and `would_be_unrated_as` are distinct on purpose. A domain
 * with nothing left is not physically demonstrable; a domain with too little
 * left was simply not captured well enough, and a re-record can fix it.
 */
export interface DomainEvidenceInfo {
  domain: DomainKey;
  total_features: number;
  available_features: number;
  coverage: number;
  fully_masked: boolean;
  sufficient_for_automatic_rating: boolean;
  would_be_unrated_as: UnratedReason | null;
  masked_by: CapabilityFlagKey[];
}

export interface OverallLevelEntry {
  level: number;
  source: RatingSource;
  rated_by: string | null;
  rated_at: string | null;
  rationale: string | null;
}

export interface RatingsAtTimepoint {
  timepoint: TimepointKey;
  ratings: DomainRatingEntry[];
  overall_level: number | null;
  overall_source: RatingSource | null;
  rated_at: string | null;
}

export interface ParticipantRatings {
  participant_code: string;
  timepoints: RatingsAtTimepoint[];
  evidence: DomainEvidenceInfo[];
}

export interface FollowUpEntry {
  participant_code: string;
  timepoint: TimepointKey;
  due_on: string;
  completed_at: string | null;
  overdue: boolean;
  days_until_due: number;
}

export interface CapabilityFlagsInput {
  pointing_possible: boolean;
  reaching_possible: boolean;
  upper_limb_restricted: boolean;
  vision_adequate: boolean;
  hearing_adequate: boolean;
  uses_aac: boolean;
}

/** A new enrolment. Identity, consent and baseline arrive together. */
export interface ParticipantCreate {
  participant_code: string;
  group: ParticipantGroupKey;
  dob_month_year: string;
  enrolled_on?: string | null;
  identity: {
    child_name: string;
    guardian_name: string;
    guardian_phone?: string | null;
    guardian_email?: string | null;
    date_of_birth?: string | null;
    address?: string | null;
  };
  consent: {
    consent_version: string;
    given_by: string;
    given_at?: string | null;
  };
  baseline?: {
    age_months: number;
    developmental_level: string;
    motor_status: string;
    upper_limb_functional_status: string;
    hearing_status: string;
    vision_status: string;
    current_communication_mode: string[];
    aac_use_access: string;
    capability_flags: CapabilityFlagsInput;
  } | null;
}

/** A user account, as the admin screens show it. */
export interface UserSummary {
  id: string;
  email: string;
  name: string;
  role: string;
  active: boolean;
  last_login_at: string | null;
  created_at: string;
}

/** The response to requesting analysis: queued, not finished. */
export interface AnalysisAccepted {
  video_id: string;
  correlation_id: string;
  stages: string[];
  mode: string;
}
