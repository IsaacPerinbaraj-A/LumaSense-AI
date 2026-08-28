'use client';

/**
 * The last look before the recording leaves the device.
 *
 * Two jobs. The parent watches it back — locally, from an object URL that is
 * revoked when this screen closes, so nothing has been uploaded and nothing has
 * been kept. And every pre-upload check is listed, passing ones included: a list
 * of failures alone reads as "these are the things that were checked", when the
 * useful fact is that everything runnable was run and these are what fell short.
 *
 * The rules themselves are `checkRecording` and `canUpload` in
 * `@lumasense/shared`, shared with the mobile app and never reimplemented here.
 * A blocking issue removes the send button; an advisory one is shown and the
 * parent decides.
 *
 * The face check is the one that does not run in a browser. It is listed as
 * "not checked here" rather than omitted or shown as passing, because a check
 * that was skipped is not a check that succeeded — and a parent told their
 * recording is fine, whose recording is then rejected for a face that was never
 * in frame, has lost the session for nothing.
 */
import {
  PRE_UPLOAD_ISSUES,
  QC_DIMENSIONS,
  WEB_UNMEASURED_QC_DIMENSIONS,
  canUpload,
  checkRecording,
  isBlockingIssue,
  parentHintKeyForIssue,
  qcDimensionForIssue,
  type ActivityKey,
  type PreUploadIssue,
  type QcDimensionKey,
} from '@lumasense/shared';
import { CircleAlert, CircleCheck, CircleDashed, CircleX, Send } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useEffect, useState } from 'react';

import type { CapturedRecording } from './camera-recorder';
import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

/** Dimensions the browser cannot measure, as a set the row builder can ask. */
const UNMEASURED: ReadonlySet<string> = new Set<string>(WEB_UNMEASURED_QC_DIMENSIONS);

/**
 * Every dimension the browser does check, in the order the rules run.
 *
 * Derived from the shared issue map rather than listed by hand, so a rule added
 * to `recording-rules.ts` appears here without anyone remembering to add it.
 * Duplicates are dropped — too short and too long are one duration verdict.
 */
const CHECKED_DIMENSIONS: readonly QcDimensionKey[] = [
  ...new Set<QcDimensionKey>(Object.values(PRE_UPLOAD_ISSUES)),
].filter((dimension) => !UNMEASURED.has(dimension));

/** How one row reads: it passed, it must change, it is advice, or it did not run. */
type RowState = 'ok' | 'problem' | 'advisory' | 'skipped';

const ROW_CHIPS: Readonly<
  Record<
    RowState,
    {
      labelKey: string;
      tone: 'success' | 'danger' | 'warning' | 'neutral';
      Icon: typeof CircleCheck;
    }
  >
> = {
  ok: { labelKey: 'ui.record.checkOk', tone: 'success', Icon: CircleCheck },
  problem: { labelKey: 'ui.record.checkProblem', tone: 'danger', Icon: CircleX },
  advisory: { labelKey: 'ui.record.checkAdvisory', tone: 'warning', Icon: CircleAlert },
  skipped: { labelKey: 'ui.record.checkSkipped', tone: 'neutral', Icon: CircleDashed },
};

/**
 * Whether pre-upload checks may be overridden on this build.
 *
 * Exists because testing the send path otherwise means recording a full two
 * minutes of A5 to reach a button. It is deliberately awkward to switch on and
 * impossible to leave on by accident:
 *
 *  * `NODE_ENV !== 'production'` — a production build makes this constant
 *    `false` literally, so the branch is dead code and the bundler removes it.
 *    No deployment can enable it, whatever its environment holds.
 *  * `NEXT_PUBLIC_RELAX_DURATION_CHECKS === '1'` — and a developer must still
 *    ask for it by name in `.env.local`.
 *
 * Both must hold. Neither alone does anything.
 */
const DEV_BYPASS_CHECKS =
  process.env.NODE_ENV !== 'production' && process.env['NEXT_PUBLIC_RELAX_DURATION_CHECKS'] === '1';

export function RecordingReview({
  activity,
  recording,
  onRecordAgain,
  onSend,
  sendRefused = false,
}: {
  activity: ActivityKey;
  recording: CapturedRecording;
  onRecordAgain: () => void;
  onSend: () => void;
  /**
   * Whether the last attempt was refused for a reason a second attempt cannot
   * change — a file too large, a media type the server will not take, a slot
   * that already holds a recording.
   *
   * The pre-upload checks cannot know this: they measure the footage, and the
   * footage is fine. Without it the caller suppresses its own retry button and
   * this screen renders "Send recording" directly beneath the refusal, which is
   * the same empty offer one component further down the page.
   */
  sendRefused?: boolean;
}): React.JSX.Element {
  const t = useTranslations();
  const [playbackUrl, setPlaybackUrl] = useState<string | null>(null);
  const [acknowledged, setAcknowledged] = useState(false);

  // Created and revoked together. A blob URL that outlives the element holding
  // it keeps a recording of a child alive in the tab for as long as it is open.
  useEffect(() => {
    const url = URL.createObjectURL(recording.blob);
    setPlaybackUrl(url);
    return () => {
      URL.revokeObjectURL(url);
    };
  }, [recording.blob]);

  const issues = checkRecording(activity, recording.measurements);
  const sendable = canUpload(issues);

  // One issue per dimension: the checks are written so at most one fires per
  // dimension, and the last one wins if that ever stops being true.
  const byDimension = new Map<string, PreUploadIssue>();
  for (const issue of issues) {
    byDimension.set(qcDimensionForIssue(issue), issue);
  }

  const advisoryOnly = sendable && issues.length > 0;
  // The override does NOT touch `issues` or `sendable`. The rules still run,
  // still measure, and still report exactly what they found — the only thing
  // that changes is whether the send button appears despite them. Filtering a
  // rule out, or feeding `checkRecording` a duration nobody measured, would
  // make the review screen lie about the footage; this way it tells the truth
  // and a developer overrides it in full view of what they are overriding.
  const showSend =
    (sendable || DEV_BYPASS_CHECKS) && !sendRefused && (!advisoryOnly || acknowledged);

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-2xl font-semibold">{t('ui.record.reviewTitle')}</h1>
        <p className="text-sm text-muted-foreground">{t('ui.record.reviewBody')}</p>
      </header>

      {playbackUrl !== null && (
        <video
          src={playbackUrl}
          controls
          playsInline
          aria-label={t('ui.record.playbackLabel')}
          className="aspect-video w-full rounded-lg bg-black"
        >
          <track kind="captions" />
        </video>
      )}

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">{t('ui.record.checksTitle')}</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="space-y-3">
            {CHECKED_DIMENSIONS.map((dimension) => {
              const issue = byDimension.get(dimension);
              const state: RowState =
                issue === undefined ? 'ok' : isBlockingIssue(issue) ? 'problem' : 'advisory';
              return (
                <CheckRow
                  key={dimension}
                  dimension={dimension}
                  state={state}
                  hint={issue === undefined ? null : t(parentHintKeyForIssue(issue))}
                />
              );
            })}
            {WEB_UNMEASURED_QC_DIMENSIONS.map((dimension) => (
              <CheckRow key={dimension} dimension={dimension} state="skipped" hint={null} />
            ))}
          </ul>
        </CardContent>
      </Card>

      <Alert tone="info" title={t('ui.record.checksAfterUploadTitle')}>
        {t('ui.record.checksAfterUploadBody')}
      </Alert>

      {!sendable && (
        <Alert tone="danger" title={t('ui.record.blockedTitle')}>
          {t('ui.record.blockedBody')}
        </Alert>
      )}

      {advisoryOnly && !acknowledged && (
        <Alert tone="warning" title={t('ui.record.advisoryTitle')}>
          <p>{t('ui.record.advisoryBody')}</p>
          <div className="flex flex-col gap-2 pt-2 sm:flex-row">
            <Button
              size="lg"
              onClick={() => {
                setAcknowledged(true);
              }}
            >
              {t('ui.record.keep')}
            </Button>
            <Button size="lg" variant="outline" onClick={onRecordAgain}>
              {t('ui.record.recordAgain')}
            </Button>
          </div>
        </Alert>
      )}

      {DEV_BYPASS_CHECKS && !sendable && (
        /* Not a catalogue string, on purpose. This cannot reach a family — the
           constant is false in every production build — and translating it
           would dress a development shortcut up as a supported mode. It is
           loud because a demo given with this switched on would show checks
           passing that did not. */
        <Alert tone="danger" title="Development build: checks bypassed">
          This recording did not pass its checks. The send button is showing because
          NEXT_PUBLIC_RELAX_DURATION_CHECKS is set. Never demonstrate or collect real recordings on
          this build.
        </Alert>
      )}

      <div className="space-y-2">
        <div className="flex flex-col gap-3 sm:flex-row-reverse sm:justify-start">
          {showSend && (
            <Button size="lg" className="w-full sm:w-auto" onClick={onSend}>
              <Send className="h-5 w-5" aria-hidden="true" />
              {t('ui.record.upload')}
            </Button>
          )}
          <Button size="lg" variant="outline" className="w-full sm:w-auto" onClick={onRecordAgain}>
            {t('ui.record.recordAgain')}
          </Button>
        </div>
        <p className="text-xs text-muted-foreground">{t('ui.record.recordAgainHint')}</p>
        <p className="text-xs text-muted-foreground">{t('ui.record.leaveWarning')}</p>
      </div>
    </div>
  );
}

/**
 * One check, its verdict, and what to do about it.
 *
 * The dimension's name and the sentence explaining how to fix it are both the
 * catalogue's — `qc.<group>.<dimension>.label` and `.parent_hint` — so a parent
 * reads the same words here that they would read in a re-record request. Only
 * the four verdict chips are interface chrome.
 */
function CheckRow({
  dimension,
  state,
  hint,
}: {
  dimension: QcDimensionKey;
  state: RowState;
  hint: string | null;
}): React.JSX.Element {
  const t = useTranslations();
  const chip = ROW_CHIPS[state];
  const { Icon } = chip;

  return (
    <li className="space-y-1">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="flex items-center gap-2 text-sm">
          <Icon className="h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
          {/* QC keys are grouped by the dimension's GROUP, which comes from the
              generated spec — qc.video.orientation.label, never a literal
              "dimension" segment. */}
          {t(`qc.${QC_DIMENSIONS[dimension].group}.${dimension}.label`)}
        </span>
        <Badge tone={chip.tone}>{t(chip.labelKey)}</Badge>
      </div>
      {hint !== null && <p className="pl-6 text-xs text-muted-foreground">{hint}</p>}
    </li>
  );
}
