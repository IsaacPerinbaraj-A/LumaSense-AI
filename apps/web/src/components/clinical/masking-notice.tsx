'use client';

/**
 * The capability-masking notice.
 *
 * This component is the point where build spec 2.6 becomes something a
 * clinician actually sees. It has to hold two lines apart that a hurried
 * reading would collapse:
 *
 * **Not physically demonstrable** — the child cannot perform this behaviour.
 * Nothing can change that, and no rating will ever be offered. Never phrased as
 * absent, reduced or unobserved communication.
 *
 * **Not enough evidence** — the behaviour may well be there; the recordings did
 * not capture enough of it. Recording again may resolve it.
 *
 * The distinction is why the two states get different wording, different icons
 * and different tones. A clinician who reads "masked" as "the child scored
 * nothing" has been told something false about a family's child.
 */
import { Ban, CircleHelp } from 'lucide-react';
import { useTranslations } from 'next-intl';

import type { DomainEvidenceInfo } from '@/lib/api/clinical-types';
import { MASKED_STYLE } from '@/lib/tokens';
import { cn } from '@/lib/utils';

export function MaskedBadge({
  evidence,
  className,
}: {
  evidence: DomainEvidenceInfo;
  className?: string;
}): React.JSX.Element | null {
  const t = useTranslations();

  if (evidence.fully_masked) {
    return (
      <span
        className={cn(
          'inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium',
          MASKED_STYLE,
          className,
        )}
        // Deliberately neutral, not an error colour: this is a fact about a
        // child's body, not a failure of anything.
        title={t('ui.ratings.notDemonstrableHelp')}
      >
        <Ban className="h-3.5 w-3.5" aria-hidden="true" />
        {t('status.unrated_reason.masked.label')}
      </span>
    );
  }

  if (evidence.would_be_unrated_as === 'insufficient_evidence') {
    return (
      <span
        className={cn(
          'inline-flex items-center gap-1.5 rounded-md bg-status-warning/15 px-2 py-1',
          'text-xs font-medium text-status-warning',
          className,
        )}
        title={t('ui.ratings.thinEvidenceHelp')}
      >
        <CircleHelp className="h-3.5 w-3.5" aria-hidden="true" />
        {t('status.unrated_reason.insufficient_evidence.label')}
      </span>
    );
  }

  return null;
}

/**
 * How much of a domain survived masking.
 *
 * Shown as a count rather than a bar alone: "4 of 11 measures available" tells a
 * clinician something they can act on, where a 36%-full bar invites them to read
 * it as a score.
 */
export function EvidenceMeter({ evidence }: { evidence: DomainEvidenceInfo }): React.JSX.Element {
  const t = useTranslations();
  const percent = Math.round(evidence.coverage * 100);

  return (
    <div className="flex items-center gap-2">
      <div
        className="h-1.5 w-16 shrink-0 overflow-hidden rounded-full bg-muted"
        role="img"
        aria-label={t('ui.ratings.evidenceCoverage', {
          available: evidence.available_features,
          total: evidence.total_features,
        })}
      >
        <div
          className={cn(
            'h-full rounded-full',
            evidence.fully_masked
              ? 'bg-muted-foreground/40'
              : evidence.sufficient_for_automatic_rating
                ? 'bg-status-complete'
                : 'bg-status-warning',
          )}
          style={{ width: `${String(Math.max(percent, 2))}%` }}
        />
      </div>
      <span className="whitespace-nowrap text-xs text-muted-foreground">
        {evidence.available_features}/{evidence.total_features}
      </span>
    </div>
  );
}

/**
 * The flags responsible for masking, named in plain language.
 *
 * A domain that says only "excluded" is not explainable to a family. Naming the
 * flag lets an SLP say *why* — and lets them notice when a flag is wrong.
 */
export function MaskingReasons({
  evidence,
}: {
  evidence: DomainEvidenceInfo;
}): React.JSX.Element | null {
  const t = useTranslations();
  if (evidence.masked_by.length === 0) return null;

  return (
    <p className="text-xs text-muted-foreground">
      <span className="font-medium">{t('ui.ratings.maskedBecause')}</span>{' '}
      {evidence.masked_by.map((flag) => t(`capability_flag.${flag}.masked_reason`)).join(' · ')}
    </p>
  );
}
