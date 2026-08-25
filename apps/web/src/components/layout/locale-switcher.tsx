'use client';

/**
 * EN/TA switcher (build spec Section 6).
 *
 * The locale is stored in a cookie and the page reloaded, rather than swapped
 * client-side. next-intl resolves messages on the server, and a reload is the
 * honest way to re-resolve them - a client-side swap would leave server-rendered
 * strings in the previous language until the next navigation.
 */
import { Languages } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useRouter } from 'next/navigation';
import { useTransition } from 'react';

import { Button } from '@/components/ui/button';
import { LOCALE_COOKIE, locales } from '@/i18n/routing';

export function LocaleSwitcher(): React.JSX.Element {
  const t = useTranslations();
  const locale = useLocale();
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  function switchTo(next: string): void {
    // A year, SameSite=Lax: a language preference is not sensitive, but it should
    // not ride along on cross-site requests either.
    document.cookie = `${LOCALE_COOKIE}=${next}; path=/; max-age=31536000; SameSite=Lax`;
    startTransition(() => {
      router.refresh();
    });
  }

  const other = locales.find((candidate) => candidate !== locale) ?? locales[0];
  const label = other === 'ta' ? t('ui.shell.languageTamil') : t('ui.shell.languageEnglish');

  return (
    <Button
      variant="ghost"
      size="sm"
      onClick={() => {
        switchTo(other);
      }}
      disabled={pending}
      aria-label={`${t('ui.shell.language')}: ${label}`}
      lang={other}
    >
      <Languages className="h-4 w-4" aria-hidden="true" />
      <span className="hidden sm:inline">{label}</span>
    </Button>
  );
}
