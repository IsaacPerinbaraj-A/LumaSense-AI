'use client';

/**
 * The participant workspace.
 *
 * Addressed by participant **code**, not by UUID: that is what appears on paper
 * records and what a clinician says out loud, so it is what belongs in a URL
 * they might read to a colleague over the phone.
 *
 * Three tabs in P9 — Overview, Clinical, Ratings. P10 adds Videos, Profile,
 * Prognosis and Report beside them.
 */
import { ArrowLeft } from 'lucide-react';
import { useTranslations } from 'next-intl';
import Link from 'next/link';
import { useParams, useSearchParams } from 'next/navigation';

import { ClinicalTab } from './clinical-tab';
import { OverviewTab } from './overview-tab';
import { RatingsTab } from './ratings-tab';
import { StatusChip } from '@/components/clinical/chips';
import { Alert } from '@/components/ui/alert';
import { Skeleton } from '@/components/ui/skeleton';
import { Tabs } from '@/components/ui/tabs';
import { useParticipant } from '@/lib/api/queries';

export default function ParticipantWorkspace(): React.JSX.Element {
  const t = useTranslations();
  const params = useParams<{ code: string }>();
  const search = useSearchParams();
  const code = params.code.toUpperCase();
  const tab = search.get('tab') ?? 'overview';

  const { data, isPending, isError, error } = useParticipant(code);

  if (isError) {
    const status = (error as { status?: number }).status;
    return (
      <Alert tone="danger" title={t('ui.state.errorTitle')}>
        {status === 404 ? t('ui.state.notFoundBody') : t('ui.state.errorBody')}
      </Alert>
    );
  }

  const items = [
    { value: 'overview', label: t('ui.workspace.tabOverview') },
    { value: 'clinical', label: t('ui.workspace.tabClinical') },
    { value: 'ratings', label: t('ui.workspace.tabRatings') },
  ];

  return (
    <div className="space-y-6">
      <Link
        href="/participants"
        className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        {t('ui.workspace.back')}
      </Link>

      {isPending ? (
        <Skeleton className="h-20" />
      ) : (
        <header className="flex flex-wrap items-center gap-3">
          <h1 className="font-mono text-2xl font-semibold">{data.participant.participant_code}</h1>
          <StatusChip enumKey="participant" value={data.participant.status} />
          <span className="text-sm text-muted-foreground">
            {t(`group.${data.participant.group}.label`)}
          </span>
        </header>
      )}

      {!isPending && data.participant.status === 'withdrawn' && (
        <Alert tone="warning">{t('ui.workspace.withdrawn')}</Alert>
      )}

      <Tabs items={items} active={tab} label={t('ui.workspace.tabsLabel')} />

      {isPending ? (
        <Skeleton className="h-64" />
      ) : tab === 'clinical' ? (
        <ClinicalTab detail={data} />
      ) : tab === 'ratings' ? (
        <RatingsTab code={code} />
      ) : (
        <OverviewTab detail={data} />
      )}
    </div>
  );
}
