'use client';

/**
 * The audit log.
 *
 * The note above the table is not decoration. An administrator reading this
 * needs to know that an entry records *that* something was accessed and by
 * whom, never the data itself — otherwise they will look here for the contents
 * of a vault read and conclude the log is broken.
 */
import { useTranslations } from 'next-intl';
import { useState } from 'react';

import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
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
import { useAuditLog } from '@/lib/api/queries';
import { AUDIT_ACTION_KEYS } from '@lumasense/shared';

/** Actions that touch identifying data, highlighted for an investigator. */
const SENSITIVE = new Set(['identity_read', 'identity_write', 'video_view', 'video_download']);

export default function AdminAuditPage(): React.JSX.Element {
  const t = useTranslations();
  const [action, setAction] = useState<string>('');
  const { data, isPending, isError } = useAuditLog(action === '' ? undefined : action);

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">{t('ui.admin.auditTitle')}</h1>
        <p className="text-sm text-muted-foreground">{t('ui.admin.auditSubtitle')}</p>
      </header>

      <Alert tone="info">{t('ui.admin.auditNote')}</Alert>

      <div className="w-full space-y-1.5 sm:w-64">
        <Label htmlFor="action">{t('ui.admin.filterAction')}</Label>
        <Select
          id="action"
          value={action}
          onChange={(event) => {
            setAction(event.target.value);
          }}
        >
          <option value="">{t('ui.participants.filterAll')}</option>
          {AUDIT_ACTION_KEYS.map((key) => (
            <option key={key} value={key}>
              {key}
            </option>
          ))}
        </Select>
      </div>

      {isError ? (
        <Alert tone="danger" title={t('ui.state.forbiddenTitle')}>
          {t('ui.state.forbiddenBody')}
        </Alert>
      ) : isPending ? (
        <Skeleton className="h-64" />
      ) : data.items.length === 0 ? (
        <Alert tone="info">{t('ui.state.empty')}</Alert>
      ) : (
        <Table caption={t('ui.admin.auditTitle')}>
          <TableHeader>
            <TableRow>
              <TableHead>{t('ui.admin.colWhen')}</TableHead>
              <TableHead>{t('ui.admin.colWho')}</TableHead>
              <TableHead>{t('ui.admin.colAction')}</TableHead>
              <TableHead>{t('ui.admin.colWhat')}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.items.map((entry) => (
              <TableRow key={entry.id}>
                <TableCell className="whitespace-nowrap text-sm tabular-nums">
                  {new Date(entry.at).toLocaleString()}
                </TableCell>
                <TableCell className="text-sm">{entry.user_email}</TableCell>
                <TableCell>
                  <Badge tone={SENSITIVE.has(entry.action) ? 'warning' : 'neutral'}>
                    {entry.action}
                  </Badge>
                </TableCell>
                <TableCell className="font-mono text-sm">{entry.entity_id ?? '—'}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  );
}
