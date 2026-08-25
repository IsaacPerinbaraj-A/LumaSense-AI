import { getTranslations } from 'next-intl/server';
import Link from 'next/link';

import { Button } from '@/components/ui/button';

export default async function NotFound(): Promise<React.JSX.Element> {
  const t = await getTranslations();
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 px-6 text-center">
      <h1 className="text-2xl font-semibold">{t('ui.state.notFoundTitle')}</h1>
      <p className="max-w-md text-muted-foreground">{t('ui.state.notFoundBody')}</p>
      <Button asChild>
        <Link href="/dashboard">{t('ui.state.backToDashboard')}</Link>
      </Button>
    </div>
  );
}
