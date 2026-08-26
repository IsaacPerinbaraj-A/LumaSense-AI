'use client';

/**
 * Notification bell with unread count (build spec Section 6).
 *
 * The count is announced to assistive technology, not conveyed by the dot alone -
 * a badge a screen reader cannot see is not a notification.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bell } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useState } from 'react';

import { Button } from '@/components/ui/button';
import { apiRequest } from '@/lib/api/client';
import type { NotificationItem } from '@/lib/api/types';
import { cn } from '@/lib/utils';

interface NotificationPage {
  items: readonly NotificationItem[];
  total: number;
}

export function NotificationBell(): React.JSX.Element {
  const t = useTranslations();
  const [open, setOpen] = useState(false);
  const queryClient = useQueryClient();

  const { data } = useQuery({
    queryKey: ['notifications'],
    queryFn: () => apiRequest<NotificationPage>('/notifications'),
  });

  const markAllRead = useMutation({
    mutationFn: () => apiRequest<undefined>('/notifications/read-all', { method: 'POST' }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['notifications'] });
    },
  });

  const items = data?.items ?? [];
  const unread = items.filter((item) => item.read_at === null).length;

  return (
    <div className="relative">
      <Button
        variant="ghost"
        size="icon"
        aria-label={`${t('ui.shell.notifications')} - ${t('ui.shell.unreadCount', { count: unread })}`}
        aria-expanded={open}
        onClick={() => {
          setOpen((value) => !value);
        }}
      >
        <Bell className="h-5 w-5" aria-hidden="true" />
        {unread > 0 && (
          <span
            className="absolute right-1.5 top-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-destructive px-1 text-[10px] font-semibold text-destructive-foreground"
            aria-hidden="true"
          >
            {unread}
          </span>
        )}
      </Button>

      {open && (
        <div
          className="absolute right-0 z-50 mt-2 w-80 rounded-md border bg-popover p-2 shadow-lg"
          role="dialog"
          aria-label={t('ui.shell.notifications')}
        >
          <div className="flex items-center justify-between px-2 py-1">
            <p className="text-sm font-semibold">{t('ui.shell.notifications')}</p>
            {unread > 0 && (
              <Button
                variant="link"
                size="sm"
                onClick={() => {
                  markAllRead.mutate();
                }}
              >
                {t('ui.shell.markAllRead')}
              </Button>
            )}
          </div>

          {items.length === 0 ? (
            <p className="px-2 py-4 text-sm text-muted-foreground">
              {t('ui.shell.notificationsEmpty')}
            </p>
          ) : (
            <ul className="max-h-80 space-y-1 overflow-y-auto">
              {items.map((item) => (
                <li
                  key={item.id}
                  className={cn(
                    'rounded-md px-2 py-2 text-sm',
                    item.read_at === null ? 'bg-accent/50' : 'opacity-70',
                  )}
                >
                  <p className="font-medium">{t(`status.notification_type.${item.type}.label`)}</p>
                  {item.payload['participant_code'] !== undefined && (
                    <p className="text-xs text-muted-foreground">
                      {item.payload['participant_code']}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
