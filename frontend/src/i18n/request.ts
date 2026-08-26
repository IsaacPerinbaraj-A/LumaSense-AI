/**
 * next-intl request configuration.
 *
 * Messages are the catalogues generated from `packages/shared/spec`, so every
 * clinical string the UI renders is the one the clinical model declares — and the
 * Tamil is the reviewed catalogue, not a second vocabulary invented in the web
 * app. UI chrome with no clinical meaning lives under `ui.*` in `./ui`.
 *
 * The catalogues are **flat** by construction: the codegen emits dotted keys so
 * a missing translation is a one-line diff. next-intl reads `.` as a namespace
 * separator and rejects it inside a key, so they are nested here on the way in.
 * Nesting at the boundary keeps the generated artifact diffable and next-intl
 * happy at the same time.
 */
import { getRequestConfig } from 'next-intl/server';
import { cookies } from 'next/headers';

import clinicalEn from '@shared/i18n/en.json';
import clinicalTa from '@shared/i18n/ta.json';

import { LOCALE_COOKIE, resolveLocale } from './routing';
import { UI_MESSAGES } from './ui';

const CLINICAL: Record<string, Record<string, string>> = {
  en: clinicalEn,
  ta: clinicalTa,
};

interface MessageTree {
  [key: string]: string | MessageTree;
}

/**
 * Turn `{"a.b.c": "x"}` into `{a: {b: {c: "x"}}}`.
 *
 * Throws on a collision — a key that is both a leaf and a branch — rather than
 * letting one message silently overwrite a whole subtree. That would show up on
 * screen as a missing clinical string, which is exactly the failure this whole
 * single-source-of-truth arrangement exists to prevent.
 */
function nest(flat: Record<string, string>): MessageTree {
  const root: MessageTree = {};

  for (const [dotted, value] of Object.entries(flat)) {
    const parts = dotted.split('.');
    const leaf = parts.pop();
    if (leaf === undefined) continue;

    let node = root;
    for (const part of parts) {
      const existing = node[part];
      if (typeof existing === 'string') {
        throw new Error(
          `i18n key collision: "${dotted}" needs "${part}" to be a namespace, ` +
            'but another message already claims it as a value',
        );
      }
      if (existing === undefined) {
        node[part] = {};
      }
      node = node[part] as MessageTree;
    }

    if (typeof node[leaf] === 'object') {
      throw new Error(
        `i18n key collision: "${dotted}" is a value, but another message uses it as a namespace`,
      );
    }
    node[leaf] = value;
  }

  return root;
}

export default getRequestConfig(async () => {
  // Async since Next 15.
  const store = await cookies();
  const locale = resolveLocale(store.get(LOCALE_COOKIE)?.value);

  const messages = nest({
    ...CLINICAL[locale],
    ...UI_MESSAGES[locale],
  });

  return {
    locale,
    messages,
    // A missing key is a bug, not a fallback. Surfacing it in development is how
    // it gets fixed before a clinician sees a raw key on screen.
    onError(error) {
      if (process.env.NODE_ENV === 'development') {
        console.error('[i18n]', error.message);
      }
    },
    getMessageFallback({ key }) {
      return process.env.NODE_ENV === 'development' ? `[${key}]` : '';
    },
  };
});
