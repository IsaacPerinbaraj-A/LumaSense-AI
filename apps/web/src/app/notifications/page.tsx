'use client';

/**
 * Notifications.
 *
 * The payload holds message parameters, never a rendered sentence, so a
 * notification created while an English session was open still reads in Tamil
 * for a Tamil-speaking clinician. The template is chosen here, from the type.
 */
import { Check, CheckCheck } from 'lucide-react';
import { useTranslations } from 'next-intl';
import Link from 'next/link';
import { useState } from 'react';

import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import {
  useMarkAllNotificationsRead,
  useMarkNotificationRead,
  useNotifications,
} from '@/lib/api/queries';
import { cn } from '@/lib/utils';

/** Notification type to the message template it renders through. */
const TEMPLATE: Record<string, string> = {
  rerecord: 'ui.notifications.rerecord',
  followup_due: 'ui.notifications.followupDue',
  report_ready: 'ui.notifications.reportReady',
  upload_received: 'ui.notifications.uploadReceived',
};

export default function NotificationsPage(): React.JSX.Element {
  const t = useTranslations();
  const [unreadOnly, setUnreadOnly] = useState(false);
  const { data, isPending, isError } = useNotifications();
  const markRead = useMarkNotificationRead();
  const markAll = useMarkAllNotificationsRead();

  const items = (data?.items ?? []).filter((item) => !unreadOnly || item.read_at === null);

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <h1 className="text-2xl font-semibold">{t('ui.notifications.title')}</h1>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              className="h-4 w-4 rounded border-input"
              checked={unreadOnly}
              onChange={(event) => {
                setUnreadOnly(event.target.checked);
              }}
            />
            {t('ui.notifications.unreadOnly')}
          </label>
          <Button
            variant="outline"
            size="sm"
            disabled={markAll.isPending}
            onClick={() => {
              markAll.mutate();
            }}
          >
            <CheckCheck className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
            {t('ui.notifications.markAllRead')}
          </Button>
        </div>
      </header>

      {isError ? (
        <Alert tone="danger" title={t('ui.state.errorTitle')}>
          {t('ui.state.errorBody')}
        </Alert>
      ) : isPending ? (
        <Skeleton className="h-64" />
      ) : items.length === 0 ? (
        <Alert tone="info">{t('ui.notifications.empty')}</Alert>
      ) : (
        <ul className="space-y-2">
          {items.map((item) => {
            const template = TEMPLATE[item.type];
            const code = item.payload['participant_code'];
            return (
              <li
                key={item.id}
                className={cn(
                  'flex items-start justify-between gap-3 rounded-md border p-3',
                  item.read_at === null && 'border-primary/40 bg-primary/5',
                )}
              >
                <div className="space-y-1">
                  <p className="text-sm">
                    {template === undefined
                      ? item.type
                      : t(template, { participant_code: code ?? '' })}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {new Date(item.created_at).toLocaleString()}
                  </p>
                  {code !== undefined && (
                    <Link
                      href={`/participants/${code}`}
                      className="text-xs text-primary underline-offset-4 hover:underline"
                    >
                      {t('ui.participants.open')}
                    </Link>
                  )}
                </div>
                {item.read_at === null && (
                  <Button
                    variant="ghost"
                    size="sm"
                    aria-label={t('ui.notifications.markRead')}
                    onClick={() => {
                      markRead.mutate(item.id);
                    }}
                  >
                    <Check className="h-4 w-4" aria-hidden="true" />
                  </Button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
