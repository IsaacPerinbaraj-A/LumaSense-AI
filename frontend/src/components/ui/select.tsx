/**
 * A native `<select>`.
 *
 * Deliberately not a custom listbox. Every clinical value set in this system is
 * a short, fixed list, and a native control gets keyboard behaviour, screen
 * reader support and mobile pickers for free — none of which a hand-rolled
 * dropdown reliably gets right, and all of which matter on a tablet in a clinic.
 */
import * as React from 'react';

import { cn } from '@/lib/utils';

export const Select = React.forwardRef<
  HTMLSelectElement,
  React.SelectHTMLAttributes<HTMLSelectElement>
>(({ className, children, ...props }, ref) => (
  <select
    ref={ref}
    className={cn(
      'flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm',
      'ring-offset-background focus-visible:outline-none focus-visible:ring-2',
      'focus-visible:ring-ring focus-visible:ring-offset-2',
      'disabled:cursor-not-allowed disabled:opacity-50',
      'aria-[invalid=true]:border-destructive',
      className,
    )}
    {...props}
  >
    {children}
  </select>
));
Select.displayName = 'Select';
