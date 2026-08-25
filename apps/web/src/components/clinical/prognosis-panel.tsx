'use client';

/**
 * LumaSense Predict — probability of improvement at a horizon.
 *
 * A prognosis is the easiest thing in this system to over-read, so the panel is
 * built to make three states visibly different rather than three shades of the
 * same bar:
 *
 * **Masked** — the domain is not physically demonstrable. There is no
 * probability, and there never will be.
 *
 * **At ceiling** — already at the top of the scale, so "will it improve" has no
 * meaning. Not a low probability, and not masked. Collapsing this into "0%"
 * would tell a family their child is expected not to improve, when the truth is
 * the question does not apply.
 *
 * **A probability** — always shown with its interval. A point estimate without
 * one invites a clinician to read 55% as a fact about a child rather than as
 * the middle of a range that may run from 21% to 89%.
 */
import { useTranslations } from 'next-intl';

import { Disclaimer } from './chips';
import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import type { DomainImprovementProbability, PredictionResult } from '@/lib/api/types';
import { DOMAIN_KEYS } from '@lumasense/shared';
import { MASKED_STYLE } from '@/lib/tokens';
import { cn } from '@/lib/utils';

/** An interval wider than this is reported as low confidence in words. */
const WIDE_INTERVAL = 0.4;

export function PrognosisPanel({
  prediction,
}: {
  prediction: PredictionResult;
}): React.JSX.Element {
  const t = useTranslations();
  const byDomain = new Map(prediction.domains.map((entry) => [entry.domain, entry]));

  const overallWidth =
    prediction.overall_lower !== null && prediction.overall_upper !== null
      ? prediction.overall_upper - prediction.overall_lower
      : 0;

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold">{t('ui.prognosis.title')}</h2>
        <p className="text-xs text-muted-foreground">
          {t('ui.prognosis.horizonLabel', {
            horizon: t(`timepoint.${prediction.horizon}.label`),
          })}{' '}
          · {t('ui.profile.modelVersion', { version: prediction.model_version })}
        </p>
      </div>

      <Disclaimer text={prediction.disclaimer} />

      {prediction.p_improve_overall !== null && (
        <div className="rounded-lg border p-4">
          <p className="text-sm text-muted-foreground">{t('ui.prognosis.overall')}</p>
          <p className="mt-1 text-3xl font-semibold tabular-nums">
            {Math.round(prediction.p_improve_overall * 100)}%
          </p>
          {prediction.overall_lower !== null && prediction.overall_upper !== null && (
            <p className="text-sm text-muted-foreground">
              {t('ui.prognosis.interval', {
                lower: Math.round(prediction.overall_lower * 100),
                upper: Math.round(prediction.overall_upper * 100),
              })}
            </p>
          )}
          {overallWidth > WIDE_INTERVAL && (
            <Alert tone="warning" className="mt-3">
              <span className="text-xs">{t('ui.prognosis.wideInterval')}</span>
            </Alert>
          )}
        </div>
      )}

      <ul className="space-y-2">
        {DOMAIN_KEYS.map((domain) => {
          const entry = byDomain.get(domain);
          return entry === undefined ? null : <DomainRow key={domain} entry={entry} />;
        })}
      </ul>
    </div>
  );
}

function DomainRow({ entry }: { entry: DomainImprovementProbability }): React.JSX.Element {
  const t = useTranslations();
  const masked = entry.masked_by.length > 0 && entry.probability === null;

  return (
    <li className="rounded-md border p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-medium">{t(`domain.${entry.domain}.label`)}</span>

        {masked ? (
          <span className={cn('rounded-md px-2 py-1 text-xs font-medium', MASKED_STYLE)}>
            {t('status.unrated_reason.masked.label')}
          </span>
        ) : entry.at_ceiling ? (
          // Distinct from both masked and low: the question does not apply.
          <Badge tone="success">{t('ui.prognosis.atCeiling')}</Badge>
        ) : entry.probability === null ? (
          <span className="text-xs text-muted-foreground">{t('ui.prognosis.noEstimate')}</span>
        ) : (
          <span className="text-sm font-semibold tabular-nums">
            {Math.round(entry.probability * 100)}%
          </span>
        )}
      </div>

      {entry.probability !== null && entry.lower !== null && entry.upper !== null && (
        <div className="mt-2 space-y-1">
          <IntervalBar lower={entry.lower} upper={entry.upper} point={entry.probability} />
          <p className="text-xs text-muted-foreground">
            {t('ui.prognosis.interval', {
              lower: Math.round(entry.lower * 100),
              upper: Math.round(entry.upper * 100),
            })}
          </p>
        </div>
      )}

      {entry.at_ceiling && (
        <p className="mt-1 text-xs text-muted-foreground">{t('ui.prognosis.atCeilingHelp')}</p>
      )}
      {masked && (
        <p className="mt-1 text-xs text-muted-foreground">{t('ui.ratings.notDemonstrableHelp')}</p>
      )}
    </li>
  );
}

/**
 * The interval, drawn as a range with the point estimate marked inside it.
 *
 * Deliberately not a single bar. A bar filled to 55% reads as a score; a range
 * with a marker reads as an estimate, which is what it is.
 */
function IntervalBar({
  lower,
  upper,
  point,
}: {
  lower: number;
  upper: number;
  point: number;
}): React.JSX.Element {
  const t = useTranslations();
  return (
    <div
      className="relative h-2 w-full overflow-hidden rounded-full bg-muted"
      role="img"
      aria-label={t('ui.prognosis.interval', {
        lower: Math.round(lower * 100),
        upper: Math.round(upper * 100),
      })}
    >
      <div
        className="absolute inset-y-0 rounded-full bg-primary/25"
        style={{ left: `${String(lower * 100)}%`, width: `${String((upper - lower) * 100)}%` }}
      />
      <div
        className="absolute inset-y-0 w-0.5 bg-primary"
        style={{ left: `${String(point * 100)}%` }}
      />
    </div>
  );
}
