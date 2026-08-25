'use client';

/**
 * The Ratings tab.
 *
 * A timepoint selector, the six-domain table, and the overall level below a
 * rule. The separation is the point: the level is a distinct clinical judgement
 * and the layout must not suggest it follows from the numbers above it.
 */
import { useTranslations } from 'next-intl';
import { useState } from 'react';

import { OverallLevelForm, RatingsTable } from '@/components/clinical/ratings-table';
import { Alert } from '@/components/ui/alert';
import { Label } from '@/components/ui/label';
import { Select } from '@/components/ui/select';
import { Skeleton } from '@/components/ui/skeleton';
import { useRatings, useSubmitOverallLevel, useSubmitRatings } from '@/lib/api/queries';
import { useSession } from '@/lib/auth/session';
import { TIMEPOINT_KEYS, type TimepointKey } from '@lumasense/shared';

export function RatingsTab({ code }: { code: string }): React.JSX.Element {
  const t = useTranslations();
  const session = useSession();
  const [timepoint, setTimepoint] = useState<TimepointKey>('baseline');

  const { data, isPending, isError } = useRatings(code);
  const submitRatings = useSubmitRatings(code, timepoint);
  const submitOverall = useSubmitOverallLevel(code, timepoint);

  const canEdit = session.user?.role === 'slp' || session.user?.role === 'admin';

  if (isError) {
    return (
      <Alert tone="danger" title={t('ui.state.errorTitle')}>
        {t('ui.state.errorBody')}
      </Alert>
    );
  }
  if (isPending) return <Skeleton className="h-80" />;

  const current = data.timepoints.find((entry) => entry.timepoint === timepoint);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="w-full space-y-1.5 sm:w-56">
          <Label htmlFor="timepoint">{t('ui.ratings.timepoint')}</Label>
          <Select
            id="timepoint"
            value={timepoint}
            onChange={(event) => {
              setTimepoint(event.target.value as TimepointKey);
            }}
          >
            {TIMEPOINT_KEYS.map((key) => (
              <option key={key} value={key}>
                {t(`timepoint.${key}.label`)}
              </option>
            ))}
          </Select>
        </div>

        {submitRatings.isSuccess && (
          <p className="text-sm text-status-complete">{t('ui.ratings.saved')}</p>
        )}
        {submitRatings.isError && (
          <p className="text-sm text-destructive">{t('ui.ratings.saveFailed')}</p>
        )}
      </div>

      <RatingsTable
        timepoint={current}
        evidence={data.evidence}
        canEdit={canEdit}
        isSaving={submitRatings.isPending}
        onSave={(ratings) => {
          submitRatings.mutate(ratings);
        }}
      />

      <OverallLevelForm
        timepoint={current}
        canEdit={canEdit}
        isSaving={submitOverall.isPending}
        onSave={(body) => {
          submitOverall.mutate(body);
        }}
      />
    </div>
  );
}
