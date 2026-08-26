'use client';

/**
 * LumaSense Profile — the model's inferred domain ratings.
 *
 * Three rules this panel exists to hold:
 *
 * **The disclaimer is rendered verbatim, always, and never conditionally.** It
 * is stored on the result row rather than read from the current spec, so what a
 * clinician saw stays what they saw.
 *
 * **A masked domain shows no rating and no confidence**, names the flags
 * responsible, and is styled neutrally. It is a fact about a child's body, not
 * a low score.
 *
 * **Confidence is shown next to every rating, never behind a hover.** A rating
 * of 2 at 41% confidence and a rating of 2 at 88% confidence are different
 * clinical statements, and a number without its confidence reads as the second.
 */
import { useTranslations } from 'next-intl';

import { ConfidenceBar, Disclaimer, RatingChip } from './chips';
import { MaskedBadge } from './masking-notice';
import { Alert } from '@/components/ui/alert';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import type { DomainEvidenceInfo } from '@/lib/api/clinical-types';
import type { DomainProfileResult, ProfileResult } from '@/lib/api/types';
import { DOMAIN_KEYS } from '@lumasense/shared';
import { MASKED_STYLE } from '@/lib/tokens';
import { cn } from '@/lib/utils';

/** Below this, the panel says so rather than letting the bar speak for itself. */
const LOW_CONFIDENCE = 0.6;

export function ProfilePanel({ profile }: { profile: ProfileResult }): React.JSX.Element {
  const t = useTranslations();
  const byDomain = new Map(profile.domains.map((entry) => [entry.domain, entry]));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">{t('ui.profile.title')}</h2>
          <p className="text-xs text-muted-foreground">
            {t('ui.profile.modelVersion', { version: profile.model_version })}
            {profile.mode === 'mock' && ` · ${t('ui.profile.mockMode')}`}
          </p>
        </div>
        <OverallSummary profile={profile} />
      </div>

      {/* Verbatim, from the result row. Never conditional, never abbreviated. */}
      <Disclaimer text={profile.disclaimer} />

      <div className="grid gap-3 sm:grid-cols-2">
        {DOMAIN_KEYS.map((domain) => {
          const entry = byDomain.get(domain);
          return entry === undefined ? null : <DomainCard key={domain} entry={entry} />;
        })}
      </div>
    </div>
  );
}

function OverallSummary({ profile }: { profile: ProfileResult }): React.JSX.Element {
  const t = useTranslations();

  if (profile.overall_level === null) {
    // Not a failure: a correct refusal to state a level from too little.
    return (
      <div className={cn('rounded-md px-3 py-2 text-sm', MASKED_STYLE)}>
        {t('ui.profile.noOverallLevel')}
      </div>
    );
  }

  const band = profile.overall_uncertainty_band;
  return (
    <div className="text-right">
      <p className="text-sm text-muted-foreground">{t('scale.overall_level.label')}</p>
      <p className="text-2xl font-semibold tabular-nums">{profile.overall_level}</p>
      {band !== null && (
        <p className="text-xs text-muted-foreground">
          {t('ui.profile.uncertaintyBand', { lower: band[0], upper: band[1] })}
        </p>
      )}
    </div>
  );
}

function DomainCard({ entry }: { entry: DomainProfileResult }): React.JSX.Element {
  const t = useTranslations();
  const masked = entry.unrated_reason !== null;
  const lowConfidence = entry.confidence !== null && entry.confidence < LOW_CONFIDENCE;

  // The panel receives no evidence object, so build the minimum the badge needs
  // from what the result already states about itself.
  const evidence: DomainEvidenceInfo = {
    domain: entry.domain,
    total_features: 0,
    available_features: 0,
    coverage: 0,
    fully_masked: entry.unrated_reason === 'masked',
    sufficient_for_automatic_rating: false,
    would_be_unrated_as: entry.unrated_reason,
    masked_by: [...entry.masked_by],
  };

  return (
    <Card className={cn(masked && 'border-dashed')}>
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center justify-between gap-2 text-sm">
          <span>{t(`domain.${entry.domain}.label`)}</span>
          {masked ? <MaskedBadge evidence={evidence} /> : <RatingChip rating={entry.rating ?? 0} />}
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-2 text-sm">
        {masked ? (
          <>
            <p className="text-xs text-muted-foreground">
              {entry.unrated_reason === 'masked'
                ? t('ui.ratings.notDemonstrableHelp')
                : t('ui.ratings.thinEvidenceHelp')}
            </p>
            {entry.masked_by.length > 0 && (
              <p className="text-xs text-muted-foreground">
                <span className="font-medium">{t('ui.ratings.maskedBecause')}</span>{' '}
                {entry.masked_by
                  .map((flag) => t(`capability_flag.${flag}.masked_reason`))
                  .join(' · ')}
              </p>
            )}
          </>
        ) : (
          <>
            {entry.confidence !== null && <ConfidenceBar confidence={entry.confidence} />}
            {lowConfidence && (
              <Alert tone="warning" className="py-2">
                <span className="text-xs">{t('ui.profile.lowConfidence')}</span>
              </Alert>
            )}
            {entry.explanation.length > 0 && (
              <div>
                <p className="text-xs font-medium text-muted-foreground">
                  {t('ui.profile.contributors')}
                </p>
                <ul className="mt-1 space-y-1">
                  {entry.explanation.slice(0, 3).map((factor) => (
                    <li key={factor.feature_key} className="flex items-start gap-1.5 text-xs">
                      <span
                        aria-hidden="true"
                        className={cn(
                          'mt-1 h-1.5 w-1.5 shrink-0 rounded-full',
                          factor.direction === 'increases'
                            ? 'bg-status-complete'
                            : 'bg-status-warning',
                        )}
                      />
                      <span className="text-muted-foreground">{factor.plain_language}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
}
