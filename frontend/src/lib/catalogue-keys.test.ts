/**
 * Every clinical string key the interface asks for must exist in the catalogue.
 *
 * This was written because one did not. The participant badge asked for
 * `status.participant.active.label`, the catalogue holds
 * `status.participant_status.active.label`, and the interface rendered the raw
 * key next to a child's participant code:
 *
 *     MUL-0001  status.participant.active.label
 *
 * Nothing failed. Not the type checker, not the build, not a test — a missing
 * translation falls back to the key, which is the right default (a visible
 * `status.participant.active.label` gets reported and fixed; a blank space does
 * not) but only if someone is looking.
 *
 * So this looks. It reads the source rather than rendering components,
 * because the bug is in the *key* being constructed, not in any component's
 * behaviour, and a render test would have to guess which states to exercise.
 */

import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { describe, expect, it } from 'vitest';

import en from '../../../shared/generated/i18n/en.json';

const SOURCE_ROOT = fileURLToPath(new URL('../', import.meta.url));

const catalogue = en as Record<string, string>;

/** Every `status.<group>.` prefix the catalogue defines. */
const STATUS_GROUPS = new Set(
  Object.keys(catalogue)
    .filter((key) => key.startsWith('status.'))
    .map((key) => key.split('.')[1]),
);

/** Recursively collect every TypeScript source file, tests excluded. */
function sourceFiles(directory: string): string[] {
  const found: string[] = [];
  for (const entry of readdirSync(directory)) {
    const path = join(directory, entry);
    if (statSync(path).isDirectory()) {
      found.push(...sourceFiles(path));
    } else if (/\.tsx?$/.test(entry) && !entry.includes('.test.')) {
      found.push(path);
    }
  }
  return found;
}

const SOURCES = sourceFiles(SOURCE_ROOT).map((path) => ({
  path,
  text: readFileSync(path, 'utf-8'),
}));

describe('clinical string keys', () => {
  it('finds source files to check', () => {
    // Guards the guard: a broken glob would make every assertion below pass by
    // examining nothing at all.
    expect(SOURCES.length).toBeGreaterThan(20);
  });

  it('every interpolated status group exists in the catalogue', () => {
    const missing: string[] = [];

    for (const { path, text } of SOURCES) {
      for (const match of text.matchAll(/status\.([a-z_]+)\.\$\{/g)) {
        const group = match[1];
        if (group !== undefined && !STATUS_GROUPS.has(group)) {
          missing.push(`${path}: status.${group}.*`);
        }
      }
    }

    expect(missing).toEqual([]);
  });

  it('every enumKey passed to a status chip exists in the catalogue', () => {
    const missing: string[] = [];

    for (const { path, text } of SOURCES) {
      for (const match of text.matchAll(/enumKey="([a-z_]+)"/g)) {
        const group = match[1];
        if (group !== undefined && !STATUS_GROUPS.has(group)) {
          missing.push(`${path}: enumKey="${group}"`);
        }
      }
    }

    expect(missing).toEqual([]);
  });

  it('every fully-literal clinical key exists in the catalogue', () => {
    // Keys built by interpolation are covered above by their group. These are
    // the ones written out in full, where the whole key can be checked.
    const missing: string[] = [];
    const clinicalPrefixes = /^(status|domain|scale|activity|capability_flag|timepoint)\./;

    for (const { path, text } of SOURCES) {
      for (const match of text.matchAll(/t\('([a-z_]+(?:\.[a-z_0-9]+)+)'\)/g)) {
        const key = match[1];
        if (key !== undefined && clinicalPrefixes.test(key) && catalogue[key] === undefined) {
          missing.push(`${path}: ${key}`);
        }
      }
    }

    expect(missing).toEqual([]);
  });
});
