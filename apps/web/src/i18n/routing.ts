/**
 * Locale routing (build spec Section 6: EN/TA switcher).
 *
 * Locales come from the shared spec rather than being restated here, so adding a
 * language is one edit to `packages/shared/spec/meta.json` plus a codegen run.
 */
import { LOCALES, DEFAULT_LOCALE, type Locale } from '@lumasense/shared';

export const locales = LOCALES;
export const defaultLocale = DEFAULT_LOCALE as Locale;

/** Cookie the chosen locale is remembered in. */
export const LOCALE_COOKIE = 'lumasense_locale';

/**
 * Narrow an untrusted string to a supported locale.
 *
 * Anything unrecognised falls back to the default. The locale reaches this
 * function from a cookie and from user input, so it is never trusted to index
 * the message catalogue directly.
 */
export function resolveLocale(candidate: string | undefined | null): Locale {
  return locales.includes(candidate as Locale) ? (candidate as Locale) : defaultLocale;
}

/** Whether a locale needs the Tamil font stack and looser line height. */
export function isComplexScript(locale: Locale): boolean {
  return locale === 'ta';
}
