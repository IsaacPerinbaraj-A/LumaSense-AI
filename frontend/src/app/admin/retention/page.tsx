'use client';

/**
 * Data retention.
 *
 * A purge past its date and not yet carried out is a compliance failure, not a
 * backlog item, so it is marked overdue rather than merely pending. Completed
 * purges stay on the list: the evidence that data *was* destroyed on time is
 * what the ethics committee will ask to see.
 */
import { useTranslations } from 'next-intl';

import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { useRetentionJobs } from '@/lib/api/queries';

export default function AdminRetentionPage(): React.JSX.Element {
  const t = useTranslations();
  const { data, isPending, isError } = useRetentionJobs();
  const now = Date.now();

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">{t('ui.admin.retentionTitle')}</h1>
        <p className="text-sm text-muted-foreground">{t('ui.admin.retentionSubtitle')}</p>
      </header>

      <Alert tone="info">{t('ui.admin.retentionNote')}</Alert>

      {isError ? (
        <Alert tone="danger" title={t('ui.state.forbiddenTitle')}>
          {t('ui.state.forbiddenBody')}
        </Alert>
      ) : isPending ? (
        <Skeleton className="h-48" />
      ) : data.items.length === 0 ? (
        <Alert tone="info">{t('ui.admin.retentionEmpty')}</Alert>
      ) : (
        <Table caption={t('ui.admin.retentionTitle')}>
          <TableHeader>
            <TableRow>
              <TableHead>{t('ui.uploads.colParticipant')}</TableHead>
              <TableHead>{t('ui.admin.colScheduled')}</TableHead>
              <TableHead>{t('ui.admin.colExecuted')}</TableHead>
              <TableHead>{t('ui.reports.colStatus')}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.items.map((job) => {
              const scheduled = new Date(job.scheduled_purge_at);
              const overdue = job.executed_at === null && scheduled.getTime() < now;
              return (
                <TableRow key={job.id}>
                  <TableCell className="font-mono">{job.participant_code}</TableCell>
                  <TableCell className="tabular-nums">{scheduled.toLocaleDateString()}</TableCell>
                  <TableCell className="tabular-nums">
                    {job.executed_at === null
                      ? '—'
                      : new Date(job.executed_at).toLocaleDateString()}
                  </TableCell>
                  <TableCell>
                    {job.executed_at !== null ? (
                      <Badge tone="success">{t('ui.admin.done')}</Badge>
                    ) : overdue ? (
                      <Badge tone="danger">{t('ui.admin.overdue')}</Badge>
                    ) : (
                      <Badge tone="neutral">{t('ui.admin.pending')}</Badge>
                    )}
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      )}
    </div>
  );
}
