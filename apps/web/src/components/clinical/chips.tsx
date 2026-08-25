'use client';

/**
 * Clinical chips: status, rating, level, confidence, and the masked notice.
 *
 * Every label comes from the generated message catalogue and every colour from
 * the spec's `color_token`, so nothing here restates a clinical string or invents
 * a colour. That is what makes status colouring consistent across the app (build
 * spec Section 6) rather than consistent by discipline.
 *
 * The masked chip is the one to read carefully. Build spec 2.6 requires a
 * behaviour the child cannot physically demonstrate to be shown as
 * "Not physically demonstrable" — never as 0, never as "not observed", and never
 * styled as an error.
 */
import { useTranslations } from 'next-intl';

import { MASKED_STYLE, statusStyle, tokenStyle } from '@/lib/tokens';
import { cn } from '@/lib/utils';
import type {
  CapabilityFlagKey,
  DomainRating,
  OverallLevel,
  UnratedReason,
} from '@lumasense/shared';

const CHIP =
  'inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ' +
  'whitespace-nowrap';

interface ChipProps {
  className?: string | undefined;
}

/** A status chip for any status enum value. */
export function StatusChip({
  enumKey,
  value,
  className,
}: ChipProps & { enumKey: string; value: string }): React.JSX.Element {
  const t = useTranslations();
  return (
    <span className={cn(CHIP, className)} style={statusStyle(enumKey, value)}>
      {t(`status.${enumKey}.${value}.label`)}
    </span>
  );
}

/**
 * A video status chip.
 *
 * When a re-record has been requested the derived chip replaces the status,
 * because that is the state the SLP needs to act on — the underlying status is
 * secondary and shown in the QC drawer.
 */
export function VideoStatusChip({
  status,
  rerecordRequested,
  className,
}: ChipProps & { status: string; rerecordRequested: boolean }): React.JSX.Element {
  return (
    <StatusChip
      enumKey="video_status"
      value={rerecordRequested ? 'rerecord_requested' : status}
      className={className}
    />
  );
}

/** Message-key for each point on the 0-3 domain rating scale. */
const RATING_KEY: Record<DomainRating, string> = {
  0: 'not_observed',
  1: 'emerging',
  2: 'developing',
  3: 'established',
};

/** A domain rating chip, 0-3. */
export function RatingChip({
  rating,
  className,
}: ChipProps & { rating: DomainRating }): React.JSX.Element {
  const t = useTranslations();
  return (
    <span className={cn(CHIP, className)} style={tokenStyle(`rating-${String(rating)}`)}>
      {t(`scale.domain_rating.${RATING_KEY[rating]}.short_label`)}
    </span>
  );
}

/** Message-key for each point on the 1-5 overall communication level scale. */
const LEVEL_KEY: Record<OverallLevel, string> = {
  1: 'pre_intentional',
  2: 'intentional_pre_symbolic',
  3: 'conventional_gesture',
  4: 'symbolic_aac',
  5: 'emerging_spoken',
};

/** An overall communication level chip, 1-5. */
export function LevelChip({
  level,
  className,
}: ChipProps & { level: OverallLevel }): React.JSX.Element {
  const t = useTranslations();
  return (
    <span className={cn(CHIP, className)} style={tokenStyle(`level-${String(level)}`)}>
      {level}. {t(`scale.overall_level.${LEVEL_KEY[level]}.label`)}
    </span>
  );
}

/** Which side produced a rating: the SLP, or the AI. */
export function SourceChip({
  source,
  className,
}: ChipProps & { source: 'slp' | 'ai' }): React.JSX.Element {
  const t = useTranslations();
  return (
    <span className={cn(CHIP, className)} style={statusStyle('rating_source', source)}>
      {t(`status.rating_source.${source}.label`)}
    </span>
  );
}

/**
 * Why a domain carries no rating.
 *
 * The two reasons are visually and textually distinct on purpose. `masked` is
 * permanent and is not a deficit; `insufficient_evidence` is temporary and tells
 * the SLP that more usable recordings would resolve it. Showing one empty state
 * for both would invite a re-record request for something re-recording cannot fix.
 */
export function UnratedChip({
  reason,
  maskedBy,
  className,
}: ChipProps & {
  reason: UnratedReason;
  maskedBy?: readonly CapabilityFlagKey[];
}): React.JSX.Element {
  const t = useTranslations();

  if (reason === 'masked') {
    const because = (maskedBy ?? [])
      .map((flag) => t(`capability_flag.${flag}.masked_reason`))
      .join(' · ');
    return (
      <span
        className={cn(CHIP, 'border', className)}
        style={MASKED_STYLE}
        title={because.length > 0 ? because : undefined}
      >
        {/* Verbatim from the clinical spec (build spec 2.6). */}
        {t('wording.not_physically_demonstrable')}
      </span>
    );
  }

  return (
    <span className={cn(CHIP, className)} style={statusStyle('unrated_reason', reason)}>
      {t(`status.unrated_reason.${reason}.label`)}
    </span>
  );
}

/**
 * A confidence bar with its band label.
 *
 * Always shows the number as well as the bar. A bar alone reads as a vague
 * impression, and a clinician deciding whether to trust an AI rating needs the
 * actual figure.
 */
export function ConfidenceBar({
  confidence,
  className,
}: ChipProps & { confidence: number }): React.JSX.Element {
  const t = useTranslations();
  const band = confidence < 0.5 ? 'low' : confidence < 0.75 ? 'moderate' : 'high';
  const percentage = Math.round(confidence * 100);

  return (
    <div className={cn('flex items-center gap-2', className)}>
      <div
        className="h-1.5 w-16 overflow-hidden rounded-full bg-muted"
        role="progressbar"
        aria-valuenow={percentage}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={t('ui.clinical.confidence')}
      >
        <div
          className="h-full rounded-full"
          style={{
            width: `${String(percentage)}%`,
            backgroundColor: `hsl(var(--confidence-${band}-fg))`,
          }}
        />
      </div>
      <span className="text-xs tabular-nums text-muted-foreground">{percentage}%</span>
      <span className="sr-only">{t(`scale.confidence_band.${band}.label`)}</span>
    </div>
  );
}

/**
 * The verbatim disclaimer (build spec 2.10).
 *
 * Rendered on every screen that shows AI output. The text is taken from the
 * message catalogue, which is generated from the clinical spec, so it cannot
 * drift from the contractual wording.
 */
export function Disclaimer({ className, text }: ChipProps & { text?: string }): React.JSX.Element {
  const t = useTranslations();
  return (
    <p className={cn('text-xs text-muted-foreground', className)} role="note">
      {/* The stored text when a result carries one: what a clinician saw must
          not change when the catalogue wording is revised. */}
      {text ?? t('wording.disclaimer')}
    </p>
  );
}
