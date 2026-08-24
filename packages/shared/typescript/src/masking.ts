/**
 * Capability masking - the motor and sensory safeguard (build spec 2.6).
 *
 * Mirrors `lumasense_shared.masking` in Python, value for value. The web app needs
 * it to decide when to render "Not physically demonstrable" instead of a rating,
 * and to explain which flag caused it.
 *
 * A behaviour whose capability flag is not satisfied is MASKED: excluded from
 * features and from profiling, **never scored zero**. `null` means masked; `0`
 * means the behaviour was scoreable and observed zero times. Nothing in the UI
 * may conflate them.
 */

import {
  CAPABILITY_FLAGS,
  CAPABILITY_TAGS,
  DOMAIN_KEYS,
  FEATURES,
  NOT_PHYSICALLY_DEMONSTRABLE,
  type CapabilityFlagKey,
  type CapabilityTagKey,
  type DomainKey,
} from './generated/constants';

/** A behavioural feature value; `null` means masked, never zero. */
export type FeatureValue = number | boolean | null;

/** The six capability flags for one participant (build spec 2.6). */
export interface CapabilityProfile {
  readonly pointing_possible: boolean;
  readonly reaching_possible: boolean;
  /** Inverted polarity: this flag masks when **true**. */
  readonly upper_limb_restricted: boolean;
  readonly vision_adequate: boolean;
  readonly hearing_adequate: boolean;
  /** Context only. Never masks anything. */
  readonly uses_aac: boolean;
}

/** The profile in which nothing is masked, built from the spec defaults. */
export function permissiveProfile(): CapabilityProfile {
  return {
    pointing_possible: CAPABILITY_FLAGS.pointing_possible.defaultValue,
    reaching_possible: CAPABILITY_FLAGS.reaching_possible.defaultValue,
    upper_limb_restricted: CAPABILITY_FLAGS.upper_limb_restricted.defaultValue,
    vision_adequate: CAPABILITY_FLAGS.vision_adequate.defaultValue,
    hearing_adequate: CAPABILITY_FLAGS.hearing_adequate.defaultValue,
    uses_aac: CAPABILITY_FLAGS.uses_aac.defaultValue,
  };
}

/** Return the flags that stop `profile` from satisfying `tag`. Empty means satisfied. */
export function unmetConditions(
  tag: CapabilityTagKey,
  profile: CapabilityProfile,
): readonly CapabilityFlagKey[] {
  return CAPABILITY_TAGS[tag].conditions
    .filter((condition) => profile[condition.flag] !== condition.mustBe)
    .map((condition) => condition.flag);
}

/** Whether every condition of `tag` holds for `profile`. */
export function satisfies(tag: CapabilityTagKey, profile: CapabilityProfile): boolean {
  return unmetConditions(tag, profile).length === 0;
}

/**
 * Return the capability flags that mask `featureKey`, in canonical flag order.
 *
 * @throws if `featureKey` is not declared in feature schema v1.
 */
export function blockingFlags(
  featureKey: string,
  profile: CapabilityProfile,
): readonly CapabilityFlagKey[] {
  const feature = FEATURES[featureKey];
  if (feature === undefined) {
    throw new Error(`undeclared feature key: ${featureKey}`);
  }
  const blocking = new Set<CapabilityFlagKey>();
  for (const tag of feature.requires) {
    for (const flag of unmetConditions(tag, profile)) {
      blocking.add(flag);
    }
  }
  return [...blocking].sort((a, b) => CAPABILITY_FLAGS[a].order - CAPABILITY_FLAGS[b].order);
}

/** Whether `featureKey` can be scored for a child with this profile. */
export function isScoreable(featureKey: string, profile: CapabilityProfile): boolean {
  return blockingFlags(featureKey, profile).length === 0;
}

/** Feature keys contributing to `domain` that this child can physically demonstrate. */
export function scoreableFeaturesForDomain(
  domain: DomainKey,
  profile: CapabilityProfile,
): readonly string[] {
  return Object.keys(FEATURES).filter(
    (key) => FEATURES[key]?.domains.includes(domain) === true && isScoreable(key, profile),
  );
}

/**
 * Whether any feature contributing to `domain` survives masking.
 *
 * A domain with no scoreable features must be shown as "Not physically
 * demonstrable" rather than rated.
 */
export function isDomainScoreable(domain: DomainKey, profile: CapabilityProfile): boolean {
  return scoreableFeaturesForDomain(domain, profile).length > 0;
}

/** Domains that cannot be rated at all for this child, in canonical order. */
export function maskedDomains(profile: CapabilityProfile): readonly DomainKey[] {
  return DOMAIN_KEYS.filter((domain) => !isDomainScoreable(domain, profile));
}

/**
 * Render capability flags as a plain-language reason for masking.
 *
 * Uses each flag's `maskedReason`, not its label. The labels are phrased
 * positively - "Pointing is physically possible" - which reads as a
 * contradiction when given as the reason a feature was excluded. The masked
 * reason states the physical limitation, and never implies absent, unobserved or
 * reduced communication (build spec 2.6).
 */
export function describeMaskedFlags(flags: readonly CapabilityFlagKey[]): string {
  const reasons = flags.map(
    (flag) => CAPABILITY_FLAGS[flag].maskedReason ?? CAPABILITY_FLAGS[flag].label,
  );
  if (reasons.length === 0) return '';
  if (reasons.length === 1) return reasons[0] ?? '';
  return `${reasons.slice(0, -1).join(', ')} and ${reasons[reasons.length - 1] ?? ''}`;
}

/**
 * The verbatim label shown wherever a behaviour is masked (build spec 2.6).
 *
 * Re-exported here so UI code reaches for masking helpers and the correct label
 * from the same module and cannot drift onto an ad-hoc string.
 */
export const MASKED_LABEL = NOT_PHYSICALLY_DEMONSTRABLE;
