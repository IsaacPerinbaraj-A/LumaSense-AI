'use client';

/**
 * The Clinical tab: the baseline assessment and the capability flags.
 *
 * The capability flags get their own section with an explanation, because they
 * are the input that decides what the rest of the system will and will not
 * score. A clinician who does not understand why a domain is masked will look
 * for the bug here.
 */
import { Check, Minus } from 'lucide-react';
import { useTranslations } from 'next-intl';

import { Alert } from '@/components/ui/alert';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import type { ParticipantDetail } from '@/lib/api/types';
import { CAPABILITY_FLAG_KEYS } from '@lumasense/shared';
import { cn } from '@/lib/utils';

/** The clinical variables shown, in the spec's order. */
const VARIABLES = [
  'developmental_level',
  'motor_status',
  'upper_limb_functional_status',
  'hearing_status',
  'vision_status',
  'aac_use_access',
] as const;

export function ClinicalTab({ detail }: { detail: ParticipantDetail }): React.JSX.Element {
  const t = useTranslations();
  const baseline = detail.baseline;

  if (baseline === null) {
    return <Alert tone="info">{t('ui.workspace.noBaseline')}</Alert>;
  }

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t('ui.baseline.title')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          <Row
            label={t('clinical_variable.age_months.label')}
            value={String(baseline.age_months)}
          />
          {VARIABLES.map((variable) => {
            // Every one of these is a string enum on the wire; the index
            // signature just does not say so.
            const value: string = baseline[variable];
            return (
              <Row
                key={variable}
                label={t(`clinical_variable.${variable}.label`)}
                value={t(`clinical_variable.${variable}.${value}.label`)}
              />
            );
          })}
          <div className="border-t pt-3">
            <p className="text-muted-foreground">{t('ui.baseline.communicationModes')}</p>
            <ul className="mt-1 flex flex-wrap gap-1.5">
              {baseline.current_communication_mode.map((mode) => (
                <li
                  key={mode}
                  className="rounded-full bg-muted px-2 py-0.5 text-xs text-muted-foreground"
                >
                  {t(`clinical_variable.current_communication_mode.${mode}.label`)}
                </li>
              ))}
            </ul>
          </div>
          {baseline.assessed_by !== null && (
            <Row label={t('ui.baseline.assessedBy')} value={baseline.assessed_by} />
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t('ui.baseline.capabilityTitle')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <p className="text-sm text-muted-foreground">{t('ui.baseline.capabilityHelp')}</p>
          <ul className="space-y-2">
            {CAPABILITY_FLAG_KEYS.map((flag) => {
              const value = baseline.capability_flags[flag];
              // `upper_limb_restricted` has inverted polarity: true is the
              // limiting state, where every other flag limits when false.
              const limiting = flag === 'upper_limb_restricted' ? value : !value;
              return (
                <li key={flag} className="flex items-start gap-2.5 text-sm">
                  <span
                    className={cn(
                      'mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full',
                      limiting ? 'bg-muted text-muted-foreground' : 'bg-status-complete/15',
                    )}
                    aria-hidden="true"
                  >
                    {limiting ? (
                      <Minus className="h-3 w-3" />
                    ) : (
                      <Check className="h-3 w-3 text-status-complete" />
                    )}
                  </span>
                  <div>
                    <p className={cn(limiting && 'text-muted-foreground')}>
                      {t(`capability_flag.${flag}.label`)}
                    </p>
                    {limiting && flag !== 'uses_aac' && (
                      <p className="text-xs text-muted-foreground">
                        {t(`capability_flag.${flag}.masked_reason`)}
                      </p>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }): React.JSX.Element {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b pb-2 last:border-0">
      <span className="text-muted-foreground">{label}</span>
      <span className="text-right font-medium">{value}</span>
    </div>
  );
}
