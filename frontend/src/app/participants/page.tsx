'use client';

/**
 * The participants list.
 *
 * Search matches the participant **code** only. Names are encrypted and
 * unsearchable by construction, and the hint under the box says so — otherwise
 * a clinician types a child's name, gets nothing, and concludes the system is
 * broken rather than that it is working as designed.
 */
import { Plus, Search } from 'lucide-react';
import { useTranslations } from 'next-intl';
import Link from 'next/link';
import { useState } from 'react';

import { StatusChip } from '@/components/clinical/chips';
import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select } from '@/components/ui/select';
import { Skeleton } from '@/components/ui/skeleton';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { useParticipants, type ParticipantFilters } from '@/lib/api/queries';
import { useSession } from '@/lib/auth/session';
import { PARTICIPANT_GROUP_KEYS, PARTICIPANT_STATUS_KEYS } from '@lumasense/shared';

const PAGE_SIZE = 20;

export default function ParticipantsPage(): React.JSX.Element {
  const t = useTranslations();
  const session = useSession();
  const [filters, setFilters] = useState<ParticipantFilters>({ page: 1, page_size: PAGE_SIZE });
  const { data, isPending, isError } = useParticipants(filters);

  const canEnrol = session.user?.role === 'slp' || session.user?.role === 'admin';
  const totalPages = data === undefined ? 1 : Math.max(1, Math.ceil(data.total / PAGE_SIZE));

  /** Any filter change returns to page 1, or a filter can land on an empty page. */
  function update(patch: Partial<ParticipantFilters>): void {
    setFilters((current) => ({ ...current, ...patch, page: 1 }));
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">{t('ui.participants.title')}</h1>
          <p className="text-sm text-muted-foreground">{t('ui.participants.subtitle')}</p>
        </div>
        {canEnrol && (
          <Button asChild>
            <Link href="/participants/new">
              <Plus className="mr-2 h-4 w-4" aria-hidden="true" />
              {t('ui.participants.newParticipant')}
            </Link>
          </Button>
        )}
      </header>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="space-y-1.5 sm:col-span-2">
          <Label htmlFor="search">{t('ui.participants.search')}</Label>
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              id="search"
              className="pl-9"
              placeholder="MUL-0001"
              aria-describedby="search-hint"
              onChange={(event) => {
                update({ search: event.target.value || undefined });
              }}
            />
          </div>
          <p id="search-hint" className="text-xs text-muted-foreground">
            {t('ui.participants.searchHint')}
          </p>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="group">{t('ui.participants.filterGroup')}</Label>
          <Select
            id="group"
            onChange={(event) => {
              update({
                group: (event.target.value || undefined) as ParticipantFilters['group'],
              });
            }}
          >
            <option value="">{t('ui.participants.filterAll')}</option>
            {PARTICIPANT_GROUP_KEYS.map((group) => (
              <option key={group} value={group}>
                {t(`group.${group}.label`)}
              </option>
            ))}
          </Select>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="status">{t('ui.participants.filterStatus')}</Label>
          <Select
            id="status"
            onChange={(event) => {
              update({
                status: (event.target.value || undefined) as ParticipantFilters['status'],
              });
            }}
          >
            <option value="">{t('ui.participants.filterAll')}</option>
            {PARTICIPANT_STATUS_KEYS.map((status) => (
              <option key={status} value={status}>
                {t(`status.participant_status.${status}.label`)}
              </option>
            ))}
          </Select>
        </div>
      </div>

      {isError ? (
        <Alert tone="danger" title={t('ui.state.errorTitle')}>
          {t('ui.state.errorBody')}
        </Alert>
      ) : isPending ? (
        <Skeleton className="h-72" />
      ) : data.items.length === 0 ? (
        <Alert tone="info">{t('ui.participants.empty')}</Alert>
      ) : (
        <>
          <p className="text-sm text-muted-foreground">
            {t('ui.participants.count', { count: data.total })}
          </p>

          <Table caption={t('ui.participants.title')}>
            <TableHeader>
              <TableRow>
                <TableHead>{t('ui.participants.colCode')}</TableHead>
                <TableHead>{t('ui.participants.colGroup')}</TableHead>
                <TableHead>{t('ui.participants.colStatus')}</TableHead>
                <TableHead>{t('ui.participants.colBaseline')}</TableHead>
                <TableHead>{t('ui.participants.colFollowUp')}</TableHead>
                <TableHead>{t('ui.participants.colVideos')}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.items.map((participant) => (
                <TableRow key={participant.id}>
                  <TableCell>
                    <Link
                      href={`/participants/${participant.participant_code}`}
                      className="font-mono font-medium text-primary underline-offset-4 hover:underline"
                    >
                      {participant.participant_code}
                    </Link>
                  </TableCell>
                  <TableCell>{t(`group.${participant.group}.short_label`)}</TableCell>
                  <TableCell>
                    <StatusChip enumKey="participant_status" value={participant.status} />
                  </TableCell>
                  <TableCell className="text-sm">
                    {participant.baseline_complete
                      ? t('ui.participants.baselineDone')
                      : t('ui.participants.baselineMissing')}
                  </TableCell>
                  <TableCell>
                    {participant.followup_due === null ? (
                      <span className="text-sm text-muted-foreground">
                        {t('ui.participants.noFollowUp')}
                      </span>
                    ) : (
                      <Badge tone={participant.followup_overdue ? 'danger' : 'info'}>
                        {t(`timepoint.${participant.followup_due}.label`)}
                      </Badge>
                    )}
                  </TableCell>
                  <TableCell className="space-y-1 text-xs">
                    {participant.videos_awaiting_qc > 0 && (
                      <p>
                        {t('ui.participants.awaitingQc', {
                          count: participant.videos_awaiting_qc,
                        })}
                      </p>
                    )}
                    {participant.rerecord_requested > 0 && (
                      <p className="text-status-warning">
                        {t('ui.participants.rerecord', {
                          count: participant.rerecord_requested,
                        })}
                      </p>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>

          {totalPages > 1 && (
            <nav className="flex items-center justify-between gap-4" aria-label="Pagination">
              <Button
                variant="outline"
                size="sm"
                disabled={(filters.page ?? 1) <= 1}
                onClick={() => {
                  setFilters((c) => ({ ...c, page: Math.max(1, (c.page ?? 1) - 1) }));
                }}
              >
                {t('ui.participants.previous')}
              </Button>
              <span className="text-sm text-muted-foreground">
                {t('ui.participants.page', { page: filters.page ?? 1, total: totalPages })}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={(filters.page ?? 1) >= totalPages}
                onClick={() => {
                  setFilters((c) => ({ ...c, page: (c.page ?? 1) + 1 }));
                }}
              >
                {t('ui.participants.next')}
              </Button>
            </nav>
          )}
        </>
      )}
    </div>
  );
}
