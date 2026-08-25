'use client';

/**
 * The dashboard.
 *
 * The first screen every clinician opens, so it answers one question: what
 * needs attention today. Counts that need action are links; counts that are
 * merely descriptive are not, because a tile that looks clickable and is not is
 * worse than a plain number.
 */
import { AlertTriangle, ClipboardList, Film, Upload, Users } from 'lucide-react';
import { useTranslations } from 'next-intl';
import Link from 'next/link';

import { Alert } from '@/components/ui/alert';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { useDashboard } from '@/lib/api/queries';
import { useSession } from '@/lib/auth/session';
import { cn } from '@/lib/utils';
import { PARTICIPANT_GROUP_KEYS } from '@lumasense/shared';

export default function DashboardPage(): React.JSX.Element {
  const t = useTranslations();
  const session = useSession();
  const { data, isPending, isError } = useDashboard();

  if (isError) {
    return (
      <Alert tone="danger" title={t('ui.state.errorTitle')}>
        {t('ui.state.errorBody')}
      </Alert>
    );
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">{t('ui.dashboard.title')}</h1>
        <p className="text-sm text-muted-foreground">
          {t('ui.dashboard.greeting', { name: session.user?.name ?? '' })}
        </p>
      </header>

      {isPending ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }, (_, index) => (
            <Skeleton key={index} className="h-28" />
          ))}
        </div>
      ) : (
        <>
          {data.followups_overdue > 0 && (
            <Alert tone="warning" title={t('ui.dashboard.overdueTitle')}>
              <Link href="/follow-ups?overdue=true" className="underline underline-offset-2">
                {t('ui.dashboard.overdueBody', { count: data.followups_overdue })}
              </Link>
            </Alert>
          )}

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat
              icon={Users}
              label={t('ui.dashboard.activeParticipants')}
              value={data.active_participants}
              href="/participants?status=active"
            />
            <Stat
              icon={ClipboardList}
              label={t('ui.dashboard.followUpsDue')}
              value={data.followups_due}
              href="/follow-ups"
              tone={data.followups_overdue > 0 ? 'warning' : 'default'}
            />
            <Stat
              icon={Film}
              label={t('ui.dashboard.awaitingQc')}
              value={data.videos_awaiting_qc}
              href="/participants"
            />
            <Stat
              icon={Upload}
              label={t('ui.dashboard.reRecordRequested')}
              value={data.rerecord_requested}
              href="/participants"
              tone={data.rerecord_requested > 0 ? 'warning' : 'default'}
            />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">{t('ui.dashboard.participantsByGroup')}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {PARTICIPANT_GROUP_KEYS.map((group) => (
                  <div key={group} className="flex items-center justify-between gap-4 text-sm">
                    <span>{t(`group.${group}.label`)}</span>
                    <span className="font-mono font-medium tabular-nums">
                      {data.participants_by_group[group]}
                    </span>
                  </div>
                ))}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">{t('ui.dashboard.processing')}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                <Row label={t('ui.dashboard.videosProcessing')} value={data.videos_processing} />
                <Row label={t('ui.dashboard.awaitingQc')} value={data.videos_awaiting_qc} />
                <Row label={t('ui.dashboard.withdrawn')} value={data.withdrawn_participants} />
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}

function Row({ label, value }: { label: string; value: number }): React.JSX.Element {
  return (
    <div className="flex items-center justify-between gap-4">
      <span>{label}</span>
      <span className="font-mono font-medium tabular-nums">{value}</span>
    </div>
  );
}

function Stat({
  icon: Icon,
  label,
  value,
  href,
  tone = 'default',
}: {
  icon: typeof Users;
  label: string;
  value: number;
  href: string;
  tone?: 'default' | 'warning';
}): React.JSX.Element {
  return (
    <Link
      href={href}
      className={cn(
        'rounded-lg border bg-card p-4 transition-colors hover:bg-accent',
        tone === 'warning' && value > 0 && 'border-status-warning/50',
      )}
    >
      <div className="flex items-start justify-between">
        <p className="text-sm text-muted-foreground">{label}</p>
        {tone === 'warning' && value > 0 ? (
          <AlertTriangle className="h-4 w-4 text-status-warning" aria-hidden="true" />
        ) : (
          <Icon className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
        )}
      </div>
      <p className="mt-2 text-3xl font-semibold tabular-nums">{value}</p>
    </Link>
  );
}
