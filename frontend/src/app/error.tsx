'use client';

/** Route-level error boundary (build spec Section 6: error boundaries). */
import { useTranslations } from 'next-intl';
import { useEffect } from 'react';

import { Button } from '@/components/ui/button';

export default function ErrorBoundary({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}): React.JSX.Element {
  const t = useTranslations();

  useEffect(() => {
    // Never log participant data. The message and digest are enough to locate
    // the fault, and neither carries clinical content.
    console.error('[render]', error.digest ?? error.message);
  }, [error]);

  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 text-center">
      <h1 className="text-xl font-semibold">{t('ui.state.errorTitle')}</h1>
      <p className="max-w-md text-muted-foreground">{t('ui.state.errorBody')}</p>
      <Button onClick={reset}>{t('ui.action.retry')}</Button>
    </div>
  );
}
