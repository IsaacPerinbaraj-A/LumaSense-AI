/**
 * Bridge from the clinical spec's `color_token` values to CSS custom properties.
 *
 * Build spec Section 6 requires consistent status colour coding across the whole
 * application. That is only real if there is exactly one place a token becomes a
 * colour — this file — and if a token the spec declares but the stylesheet forgot
 * is caught rather than silently rendered as transparent.
 *
 * `KNOWN_TOKENS` is asserted against the generated `STATUS_COLOR_TOKENS` by a
 * test, so adding a status to `packages/shared/spec` without giving it a colour
 * fails the build instead of shipping an invisible chip.
 */
import { DOMAIN_KEYS, DOMAINS, STATUS_COLOR_TOKENS, type DomainKey } from '@lumasense/shared';

/** Every colour token the stylesheet defines a background and foreground for. */
export const KNOWN_TOKENS = [
  'status-neutral',
  'status-active',
  'status-withdrawn',
  'status-pending',
  'status-progress',
  'status-success',
  'status-warning',
  'status-error',
  'source-slp',
  'source-ai',
  'rating-0',
  'rating-1',
  'rating-2',
  'rating-3',
  'level-1',
  'level-2',
  'level-3',
  'level-4',
  'level-5',
  'prompt-0',
  'prompt-1',
  'prompt-2',
  'prompt-3',
  'confidence-low',
  'confidence-moderate',
  'confidence-high',
] as const;

export type ColorToken = (typeof KNOWN_TOKENS)[number];

const KNOWN = new Set<string>(KNOWN_TOKENS);

/**
 * Whether a token has a colour defined.
 *
 * Exported so tests can assert the spec and the stylesheet agree.
 */
export function isKnownToken(token: string): token is ColorToken {
  return KNOWN.has(token);
}

/**
 * Inline style for a chip carrying a clinical token.
 *
 * Returns the neutral style for an unknown token rather than throwing: a missing
 * colour must never blank out a clinical value on screen. The test catches the
 * mismatch at build time, which is the right place to fail.
 */
export function tokenStyle(token: string): React.CSSProperties {
  const resolved = isKnownToken(token) ? token : 'status-neutral';
  return {
    backgroundColor: `hsl(var(--${resolved}-bg))`,
    color: `hsl(var(--${resolved}-fg))`,
  };
}

/** The colour token for one status value, from the generated spec mirror. */
export function statusToken(enumKey: string, valueKey: string): string {
  return STATUS_COLOR_TOKENS[`${enumKey}.${valueKey}`] ?? 'status-neutral';
}

/** Inline style for a status chip. */
export function statusStyle(enumKey: string, valueKey: string): React.CSSProperties {
  return tokenStyle(statusToken(enumKey, valueKey));
}

/** The line colour for one communication domain, for charts and legends. */
export function domainColor(domain: DomainKey): string {
  return `hsl(var(--${DOMAINS[domain].colorToken}))`;
}

/** Domain colours in canonical order, for chart series. */
export const DOMAIN_COLORS: readonly string[] = DOMAIN_KEYS.map((domain) => domainColor(domain));

/**
 * Style for a value the child could not physically demonstrate.
 *
 * Deliberately neutral and bordered rather than red. Build spec 2.6: a masked
 * behaviour is not a deficit, and styling it as an error would communicate the
 * opposite of what the safeguard exists to say.
 */
export const MASKED_STYLE: React.CSSProperties = {
  backgroundColor: 'hsl(var(--masked-bg))',
  color: 'hsl(var(--masked-fg))',
  borderColor: 'hsl(var(--masked-border))',
};
