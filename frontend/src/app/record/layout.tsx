'use client';

/**
 * The recording area, and the one place its audience is checked.
 *
 * Every screen below this layout reads `/me/children`, which is guarded by
 * `ParentDep` — guardians only, so that "my children" has exactly one meaning.
 * `canRecord()` is wider than that (an SLP and an admin may also add footage,
 * through the clinical workspace), so a member of staff who follows a link here
 * is told plainly that this area is not theirs instead of watching every request
 * on the page answer 403.
 *
 * The shell above already redirects an unauthenticated visitor and renders
 * nothing beneath it until the session resolves, so the check below only ever
 * runs against a known role.
 */
import { useTranslations } from 'next-intl';

import { AppShell } from '@/components/layout/app-shell';
import { Alert } from '@/components/ui/alert';
import { isParent, useSession } from '@/lib/auth/session';

export default function RecordLayout({
  children,
}: {
  children: React.ReactNode;
}): React.JSX.Element {
  const t = useTranslations();
  const session = useSession();

  return (
    <AppShell>
      {isParent(session.user?.role) ? (
        children
      ) : (
        <Alert tone="info" title={t('ui.state.forbiddenTitle')}>
          {t('ui.state.forbiddenBody')}
        </Alert>
      )}
    </AppShell>
  );
}
