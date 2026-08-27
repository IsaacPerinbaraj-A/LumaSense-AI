'use client';

/**
 * The EN/TA control for the public page.
 *
 * `components/layout/locale-switcher.tsx` is the right control inside the
 * application: one button that names the *other* language, with its text label
 * hidden below `sm` because the shell header is crowded on a phone. On the
 * landing page that trade is wrong twice over. A visitor arrives with no idea
 * what a globe glyph will do to a page they have not read yet, and the device
 * they arrive on is a phone — the exact width at which that label disappears.
 *
 * So this control names both languages, as visible text, at every width. It can
 * afford to: `ui.shell.languageEnglish` and `ui.shell.languageTamil` are the
 * languages' own endonyms and are identical in both catalogues, so "English" and
 * "தமிழ்" read correctly whichever language the page is currently in. A reader
 * who cannot read the page can still find their own language written in it.
 *
 * The switch itself is the shell's: the locale is a cookie and the page is
 * re-rendered, because next-intl resolves messages on the server and a
 * client-side swap would leave server-rendered strings in the old language.
 */
import { Languages } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useRouter } from 'next/navigation';
import { useTransition } from 'react';

import { LOCALE_COOKIE, locales } from '@/i18n/routing';
import { cn } from '@/lib/utils';
import type { Locale } from '@lumasense/shared';

export function LanguageChoice(): React.JSX.Element {
  const t = useTranslations();
  const current = useLocale();
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  function choose(next: Locale): void {
    if (next === current) return;
    // A year, SameSite=Lax: a language preference is not sensitive, but it should
    // not ride along on cross-site requests either.
    document.cookie = `${LOCALE_COOKIE}=${next}; path=/; max-age=31536000; SameSite=Lax`;
    startTransition(() => {
      router.refresh();
    });
  }

  return (
    <div
      role="group"
      aria-label={t('ui.shell.language')}
      className="inline-flex items-center gap-1 rounded-lg border bg-card p-1"
    >
      <Languages className="mx-1 h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
      {locales.map((code) => {
        const active = code === current;
        return (
          <button
            key={code}
            type="button"
            // The endonym is in its own language whatever the page is set to, so
            // the element says so and a screen reader switches voice for it.
            lang={code}
            aria-pressed={active}
            disabled={pending}
            onClick={() => {
              choose(code);
            }}
            className={cn(
              // 40px tall: the floor for a touch target, and this is a control a
              // parent reaches for on a phone before anything else on the page.
              'h-10 rounded-md px-3 text-sm font-medium transition-colors disabled:opacity-60',
              active
                ? 'bg-primary text-primary-foreground'
                : 'text-muted-foreground hover:bg-accent hover:text-accent-foreground',
            )}
          >
            {code === 'ta' ? t('ui.shell.languageTamil') : t('ui.shell.languageEnglish')}
          </button>
        );
      })}
    </div>
  );
}
