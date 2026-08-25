/**
 * Tests for the colour-token bridge and the message catalogues.
 *
 * These are consistency guards between the clinical spec and the web app. Build
 * spec Section 6 requires consistent status colouring and Section 9 forbids
 * hardcoded strings; both are only real if adding a status or a string to the
 * spec without giving it a colour or a translation fails the build.
 */
import { describe, expect, it } from 'vitest';

import { DOMAINS, DOMAIN_KEYS, SCALES, STATUS_COLOR_TOKENS } from '@lumasense/shared';

import clinicalEn from '@shared/i18n/en.json';
import clinicalTa from '@shared/i18n/ta.json';

import { UI_MESSAGES } from '@/i18n/ui';
import { KNOWN_TOKENS, isKnownToken } from './tokens';

describe('colour tokens', () => {
  it('defines a colour for every status the clinical spec declares', () => {
    const missing = [...new Set(Object.values(STATUS_COLOR_TOKENS))].filter(
      (token) => !isKnownToken(token),
    );
    expect(
      missing,
      `statuses.json declares colour tokens the stylesheet has no colour for`,
    ).toEqual([]);
  });

  it('defines a colour for every value of every rating scale', () => {
    const missing: string[] = [];
    for (const scale of Object.values(SCALES)) {
      for (const value of scale.values) {
        if (!isKnownToken(value.colorToken)) missing.push(`${scale.key}.${value.key}`);
      }
    }
    expect(missing).toEqual([]);
  });

  it('gives each of the six domains its own colour', () => {
    const colours = DOMAIN_KEYS.map((domain) => DOMAINS[domain].colorToken);
    expect(new Set(colours).size).toBe(DOMAIN_KEYS.length);
  });

  it('has no unused tokens, so the stylesheet does not drift ahead of the spec', () => {
    const used = new Set<string>(Object.values(STATUS_COLOR_TOKENS));
    for (const scale of Object.values(SCALES)) {
      for (const value of scale.values) used.add(value.colorToken);
    }
    const orphans = KNOWN_TOKENS.filter((token) => !used.has(token));
    expect(orphans, 'the stylesheet defines colours nothing in the spec asks for').toEqual([]);
  });
});

describe('message catalogues', () => {
  const en = clinicalEn as Record<string, string>;
  const ta = clinicalTa as Record<string, string>;

  it('covers exactly the same clinical keys in both locales', () => {
    expect(Object.keys(ta).sort()).toEqual(Object.keys(en).sort());
  });

  it('covers exactly the same UI keys in both locales', () => {
    const uiEn = Object.keys(UI_MESSAGES['en'] ?? {}).sort();
    const uiTa = Object.keys(UI_MESSAGES['ta'] ?? {}).sort();
    expect(uiTa).toEqual(uiEn);
  });

  it('has no blank message in either locale', () => {
    const blank = [
      ...Object.entries(en)
        .filter(([, value]) => value.trim().length === 0)
        .map(([k]) => `en:${k}`),
      ...Object.entries(ta)
        .filter(([, value]) => value.trim().length === 0)
        .map(([k]) => `ta:${k}`),
    ];
    expect(blank).toEqual([]);
  });

  it('renders the verbatim clinical wording exactly (build spec 2.6, 2.9, 2.10, 2.11)', () => {
    expect(en['wording.disclaimer']).toBe(
      'Decision support — not a replacement for clinical assessment.',
    );
    expect(en['wording.intervention_priorities_title']).toBe(
      'Suggested intervention priorities for SLP review',
    );
    expect(en['wording.rerecord_message']).toBe('Please record this activity again.');
    expect(en['wording.not_physically_demonstrable']).toBe('Not physically demonstrable');
  });

  it('actually translates the clinical catalogue into Tamil', () => {
    // Guards against a catalogue that silently fell back to English.
    const tamilScript = Object.values(ta).filter((value) => /[஀-௿]/u.test(value));
    expect(tamilScript.length / Object.keys(ta).length).toBeGreaterThan(0.85);
  });

  it('nests without a key collision, as next-intl requires', () => {
    // next-intl reads "." as a namespace separator, so a key that is both a leaf
    // and a branch would silently drop a whole subtree of clinical strings.
    const leaves = new Set(Object.keys(en));
    const branches = new Set<string>();
    for (const key of leaves) {
      const parts = key.split('.');
      for (let i = 1; i < parts.length; i += 1) {
        branches.add(parts.slice(0, i).join('.'));
      }
    }
    const collisions = [...leaves].filter((key) => branches.has(key));
    expect(collisions).toEqual([]);
  });
});
