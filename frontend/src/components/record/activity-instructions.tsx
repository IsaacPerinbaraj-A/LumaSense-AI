'use client';

/**
 * What the parent is asked to do, before the camera opens.
 *
 * Every word of the instruction itself comes from the clinical catalogue —
 * `activity.aN.parent_instructions.*` and `activity.aN.parent_warnings.*`. Only
 * the headings are interface chrome. That boundary is the point: the warnings in
 * particular are protocol ("do not touch or guide your child"), and an activity
 * recorded against a paraphrase is an activity recorded against a different
 * assessment.
 *
 * The screen shows one thing at a time and ends in one button. A parent reads
 * this holding a phone with a child in front of them.
 */
import {
  ACTIVITIES,
  RECORDING_ENVIRONMENT,
  RECORDING_MUST_CAPTURE,
  type ActivityKey,
} from '@lumasense/shared';
import { Camera, TriangleAlert } from 'lucide-react';
import { useTranslations } from 'next-intl';
import Link from 'next/link';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { cn } from '@/lib/utils';

/** Where the parent is in the four-step flow. */
export type RecordingStep = 'instructions' | 'record' | 'review' | 'send';

const STEPS: readonly { step: RecordingStep; labelKey: string }[] = [
  { step: 'instructions', labelKey: 'ui.record.stepInstructions' },
  { step: 'record', labelKey: 'ui.record.stepRecord' },
  { step: 'review', labelKey: 'ui.record.stepReview' },
  { step: 'send', labelKey: 'ui.record.stepSend' },
];

/**
 * The four steps, with the current one marked.
 *
 * Lives here rather than in the route because it is the same promise the
 * instructions make — this is what is about to happen, and nothing is sent until
 * the last step. A parent who cannot see how many steps remain assumes the
 * recording has already left the device.
 */
export function RecordingSteps({ current }: { current: RecordingStep }): React.JSX.Element {
  const t = useTranslations();
  const currentIndex = STEPS.findIndex((entry) => entry.step === current);

  return (
    <ol aria-label={t('ui.record.stepsLabel')} className="flex flex-wrap gap-2 text-xs">
      {STEPS.map((entry, index) => {
        const done = index < currentIndex;
        const active = entry.step === current;
        return (
          <li
            key={entry.step}
            aria-current={active ? 'step' : undefined}
            className={cn(
              'rounded-full px-3 py-1 font-medium',
              active
                ? 'bg-primary text-primary-foreground'
                : done
                  ? 'bg-muted text-foreground'
                  : 'bg-muted text-muted-foreground',
            )}
          >
            {t(entry.labelKey)}
          </li>
        );
      })}
    </ol>
  );
}

export function ActivityInstructions({
  code,
  activity,
  onBegin,
}: {
  code: string;
  activity: ActivityKey;
  onBegin: () => void;
}): React.JSX.Element {
  const t = useTranslations();
  const info = ACTIVITIES[activity];

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
          {t('ui.record.activityNumber', { number: info.number })}
        </p>
        <h1 className="text-2xl font-semibold leading-tight">{t(`activity.${activity}.title`)}</h1>
        <p className="text-sm text-muted-foreground">
          {t('ui.record.lengthLabel')}: {t(`activity.${activity}.approx_duration_label`)}
        </p>
      </header>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">{t('ui.record.instructionsTitle')}</CardTitle>
        </CardHeader>
        <CardContent>
          <ol className="list-decimal space-y-2 pl-5 text-sm leading-relaxed">
            {/* Indexed keys, because the catalogue stores each step as its own
                entry: activity.a1.parent_instructions.0 and so on. The generated
                constant is read only for how many there are - the text on screen
                is the translated one. The index is a stable key here for the same
                reason: the list is a fixed catalogue entry, never reordered. */}
            {info.parentInstructions.map((_line, index) => (
              <li key={`${activity}-instruction-${String(index)}`}>
                {t(`activity.${activity}.parent_instructions.${String(index)}`)}
              </li>
            ))}
          </ol>
        </CardContent>
      </Card>

      {info.parentWarnings.length > 0 && (
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <TriangleAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
              {t('ui.record.warningsTitle')}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="list-disc space-y-2 pl-5 text-sm leading-relaxed">
              {info.parentWarnings.map((_line, index) => (
                <li key={`${activity}-warning-${String(index)}`}>
                  {t(`activity.${activity}.parent_warnings.${String(index)}`)}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}

      {/* `lang="en"` on both lists below, and it is not decoration. The recording
          specification's checklists live in shared/spec/activities.json as plain
          English strings with no entries in the i18n inventory, so a Tamil-locale
          parent reads them in English. Marking the language at least stops a
          screen reader announcing English words with a Tamil voice. Translating
          them properly means adding keys to the spec, which regenerates every
          artefact and moves SPEC_DIGEST - an open question for NIEPMD, not
          something to paper over with a second wording invented here. */}
      <div className="grid gap-4 sm:grid-cols-2">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">{t('ui.record.mustCaptureTitle')}</CardTitle>
          </CardHeader>
          <CardContent>
            <ul lang="en" className="list-disc space-y-1 pl-5 text-sm">
              {RECORDING_MUST_CAPTURE.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">{t('ui.record.environmentTitle')}</CardTitle>
          </CardHeader>
          <CardContent>
            <ul lang="en" className="list-disc space-y-1 pl-5 text-sm">
              {RECORDING_ENVIRONMENT.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row-reverse sm:justify-start">
        <Button size="lg" onClick={onBegin} className="w-full sm:w-auto">
          <Camera className="h-5 w-5" aria-hidden="true" />
          {t('ui.record.begin')}
        </Button>
        <Button asChild variant="ghost" size="lg" className="w-full sm:w-auto">
          <Link href={`/record/${code}`}>{t('ui.record.backToActivities')}</Link>
        </Button>
      </div>
    </div>
  );
}
