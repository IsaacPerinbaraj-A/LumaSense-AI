'use client';

/**
 * Tabs, backed by the URL.
 *
 * The selected tab lives in a query parameter rather than component state, so
 * a clinician can bookmark the Ratings tab of a participant, and a link shared
 * with a colleague opens where the sender was looking.
 */
import Link from 'next/link';
import { usePathname, useSearchParams } from 'next/navigation';

import { cn } from '@/lib/utils';

export interface TabItem {
  value: string;
  label: string;
}

export function Tabs({
  items,
  active,
  paramName = 'tab',
  label,
}: {
  items: readonly TabItem[];
  active: string;
  paramName?: string;
  label: string;
}): React.JSX.Element {
  const pathname = usePathname();
  const params = useSearchParams();

  return (
    <div role="tablist" aria-label={label} className="flex gap-1 overflow-x-auto border-b">
      {items.map((item) => {
        const next = new URLSearchParams(params.toString());
        next.set(paramName, item.value);
        const selected = item.value === active;
        return (
          <Link
            key={item.value}
            href={`${pathname}?${next.toString()}`}
            role="tab"
            aria-selected={selected}
            scroll={false}
            className={cn(
              'whitespace-nowrap border-b-2 px-4 py-2.5 text-sm font-medium transition-colors',
              selected
                ? 'border-primary text-foreground'
                : 'border-transparent text-muted-foreground hover:text-foreground',
            )}
          >
            {item.label}
          </Link>
        );
      })}
    </div>
  );
}
