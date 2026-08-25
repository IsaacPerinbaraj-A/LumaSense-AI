'use client';

/**
 * The dashboard (build spec Section 6).
 *
 * P8 delivers the shell and the counts. P9 adds the charts and the drill-downs;
 * the queries and the empty/loading/error states are already the ones those
 * screens will use.
 */
import { useQuery } from '@tanstack/react-query';
import { useTranslations } from 'next-intl';
import Link from 'next/link';

import { StatusChip } from '@/components/clinical/chips';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { apiRequest } from '@/lib/api/client';
import type { DashboardSummary } from '@/lib/api/types';
import { GROUPS, PARTICIPANT_GROUP_KEYS } from '@lumasense/shared';

export default function DashboardPage(): React.JSX.Element {
  const t = useTranslations();

  const { data, isLoading, isError } = useQuery({
    queryKey: ['dashboard'],
    queryFn: () => apiRequest<DashboardSummary>('/dashboard'),
  });

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-48" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[0, 1, 2, 3].map((index) => (
            <Skeleton key={index} className="h-28" />
          ))}
        </div>
      </div>
    );
  }

  if (isError || data === undefined) {
    return (
      <div className="rounded-md border border-destructive/30 bg-destructive/5 p-6" role="alert">
        <p className="font-medium">{t('ui.state.errorTitle')}</p>
        <p className="text-sm text-muted-foreground">{t('ui.state.errorBody')}</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight">{t('ui.dashboard.title')}</h1>

      <section
        aria-label={t('ui.dashboard.title')}
        className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
      >
        <Metric label={t('ui.dashboard.activeParticipants')} value={data.active_participants} />
        <Metric
          label={t('ui.dashboard.followUpsDue')}
          value={data.followups_due}
          hint={
            data.followups_overdue > 0 ? `${String(data.followups_overdue)} overdue` : undefined
          }
          href="/follow-ups"
        />
        <Metric label={t('ui.dashboard.awaitingQc')} value={data.videos_awaiting_qc} />
        <Metric label={t('ui.dashboard.reRecordRequested')} value={data.rerecord_requested} />
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">{t('ui.dashboard.participantsByGroup')}</CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="space-y-3">
              {PARTICIPANT_GROUP_KEYS.map((group) => (
                <li key={group} className="flex items-center justify-between gap-4">
                  <span className="text-sm">
                    <span className="font-medium">{GROUPS[group].code}</span>{' '}
                    <span className="text-muted-foreground">{t(`group.${group}.short_label`)}</span>
                  </span>
                  <span className="tabular-nums text-sm font-semibold">
                    {data.participants_by_group[group]}
                  </span>
                </li>
              ))}
              <li className="flex items-center justify-between gap-4 border-t pt-3">
                <StatusChip enumKey="participant_status" value="withdrawn" />
                <span className="tabular-nums text-sm font-semibold">
                  {data.withdrawn_participants}
                </span>
              </li>
            </ul>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">{t('ui.dashboard.recentReports')}</CardTitle>
          </CardHeader>
          <CardContent>
            {data.recent_reports.length === 0 ? (
              <p className="text-sm text-muted-foreground">{t('ui.state.empty')}</p>
            ) : (
              <ul className="space-y-2">
                {data.recent_reports.map((report) => (
                  <li key={report.id} className="flex items-center justify-between gap-4 text-sm">
                    <Link
                      href={`/participants/${report.participant_code}`}
                      className="font-medium underline-offset-4 hover:underline"
                    >
                      {report.participant_code}
                    </Link>
                    <span className="text-xs text-muted-foreground">{report.generated_by}</span>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function Metric({
  label,
  value,
  hint,
  href,
}: {
  label: string;
  value: number;
  hint?: string | undefined;
  href?: string | undefined;
}): React.JSX.Element {
  const body = (
    <Card className={href !== undefined ? 'transition-colors hover:bg-accent/40' : undefined}>
      <CardContent className="p-6">
        <p className="text-sm text-muted-foreground">{label}</p>
        <p className="mt-2 text-3xl font-semibold tabular-nums">{value}</p>
        {hint !== undefined && <p className="mt-1 text-xs text-muted-foreground">{hint}</p>}
      </CardContent>
    </Card>
  );
  return href === undefined ? body : <Link href={href}>{body}</Link>;
}
