'use client';

/** The Prognosis tab: LumaSense Predict output, at a chosen horizon. */
import { useTranslations } from 'next-intl';
import { useState } from 'react';

import { PrognosisPanel } from '@/components/clinical/prognosis-panel';
import { Alert } from '@/components/ui/alert';
import { Label } from '@/components/ui/label';
import { Select } from '@/components/ui/select';
import { Skeleton } from '@/components/ui/skeleton';
import { usePrediction } from '@/lib/api/queries';
import { PREDICTION_HORIZON_KEYS, type PredictionHorizon } from '@lumasense/shared';

export function PrognosisTab({ code }: { code: string }): React.JSX.Element {
  const t = useTranslations();
  const [horizon, setHorizon] = useState<PredictionHorizon>('m6');
  const { data, isPending, isError } = usePrediction(code, horizon);

  return (
    <div className="space-y-4">
      <div className="w-full space-y-1.5 sm:w-56">
        <Label htmlFor="horizon">{t('ui.prognosis.horizonSelect')}</Label>
        <Select
          id="horizon"
          value={horizon}
          onChange={(event) => {
            setHorizon(event.target.value as PredictionHorizon);
          }}
        >
          {PREDICTION_HORIZON_KEYS.map((key) => (
            <option key={key} value={key}>
              {t(`timepoint.${key}.label`)}
            </option>
          ))}
        </Select>
      </div>

      {isPending ? (
        <Skeleton className="h-80" />
      ) : isError ? (
        <Alert tone="info">{t('ui.prognosis.unavailable')}</Alert>
      ) : (
        <PrognosisPanel prediction={data} />
      )}
    </div>
  );
}
