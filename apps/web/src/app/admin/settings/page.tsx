'use client';

/**
 * Deployment settings.
 *
 * Read-only, deliberately. Everything shown here comes from the environment the
 * service was started with, and changing it means changing that environment and
 * restarting — not clicking a toggle. A settings page with editable fields that
 * silently do nothing is worse than one that says where the real switch is.
 *
 * Editable configuration, where any turns out to be warranted, belongs with the
 * deployment work in P12.
 */
import { useQuery } from '@tanstack/react-query';
import { useTranslations } from 'next-intl';

import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { apiRequest, API_BASE_URL, IS_MOCK_MODE } from '@/lib/api/client';

interface Health {
  status: string;
  mode: string;
  version: string;
}

export default function AdminSettingsPage(): React.JSX.Element {
  const t = useTranslations();
  const { data, isPending } = useQuery({
    queryKey: ['health'],
    queryFn: () => apiRequest<Health>('/health'),
  });

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">{t('ui.settings.title')}</h1>
        <p className="text-sm text-muted-foreground">{t('ui.settings.subtitle')}</p>
      </header>

      <Alert tone="info">{t('ui.settings.readOnly')}</Alert>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t('ui.settings.service')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          {isPending || data === undefined ? (
            <Skeleton className="h-24" />
          ) : (
            <>
              <Row label={t('ui.settings.version')} value={data.version} />
              <Row
                label={t('ui.settings.mode')}
                value={
                  <Badge tone={data.mode === 'real' ? 'success' : 'info'}>
                    {data.mode === 'real' ? t('ui.settings.modeReal') : t('ui.settings.modeMock')}
                  </Badge>
                }
              />
              <Row label={t('ui.settings.apiBase')} value={API_BASE_URL} />
              <Row
                label={t('ui.settings.client')}
                value={
                  <Badge tone={IS_MOCK_MODE ? 'info' : 'success'}>
                    {IS_MOCK_MODE ? t('ui.settings.modeMock') : t('ui.settings.modeReal')}
                  </Badge>
                }
              />
            </>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t('ui.settings.dataHandling')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-sm text-muted-foreground">
          <p>{t('ui.settings.identityNote')}</p>
          <p>{t('ui.settings.mediaNote')}</p>
          <p>{t('ui.settings.retentionNote')}</p>
        </CardContent>
      </Card>
    </div>
  );
}

function Row({ label, value }: { label: string; value: React.ReactNode }): React.JSX.Element {
  return (
    <div className="flex items-center justify-between gap-4 border-b pb-2 last:border-0">
      <span className="text-muted-foreground">{label}</span>
      <span className="text-right font-medium">{value}</span>
    </div>
  );
}
