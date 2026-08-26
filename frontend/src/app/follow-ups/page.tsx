'use client';

/**
 * The follow-ups list.
 *
 * Sorted soonest-first and defaulting to everything outstanding rather than to
 * overdue only: a list that shows only failures gives a clinician no way to
 * prevent the next one.
 */
import { useTranslations } from 'next-intl';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { useState } from 'react';

import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { useCompleteFollowUp, useFollowUps } from '@/lib/api/queries';
import { useSession } from '@/lib/auth/session';

export default function FollowUpsPage(): React.JSX.Element {
  const t = useTranslations();
  const session = useSession();
  const search = useSearchParams();
  const [overdueOnly, setOverdueOnly] = useState(search.get('overdue') === 'true');

  const { data, isPending, isError } = useFollowUps(overdueOnly);
  const complete = useCompleteFollowUp();
  const canWrite = session.user?.role === 'slp' || session.user?.role === 'admin';

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">{t('ui.followUps.title')}</h1>
          <p className="text-sm text-muted-foreground">{t('ui.followUps.subtitle')}</p>
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            className="h-4 w-4 rounded border-input"
            checked={overdueOnly}
            onChange={(event) => {
              setOverdueOnly(event.target.checked);
            }}
          />
          {t('ui.followUps.onlyOverdue')}
        </label>
      </header>

      {isError ? (
        <Alert tone="danger" title={t('ui.state.errorTitle')}>
          {t('ui.state.errorBody')}
        </Alert>
      ) : isPending ? (
        <Skeleton className="h-64" />
      ) : data.items.length === 0 ? (
        <Alert tone="info">
          {overdueOnly ? t('ui.followUps.emptyOverdue') : t('ui.followUps.empty')}
        </Alert>
      ) : (
        <Table caption={t('ui.followUps.title')}>
          <TableHeader>
            <TableRow>
              <TableHead>{t('ui.followUps.colParticipant')}</TableHead>
              <TableHead>{t('ui.followUps.colTimepoint')}</TableHead>
              <TableHead>{t('ui.followUps.colDue')}</TableHead>
              <TableHead>{t('ui.followUps.colStatus')}</TableHead>
              {canWrite && <TableHead className="sr-only">{t('ui.action.save')}</TableHead>}
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.items.map((entry) => (
              <TableRow key={`${entry.participant_code}-${entry.timepoint}`}>
                <TableCell>
                  <Link
                    href={`/participants/${entry.participant_code}`}
                    className="font-mono font-medium text-primary underline-offset-4 hover:underline"
                  >
                    {entry.participant_code}
                  </Link>
                </TableCell>
                <TableCell>{t(`timepoint.${entry.timepoint}.label`)}</TableCell>
                <TableCell className="tabular-nums">{entry.due_on}</TableCell>
                <TableCell>
                  {entry.completed_at !== null ? (
                    <Badge tone="success">{t('ui.followUps.completed')}</Badge>
                  ) : entry.overdue ? (
                    <Badge tone="danger">
                      {t('ui.followUps.overdueBy', { days: Math.abs(entry.days_until_due) })}
                    </Badge>
                  ) : entry.days_until_due === 0 ? (
                    <Badge tone="warning">{t('ui.followUps.dueToday')}</Badge>
                  ) : (
                    <Badge tone="info">
                      {t('ui.followUps.dueIn', { days: entry.days_until_due })}
                    </Badge>
                  )}
                </TableCell>
                {canWrite && (
                  <TableCell className="text-right">
                    {entry.completed_at === null && (
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={complete.isPending}
                        onClick={() => {
                          complete.mutate({
                            code: entry.participant_code,
                            timepoint: entry.timepoint,
                          });
                        }}
                      >
                        {t('ui.followUps.markComplete')}
                      </Button>
                    )}
                  </TableCell>
                )}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  );
}
