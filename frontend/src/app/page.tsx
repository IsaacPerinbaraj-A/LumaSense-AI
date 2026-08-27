'use client';

/**
 * The root route: the public landing page, and the signpost for an account.
 *
 * A guardian has no clinical workspace: `/dashboard` is guarded by the clinical
 * roles and would answer them 403, so sending everyone there landed a parent on
 * an error page. The decision is made in the browser rather than on the server
 * because the session lives in `sessionStorage` — the server does not know who
 * this is, and guessing would send half of them to the wrong place.
 *
 * This is a convenience, not a boundary. The API refuses a parent's request for
 * clinical data whatever route they type in.
 *
 * An anonymous visitor is no longer bounced to `/login`. This application had no
 * public page at all, so the first thing a family or NIEPMD met was a sign-in
 * form for an account only NIEPMD can create. They get the landing page instead;
 * `/login` is one link away from it, and every guarded route still redirects
 * there on its own.
 *
 * The loading state stays a loading state. A session is restored asynchronously,
 * so rendering the landing page while the answer is unknown would flash a public
 * page at a signed-in parent on every single load, and only then redirect them.
 * The page is rendered once the session is known to be anonymous, and not before.
 */
import { useTranslations } from 'next-intl';
import { useRouter } from 'next/navigation';
import { useEffect } from 'react';

import { LandingPage } from '@/components/landing/landing-page';
import { isParent, useSession } from '@/lib/auth/session';

export default function IndexPage(): React.JSX.Element {
  const t = useTranslations();
  const router = useRouter();
  const session = useSession();
  const role = session.user?.role;

  useEffect(() => {
    if (session.status !== 'authenticated') return;
    router.replace(isParent(role) ? '/record' : '/dashboard');
  }, [session.status, role, router]);

  if (session.status === 'anonymous') {
    return <LandingPage />;
  }

  return (
    <div className="flex min-h-screen items-center justify-center" role="status" aria-live="polite">
      <span className="text-sm text-muted-foreground">{t('ui.state.loading')}</span>
    </div>
  );
}
