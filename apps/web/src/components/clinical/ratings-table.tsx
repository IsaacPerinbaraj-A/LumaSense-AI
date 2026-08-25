'use client';

/**
 * The domain rating form.
 *
 * The screen where build spec 2.6 either holds or fails. Two things it must
 * never do:
 *
 * **Offer a score for a masked domain.** The rating buttons are not disabled —
 * they are not rendered at all. A greyed-out "0" still shows a clinician a zero
 * next to a child's name, and greyed-out controls get enabled by a future edit
 * far more easily than absent ones get re-added.
 *
 * **Imply the overall level follows from the six domains.** It is a separate
 * form, below a rule, with its own save button and its own explanation.
 */
import { useTranslations } from 'next-intl';
import { useEffect, useState } from 'react';

import { MaskedBadge, MaskingReasons, EvidenceMeter } from './masking-notice';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Select } from '@/components/ui/select';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { Textarea } from '@/components/ui/textarea';
import type {
  DomainEvidenceInfo,
  DomainRatingEntry,
  DomainRatingInput,
  RatingsAtTimepoint,
} from '@/lib/api/clinical-types';
import {
  DOMAIN_KEYS,
  DOMAIN_RATING_VALUES,
  OVERALL_LEVEL_VALUES,
  type DomainKey,
} from '@lumasense/shared';
import { cn } from '@/lib/utils';

/**
 * Rating value to its catalogue key, so no label is ever written here.
 *
 * Read through {@link ratingKey}: a value outside 0-3 should render as nothing,
 * not as the string "undefined" beside a child's name.
 */
const RATING_KEY: Record<number, string | undefined> = {
  0: 'scale.domain_rating.not_observed.short_label',
  1: 'scale.domain_rating.emerging.short_label',
  2: 'scale.domain_rating.developing.short_label',
  3: 'scale.domain_rating.established.short_label',
};

function ratingKey(rating: number): string {
  return RATING_KEY[rating] ?? '';
}

type Draft = Record<string, { rating: number | null; unrated: boolean }>;

function initialDraft(timepoint: RatingsAtTimepoint | undefined): Draft {
  const draft: Draft = {};
  for (const domain of DOMAIN_KEYS) {
    const entry = timepoint?.ratings.find((r) => r.domain === domain);
    draft[domain] = {
      rating: entry?.rating ?? null,
      unrated: entry?.unrated_reason !== null && entry?.unrated_reason !== undefined,
    };
  }
  return draft;
}

export function RatingsTable({
  timepoint,
  evidence,
  canEdit,
  isSaving,
  onSave,
}: {
  timepoint: RatingsAtTimepoint | undefined;
  evidence: readonly DomainEvidenceInfo[];
  canEdit: boolean;
  isSaving: boolean;
  onSave: (ratings: DomainRatingInput[]) => void;
}): React.JSX.Element {
  const t = useTranslations();
  const [draft, setDraft] = useState<Draft>(() => initialDraft(timepoint));

  // Re-seed when the timepoint changes, or switching tabs would show one
  // timepoint's ratings under another's heading.
  useEffect(() => {
    setDraft(initialDraft(timepoint));
  }, [timepoint]);

  const byDomain = new Map(evidence.map((item) => [item.domain, item]));

  function submit(): void {
    const payload: DomainRatingInput[] = DOMAIN_KEYS.map((domain) => {
      const item = byDomain.get(domain);
      const entry = draft[domain];
      // A fully masked domain always goes up as masked, whatever the form
      // holds: the reason is a fact about the child, not a user choice.
      if (item?.fully_masked === true) {
        return { domain, rating: null, unrated_reason: 'masked' as const };
      }
      if (entry?.unrated === true || entry?.rating === null || entry?.rating === undefined) {
        return { domain, rating: null, unrated_reason: 'insufficient_evidence' as const };
      }
      return { domain, rating: entry.rating, unrated_reason: null };
    });
    onSave(payload);
  }

  return (
    <div className="space-y-4">
      {!canEdit && <Alert tone="info">{t('ui.ratings.readOnly')}</Alert>}

      <Table caption={t('ui.ratings.title')}>
        <TableHeader>
          <TableRow>
            <TableHead className="w-[28%]">{t('ui.ratings.colDomain')}</TableHead>
            <TableHead>{t('ui.ratings.colRating')}</TableHead>
            <TableHead className="w-[22%]">{t('ui.ratings.colEvidence')}</TableHead>
            <TableHead className="w-[18%]">{t('ui.ratings.colRatedBy')}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {DOMAIN_KEYS.map((domain) => (
            <DomainRow
              key={domain}
              domain={domain}
              evidence={byDomain.get(domain)}
              entry={timepoint?.ratings.find((r) => r.domain === domain)}
              draft={draft[domain] ?? { rating: null, unrated: false }}
              canEdit={canEdit}
              onChange={(next) => {
                setDraft((current) => ({ ...current, [domain]: next }));
              }}
            />
          ))}
        </TableBody>
      </Table>

      {canEdit && (
        <div className="flex justify-end">
          <Button onClick={submit} disabled={isSaving}>
            {isSaving ? t('ui.ratings.saving') : t('ui.ratings.save')}
          </Button>
        </div>
      )}
    </div>
  );
}

function DomainRow({
  domain,
  evidence,
  entry,
  draft,
  canEdit,
  onChange,
}: {
  domain: DomainKey;
  evidence: DomainEvidenceInfo | undefined;
  entry: DomainRatingEntry | undefined;
  draft: { rating: number | null; unrated: boolean };
  canEdit: boolean;
  onChange: (next: { rating: number | null; unrated: boolean }) => void;
}): React.JSX.Element {
  const t = useTranslations();
  const maskedEvidence = evidence?.fully_masked === true ? evidence : undefined;

  return (
    <TableRow>
      <TableCell className="align-top">
        <p className="font-medium">{t(`domain.${domain}.label`)}</p>
        {evidence !== undefined && <MaskingReasons evidence={evidence} />}
      </TableCell>

      <TableCell className="align-top">
        {maskedEvidence !== undefined ? (
          // Not disabled — absent. A greyed-out zero is still a zero on screen
          // next to a child's name.
          <div className="space-y-1">
            <MaskedBadge evidence={maskedEvidence} />
            <p className="max-w-sm text-xs text-muted-foreground">
              {t('ui.ratings.notDemonstrableHelp')}
            </p>
          </div>
        ) : canEdit ? (
          <div className="flex flex-wrap items-center gap-1">
            {DOMAIN_RATING_VALUES.map((value) => (
              <button
                key={value}
                type="button"
                aria-pressed={draft.rating === value && !draft.unrated}
                onClick={() => {
                  onChange({ rating: value, unrated: false });
                }}
                className={cn(
                  'rounded-md border px-2.5 py-1 text-xs font-medium transition-colors',
                  draft.rating === value && !draft.unrated
                    ? 'border-primary bg-primary text-primary-foreground'
                    : 'border-input hover:bg-accent',
                )}
              >
                {value} · {t(ratingKey(value))}
              </button>
            ))}
            <button
              type="button"
              aria-pressed={draft.unrated}
              onClick={() => {
                onChange({ rating: null, unrated: true });
              }}
              className={cn(
                'rounded-md border px-2.5 py-1 text-xs font-medium transition-colors',
                draft.unrated
                  ? 'border-status-warning bg-status-warning/15 text-status-warning'
                  : 'border-input hover:bg-accent',
              )}
            >
              {t('ui.ratings.markUnrated')}
            </button>
          </div>
        ) : (
          <ReadOnlyRating entry={entry} />
        )}
      </TableCell>

      <TableCell className="align-top">
        {evidence !== undefined && (
          <div className="space-y-1">
            <EvidenceMeter evidence={evidence} />
            {maskedEvidence === undefined && <MaskedBadge evidence={evidence} />}
          </div>
        )}
      </TableCell>

      <TableCell className="align-top text-xs text-muted-foreground">
        {entry?.rated_by ?? '—'}
      </TableCell>
    </TableRow>
  );
}

function ReadOnlyRating({ entry }: { entry: DomainRatingEntry | undefined }): React.JSX.Element {
  const t = useTranslations();
  if (entry?.unrated_reason !== null && entry?.unrated_reason !== undefined) {
    return (
      <span className="text-sm text-muted-foreground">
        {t(`status.unrated_reason.${entry.unrated_reason}.label`)}
      </span>
    );
  }
  if (entry?.rating === null || entry?.rating === undefined) {
    return <span className="text-sm text-muted-foreground">{t('ui.ratings.notRated')}</span>;
  }
  return (
    <span className="text-sm font-medium">
      {entry.rating} · {t(ratingKey(entry.rating))}
    </span>
  );
}

/**
 * The overall communication level.
 *
 * Deliberately its own form, below a rule, with its own save button. The
 * clinical model is explicit that this is not an average of the six domains,
 * and putting it inside the same form as them would imply otherwise however the
 * code behaved.
 */
function overallKey(level: number): string {
  return OVERALL_KEY[level] ?? '';
}

export function OverallLevelForm({
  timepoint,
  canEdit,
  isSaving,
  onSave,
}: {
  timepoint: RatingsAtTimepoint | undefined;
  canEdit: boolean;
  isSaving: boolean;
  onSave: (body: { level: number; rationale: string | null }) => void;
}): React.JSX.Element {
  const t = useTranslations();
  const [level, setLevel] = useState<string>(String(timepoint?.overall_level ?? ''));
  const [rationale, setRationale] = useState('');

  useEffect(() => {
    setLevel(String(timepoint?.overall_level ?? ''));
  }, [timepoint]);

  return (
    <section className="space-y-3 border-t pt-6">
      <div>
        <h3 className="text-sm font-semibold">{t('ui.ratings.overallTitle')}</h3>
        <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
          {t('ui.ratings.overallHelp')}
        </p>
      </div>

      {canEdit ? (
        <div className="grid gap-3 sm:max-w-lg">
          <div className="space-y-1.5">
            <Label htmlFor="overall-level">{t('scale.overall_level.label')}</Label>
            <Select
              id="overall-level"
              value={level}
              onChange={(event) => {
                setLevel(event.target.value);
              }}
            >
              <option value="">{t('ui.ratings.overallNotSet')}</option>
              {OVERALL_LEVEL_VALUES.map((value) => (
                <option key={value} value={String(value)}>
                  {value} · {t(`scale.overall_level.${overallKey(value)}.label`)}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="overall-rationale">{t('ui.ratings.overallRationale')}</Label>
            <Textarea
              id="overall-rationale"
              value={rationale}
              onChange={(event) => {
                setRationale(event.target.value);
              }}
            />
          </div>

          <div className="flex justify-end">
            <Button
              variant="secondary"
              disabled={isSaving || level === ''}
              onClick={() => {
                onSave({ level: Number(level), rationale: rationale.trim() || null });
              }}
            >
              {t('ui.ratings.overallSave')}
            </Button>
          </div>
        </div>
      ) : (
        <p className="text-sm">
          {timepoint?.overall_level === null || timepoint?.overall_level === undefined
            ? t('ui.ratings.overallNotSet')
            : `${String(timepoint.overall_level)} · ${t(
                `scale.overall_level.${overallKey(timepoint.overall_level)}.label`,
              )}`}
        </p>
      )}
    </section>
  );
}

/**
 * Level number to its catalogue slug.
 *
 * Read through {@link overallKey} rather than indexed directly, so a level that
 * arrives outside 1-5 renders as nothing rather than as `undefined`.
 */
const OVERALL_KEY: Record<number, string | undefined> = {
  1: 'pre_intentional',
  2: 'intentional_pre_symbolic',
  3: 'conventional_gesture',
  4: 'symbolic_aac',
  5: 'emerging_spoken',
};
