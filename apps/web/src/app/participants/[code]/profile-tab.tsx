'use client';

/** The Profile tab: LumaSense Profile output for this participant. */
import { useTranslations } from 'next-intl';

import { ProfilePanel } from '@/components/clinical/profile-panel';
import { Alert } from '@/components/ui/alert';
import { Skeleton } from '@/components/ui/skeleton';
import { useProfile } from '@/lib/api/queries';

export function ProfileTab({ code }: { code: string }): React.JSX.Element {
  const t = useTranslations();
  const { data, isPending, isError } = useProfile(code);

  if (isPending) return <Skeleton className="h-80" />;
  // A participant with no profile yet is a state, not a failure: the API
  // distinguishes 409 from 404 precisely so this reads correctly.
  if (isError) return <Alert tone="info">{t('ui.profile.unavailable')}</Alert>;

  return <ProfilePanel profile={data} />;
}
