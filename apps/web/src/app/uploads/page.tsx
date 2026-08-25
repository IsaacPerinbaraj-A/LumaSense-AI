'use client';

/**
 * Uploads awaiting attention.
 *
 * A work queue rather than a browser: everything here is a recording that needs
 * someone to do something. Recordings that have passed and been analysed are
 * deliberately absent — a queue that also lists completed work stops being a
 * queue.
 */
import { useTranslations } from 'next-intl';
import Link from 'next/link';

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
import { useParticipants } from '@/lib/api/queries';

export default function UploadsPage(): React.JSX.Element {
  const t = useTranslations();
  const { data, isPending, isError } = useParticipants({ page_size: 100 });

  // Anything with recordings waiting for checks, or a re-record outstanding.
  const waiting = (data?.items ?? []).filter(
    (participant) => participant.videos_awaiting_qc > 0 || participant.rerecord_requested > 0,
  );

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">{t('ui.uploads.title')}</h1>
        <p className="text-sm text-muted-foreground">{t('ui.uploads.subtitle')}</p>
      </header>

      {isError ? (
        <Alert tone="danger" title={t('ui.state.errorTitle')}>
          {t('ui.state.errorBody')}
        </Alert>
      ) : isPending ? (
        <Skeleton className="h-64" />
      ) : waiting.length === 0 ? (
        <Alert tone="info">{t('ui.uploads.empty')}</Alert>
      ) : (
        <Table caption={t('ui.uploads.title')}>
          <TableHeader>
            <TableRow>
              <TableHead>{t('ui.uploads.colParticipant')}</TableHead>
              <TableHead>{t('ui.dashboard.awaitingQc')}</TableHead>
              <TableHead>{t('ui.dashboard.reRecordRequested')}</TableHead>
              <TableHead>{t('ui.participants.colLastSession')}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {waiting.map((participant) => (
              <TableRow key={participant.id}>
                <TableCell>
                  <Link
                    href={`/participants/${participant.participant_code}?tab=videos`}
                    className="font-mono font-medium text-primary underline-offset-4 hover:underline"
                  >
                    {participant.participant_code}
                  </Link>
                </TableCell>
                <TableCell className="tabular-nums">
                  {participant.videos_awaiting_qc > 0 ? (
                    <Badge tone="info">{participant.videos_awaiting_qc}</Badge>
                  ) : (
                    <span className="text-muted-foreground">—</span>
                  )}
                </TableCell>
                <TableCell className="tabular-nums">
                  {participant.rerecord_requested > 0 ? (
                    <Badge tone="warning">{participant.rerecord_requested}</Badge>
                  ) : (
                    <span className="text-muted-foreground">—</span>
                  )}
                </TableCell>
                <TableCell className="text-sm text-muted-foreground">
                  {participant.last_session_at === null
                    ? '—'
                    : new Date(participant.last_session_at).toLocaleDateString()}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  );
}
