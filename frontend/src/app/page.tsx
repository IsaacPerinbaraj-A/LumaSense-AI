'use client';

/**
 * The root route, which only decides where the signed-in account belongs.
 *
 * A guardian has no clinical workspace: `/dashboard` is guarded by the clinical
 * roles and would answer them 403, so sending everyone there landed a parent on
 * an error page. The decision is made in the browser rather than on the server
 * because the session lives in `sessionStorage` — the server does not know who
 * this is, and guessing would send half of them to the wrong place.
 *
 * This is a convenience, not a boundary. The API refuses a parent's request for
 * clinical data whatever route they type in.
 */
import { useTranslations } from 'next-intl';
import { useRouter } from 'next/navigation';
import { useEffect } from 'react';

import { isParent, useSession } from '@/lib/auth/session';

export default function IndexPage(): React.JSX.Element {
  const t = useTranslations();
  const router = useRouter();
  const session = useSession();
  const role = session.user?.role;

  useEffect(() => {
    if (session.status === 'loading') return;
    if (session.status === 'anonymous') {
      router.replace('/login');
      return;
    }
    router.replace(isParent(role) ? '/record' : '/dashboard');
  }, [session.status, role, router]);

  return (
    <div className="flex min-h-screen items-center justify-center" role="status" aria-live="polite">
      <span className="text-sm text-muted-foreground">{t('ui.state.loading')}</span>
    </div>
  );
}
