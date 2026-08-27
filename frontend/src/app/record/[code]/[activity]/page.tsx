'use client';

/**
 * One activity, start to finish: what to do, record it, check it, send it.
 *
 * Four steps and one decision on each. A parent is holding a phone with a child
 * in front of them, and a screen that asks two things at once gets neither.
 *
 * The recording never leaves the device until the last step, and this page is
 * what holds it in between — which is why it warns before a page unload and says
 * plainly when the connection has gone. Nothing here is resumable: the upload is
 * a single request, so a send that was stopped sent nothing, and the wording
 * says that rather than leaving a family to guess.
 *
 * Everything this screen refuses to do, it refuses because the API refuses it
 * too: a parent cannot open a session, cannot replace a recording the clinic has
 * not asked for again, and cannot reach another family's child — that last one
 * shows here as a child simply not being in `/me/children`, which is the same
 * answer the API gives and deliberately not a 403.
 */
import { ACTIVITY_KEYS } from '@lumasense/shared';
import { ArrowLeft } from 'lucide-react';
import { useTranslations } from 'next-intl';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import { useCallback, useEffect, useRef, useState } from 'react';

import {
  ActivityInstructions,
  RecordingSteps,
  type RecordingStep,
} from '@/components/record/activity-instructions';
import { activityState } from '@/components/record/activity-status';
import { CameraRecorder, type CapturedRecording } from '@/components/record/camera-recorder';
import { FilePicker } from '@/components/record/file-picker';
import { RecordingReview } from '@/components/record/recording-review';
import {
  UploadProgress,
  isUploadCancelled,
  isUploadRetryable,
  uploadErrorMessageKey,
} from '@/components/record/upload-progress';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { ApiError, type UploadProgress as UploadProgressValue } from '@/lib/api/client';
import {
  useCreateUploadTicket,
  useMyChildren,
  useSessions,
  useUploadRecording,
} from '@/lib/api/queries';
import type { UploadTicket } from '@/lib/api/types';

/** Where the parent is in this activity. */
type Step = 'instructions' | 'camera' | 'review' | 'sending' | 'sent';

/**
 * Where the recording being reviewed came from.
 *
 * It changes exactly one thing — where "Record again" goes — and nothing about
 * how the recording is checked or sent. A file the parent chose is measured by
 * the same rules and uploaded through the same reserved slot; if this flag ever
 * reaches a check or an upload, something has gone wrong.
 */
type Source = 'camera' | 'file';

const INDICATOR: Readonly<Record<Step, RecordingStep>> = {
  instructions: 'instructions',
  camera: 'record',
  review: 'review',
  sending: 'send',
  sent: 'send',
};

/**
 * How much of a reserved slot's life has to be left for it to be worth reusing.
 *
 * A recording is up to about 90 MB and a home connection can spend minutes on
 * it. A ticket that lapses part-way through fails after the parent has watched
 * the whole bar fill, which is the one failure this screen tries hardest to
 * avoid, so a reservation near its end is replaced before the send rather than
 * during it.
 */
const TICKET_HEADROOM_MS = 15 * 60 * 1000;

/**
 * Whether a slot reserved on an earlier attempt can still take the bytes.
 *
 * @param ticket The reservation held since the last attempt.
 * @returns Whether to send to it rather than reserve another.
 */
function ticketUsable(ticket: UploadTicket): boolean {
  const expiresAt = Date.parse(ticket.expires_at);
  // A timestamp that will not parse is not evidence the ticket is alive.
  return Number.isFinite(expiresAt) && expiresAt - Date.now() > TICKET_HEADROOM_MS;
}

/**
 * Whether a failed send means the reserved slot itself is gone.
 *
 * Only a 404: the row this ticket names no longer exists, so sending to it
 * again can only be refused the same way, and the next attempt has to reserve
 * another.
 *
 * A 409 is deliberately not here, and this is the whole reason the function
 * exists rather than the status being compared inline. The API's two 409s are
 * `video_already_uploaded` and `participant_withdrawn`, and neither is a slot
 * that needs replacing — the first says this slot already holds footage the
 * clinic may have watched, the second says nothing may be sent for this child
 * at all. `create_upload` checks neither: it writes a fresh `Video` row for
 * whatever it is asked, and every such row is counted as awaiting quality
 * control. Discarding the ticket there turned each further attempt into another
 * empty row on an SLP's work queue, standing for a recording that does not
 * exist.
 *
 * @param error Whatever the send rejected with.
 * @returns Whether the held ticket must be discarded.
 */
function ticketLost(error: unknown): boolean {
  return error instanceof ApiError && error.status === 404;
}

export default function RecordActivityPage(): React.JSX.Element {
  const t = useTranslations();
  const params = useParams<{ code: string; activity: string }>();
  const code = params.code.toUpperCase();
  // Matched against the catalogue rather than cast: a typed URL must not reach
  // `ACTIVITIES[...]` and index it with something that is not an activity.
  const activity = ACTIVITY_KEYS.find((key) => key === params.activity);

  const children = useMyChildren();
  const sessions = useSessions(code);
  const createTicket = useCreateUploadTicket();
  const upload = useUploadRecording();

  const [step, setStep] = useState<Step>('instructions');
  const [captured, setCaptured] = useState<CapturedRecording | null>(null);
  const [source, setSource] = useState<Source>('camera');
  const [progress, setProgress] = useState<UploadProgressValue | null>(null);
  const [errorKey, setErrorKey] = useState<string | null>(null);
  const [cancelled, setCancelled] = useState(false);
  const [online, setOnline] = useState(true);
  const abortRef = useRef<AbortController | null>(null);
  // The slot reserved for this activity, kept across retries. Reserving writes a
  // Video row before any bytes move, and nothing deletes it, so one reservation
  // per attempt would hand the clinic an empty row for every dropped connection
  // and every cancelled send — all of them counted as awaiting quality control.
  const ticketRef = useRef<UploadTicket | null>(null);

  // Next.js reuses this component across `/record/X/a1` -> `/record/X/a2`, so
  // without this the second activity would open on the first one's "sent"
  // screen, holding the first one's recording.
  useEffect(() => {
    setStep('instructions');
    setCaptured(null);
    setSource('camera');
    setProgress(null);
    setErrorKey(null);
    setCancelled(false);
    // A slot is reserved for one activity. Carrying it across would send the
    // second activity's footage into the first activity's row.
    ticketRef.current = null;
  }, [activity]);

  const holding = captured !== null && step !== 'sent';

  useEffect(() => {
    const update = (): void => {
      setOnline(navigator.onLine);
    };
    update();
    window.addEventListener('online', update);
    window.addEventListener('offline', update);
    return () => {
      window.removeEventListener('online', update);
      window.removeEventListener('offline', update);
    };
  }, []);

  // Browsers show their own wording here and ignore ours, so the same sentence
  // is also on screen in the review step. Registering the handler is still worth
  // it: a closed tab loses a recording that cannot be made again today.
  useEffect(() => {
    if (!holding) return undefined;
    const warn = (event: BeforeUnloadEvent): void => {
      event.preventDefault();
    };
    window.addEventListener('beforeunload', warn);
    return () => {
      window.removeEventListener('beforeunload', warn);
    };
  }, [holding]);

  const child = children.data?.find((candidate) => candidate.participant_code === code);
  const sessionId = child?.open_session_id ?? null;

  const send = useCallback(async (): Promise<void> => {
    if (captured === null || sessionId === null || activity === undefined) return;

    setErrorKey(null);
    setCancelled(false);
    setProgress({ loaded: 0, total: captured.blob.size });
    setStep('sending');

    const controller = new AbortController();
    abortRef.current = controller;
    try {
      // The slot is reserved only now, not when the camera opened: a ticket
      // created for a recording that never happened leaves a row the clinical
      // team has to explain. And only once — a retry sends to the slot the first
      // attempt reserved, which is still empty, because a failed send landed no
      // bytes in it.
      const held = ticketRef.current;
      const ticket =
        held !== null && ticketUsable(held)
          ? held
          : await createTicket.mutateAsync({ sessionId, activity });
      ticketRef.current = ticket;

      await upload.mutateAsync({
        participantCode: code,
        ticket,
        blob: captured.blob,
        contentType: captured.contentType,
        measurements: {
          duration_s: captured.measurements.durationS,
          width: captured.measurements.widthPx,
          height: captured.measurements.heightPx,
          fps: captured.fps,
        },
        onProgress: setProgress,
        signal: controller.signal,
      });
      // The slot now holds footage. Reusing it would be refused as already
      // uploaded, and the clinic may already have watched what is in it.
      ticketRef.current = null;
      setStep('sent');
    } catch (error) {
      // The recording is kept either way. Losing it on a dropped connection
      // would mean asking a family to set the whole activity up again.
      if (isUploadCancelled(error)) {
        setCancelled(true);
      } else {
        setErrorKey(uploadErrorMessageKey(error));
      }
      // The reservation outlives everything except a slot that is gone. Holding
      // it is what keeps a re-send — from the retry button, or from the send
      // button on the review screen below — landing in the row already reserved
      // instead of minting another one nobody will ever fill.
      if (ticketLost(error)) ticketRef.current = null;
      setStep('review');
    } finally {
      abortRef.current = null;
    }
  }, [activity, captured, code, createTicket, sessionId, upload]);

  if (activity === undefined) {
    return (
      <Alert tone="danger" title={t('ui.state.notFoundTitle')}>
        {t('ui.state.notFoundBody')}
      </Alert>
    );
  }

  if (children.isError || sessions.isError) {
    return (
      <Alert tone="danger" title={t('ui.state.errorTitle')}>
        {t('ui.parent.loadFailed')}
      </Alert>
    );
  }
  if (children.isPending || sessions.isPending) {
    return <Skeleton className="h-96" />;
  }

  const back = (
    <Button asChild variant="ghost" size="sm" className="-ml-2">
      <Link href={`/record/${code}`}>
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        {t('ui.record.backToActivities')}
      </Link>
    </Button>
  );

  if (child === undefined) {
    return (
      <Alert tone="danger" title={t('ui.state.notFoundTitle')}>
        {t('ui.state.notFoundBody')}
      </Alert>
    );
  }

  if (child.withdrawn) {
    return (
      <div className="mx-auto max-w-2xl space-y-4">
        {back}
        <Alert tone="warning" title={t('ui.parent.withdrawnTitle')}>
          {t('ui.parent.withdrawnBody')}
        </Alert>
      </div>
    );
  }

  const session = sessions.data.find((candidate) => candidate.id === child.open_session_id);
  if (session === undefined || sessionId === null) {
    // A family cannot open a session, and this is not a state to work around:
    // say who does it and when they will hear.
    return (
      <div className="mx-auto max-w-2xl space-y-4">
        {back}
        <Alert tone="info" title={t('ui.parent.nothingToRecord')}>
          {t('ui.parent.nextSessionScheduled')}
        </Alert>
      </div>
    );
  }

  const state = activityState(session.videos, activity);
  if (state === 'recorded' && step !== 'sent') {
    return (
      <div className="mx-auto max-w-2xl space-y-4">
        {back}
        <Alert tone="info" title={t('ui.record.activityDone')}>
          {t('ui.record.sentCannotWatch')}
        </Alert>
      </div>
    );
  }

  const remaining = ACTIVITY_KEYS.filter(
    (key) => key !== activity && activityState(session.videos, key) !== 'recorded',
  );
  const next = remaining[0];

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      {back}
      <RecordingSteps current={INDICATOR[step]} />

      {!online && holding && <Alert tone="warning">{t('ui.record.offline')}</Alert>}

      {step === 'instructions' && (
        <>
          <ActivityInstructions
            code={code}
            activity={activity}
            onBegin={() => {
              setStep('camera');
            }}
          />
          {/* Beside the camera, never instead of it, and below the instructions
              because a video chosen from the gallery still has to have been
              recorded the way this activity asks. What it produces goes to the
              same review step as a take made here. */}
          <FilePicker
            onChosen={(recording) => {
              setSource('file');
              setCaptured(recording);
              setStep('review');
            }}
          />
        </>
      )}

      {step === 'camera' && (
        <div className="space-y-4">
          <header className="space-y-1">
            <h1 className="text-xl font-semibold leading-tight">
              {t(`activity.${activity}.short_title`)}
            </h1>
            <p className="text-sm text-muted-foreground">
              {t('ui.record.lengthLabel')}: {t(`activity.${activity}.approx_duration_label`)}
            </p>
          </header>
          <CameraRecorder
            activity={activity}
            onCaptured={(recording) => {
              setSource('camera');
              setCaptured(recording);
              setStep('review');
            }}
          />
        </div>
      )}

      {step === 'review' && captured !== null && (
        <div className="space-y-4">
          {cancelled && <Alert tone="info">{t('ui.record.uploadCancelled')}</Alert>}
          {errorKey !== null && (
            <Alert tone="danger" title={t('ui.record.uploadFailedTitle')}>
              <p>{t(errorKey)}</p>
              {/* No button where a second attempt cannot succeed. The message
                  says so, and an offer the app knows is empty is worse than
                  none. */}
              {isUploadRetryable(errorKey) && (
                <Button
                  size="lg"
                  className="mt-2"
                  onClick={() => {
                    void send();
                  }}
                >
                  {t('ui.record.uploadRetry')}
                </Button>
              )}
            </Alert>
          )}
          <RecordingReview
            activity={activity}
            recording={captured}
            // The same judgement that suppressed the retry button above. This
            // screen's own send button sits a few lines below the refusal, so
            // gating one without the other just moves the empty offer down the
            // page — which is how the first attempt at this fix failed.
            sendRefused={errorKey !== null && !isUploadRetryable(errorKey)}
            onRecordAgain={() => {
              setCaptured(null);
              setErrorKey(null);
              setCancelled(false);
              // A chosen file goes back to the instructions rather than into the
              // camera. That screen is the only one carrying the file picker, so
              // sending a parent who picked the wrong video straight to the
              // camera would take away the option they had just used - and it
              // still offers the camera, one tap further on.
              setStep(source === 'file' ? 'instructions' : 'camera');
            }}
            onSend={() => {
              void send();
            }}
          />
        </div>
      )}

      {step === 'sending' && (
        <UploadProgress
          progress={progress}
          onCancel={() => {
            abortRef.current?.abort();
          }}
        />
      )}

      {step === 'sent' && (
        <div className="space-y-4">
          <Alert tone="info" title={t('ui.record.uploadDoneTitle')}>
            {t('ui.record.uploadDoneBody')}
          </Alert>
          <div className="flex flex-col gap-3 sm:flex-row-reverse sm:justify-start">
            {next !== undefined && (
              <Button asChild size="lg" className="w-full sm:w-auto">
                <Link href={`/record/${code}/${next}`}>
                  {t('ui.record.nextActivity')}: {t(`activity.${next}.short_title`)}
                </Link>
              </Button>
            )}
            <Button asChild variant="outline" size="lg" className="w-full sm:w-auto">
              <Link href={`/record/${code}`}>{t('ui.record.doneForNow')}</Link>
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
