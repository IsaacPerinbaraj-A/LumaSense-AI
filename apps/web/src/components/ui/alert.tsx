/**
 * A block-level notice.
 *
 * Tone is carried by an icon and a heading as well as by colour: roughly one in
 * twelve men has a colour vision deficiency, and a warning that is only orange
 * is not a warning to them.
 */
import { AlertTriangle, CircleAlert, Info } from 'lucide-react';
import * as React from 'react';

import { cn } from '@/lib/utils';

export type AlertTone = 'info' | 'warning' | 'danger';

const TONES: Record<AlertTone, { box: string; Icon: typeof Info }> = {
  info: { box: 'border-primary/30 bg-primary/5 text-foreground', Icon: Info },
  warning: {
    box: 'border-status-warning/40 bg-status-warning/10 text-foreground',
    Icon: AlertTriangle,
  },
  danger: { box: 'border-destructive/40 bg-destructive/10 text-foreground', Icon: CircleAlert },
};

export function Alert({
  tone = 'info',
  title,
  children,
  className,
}: {
  tone?: AlertTone;
  title?: string;
  children?: React.ReactNode;
  className?: string;
}): React.JSX.Element {
  const { box, Icon } = TONES[tone];
  return (
    <div
      role={tone === 'info' ? 'note' : 'alert'}
      className={cn('flex gap-3 rounded-md border p-3 text-sm', box, className)}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <div className="space-y-1">
        {title !== undefined && <p className="font-medium">{title}</p>}
        {children}
      </div>
    </div>
  );
}
