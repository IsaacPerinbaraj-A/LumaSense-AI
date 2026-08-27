'use client';

/**
 * What a parent watches while a recording is on its way.
 *
 * A recording is up to about 90 MB and a home connection can take minutes over
 * it, so this screen exists for one reason: without a bar that moves, a parent
 * concludes the app has hung, closes it, and records the whole activity again.
 * `apiUpload` uses `XMLHttpRequest` rather than `fetch` for exactly this — see
 * the note in `frontend/src/lib/api/client.ts`.
 *
 * Stopping is offered because it is honest. The upload is a single PUT with no
 * resume, so a cancelled send has sent nothing; the wording says so rather than
 * leaving a family wondering whether half a recording arrived.
 *
 * Also holds the map from the API's refusals to a sentence a parent can act on.
 * It lives beside the progress bar because both belong to the same moment, and
 * because the mapping is the difference between "the recording did not go
 * through" and "this one is too large — a shorter one will go through".
 */
import { Ban } from 'lucide-react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { ApiError, type UploadProgress as UploadProgressValue } from '@/lib/api/client';

/**
 * The recording never left the device, and no second attempt will change that.
 *
 * Its own constant because both tables below map onto it — a machine code from
 * the uploader, and a 501 from a server that does not implement the route.
 */
const DEVICE_CANNOT_SEND = 'ui.record.uploadDeviceCannotSend';

/**
 * No response arrived at all — the connection went, or the request timed out.
 *
 * `apiUpload` reports both as an {@link ApiError} with status 0, which is the
 * client's own note that nothing came back rather than anything the server
 * said. This is the one failure where "try sending again" is the whole answer.
 */
const CONNECTION_LOST = 'ui.record.uploadFailedBody';

/** The bytes arrived and NIEPMD's own side failed on them. Worth another go. */
const SERVER_PROBLEM = 'ui.record.uploadServerProblem';

/**
 * A refusal this build has no sentence for.
 *
 * Says that it cannot tell why, because it cannot. A 422 from the API's
 * validation handler lands here, and it used to land on "this usually means the
 * connection dropped" beside a retry button — a cause nobody established,
 * attached to an offer that would fail identically every time.
 */
const UNCLASSIFIED = 'ui.record.uploadUnclear';

/**
 * The API's machine codes, as sentences.
 *
 * Keyed on `detail`, which is where the backend's error envelope puts the
 * machine code — `code` is a secondary field the API usually omits.
 */
const MESSAGE_BY_CODE: Readonly<Record<string, string>> = {
  upload_too_large: 'ui.record.uploadTooLarge',
  unsupported_media_type: 'ui.record.uploadUnsupported',
  video_already_uploaded: 'ui.record.uploadAlreadySent',
  participant_withdrawn: 'ui.record.uploadWithdrawn',
  empty_upload: 'ui.record.uploadEmpty',
  video_not_found: 'ui.record.uploadNotFound',
  // Raised by the uploader itself, not by the server: the ticket named a
  // transport this build cannot speak. The client asks for `direct`, so this
  // should be unreachable — but left unmapped it would reach the unclassified
  // wording, which tells a family nothing about a device that will never send
  // and leaves them waiting for a clinic that is not expecting to hear from
  // them.
  upload_mode_unsupported: DEVICE_CANNOT_SEND,
};

/**
 * The same refusals by status, for the responses that carry no envelope.
 *
 * nginx answers an over-length body with its own HTML page, so a 413 can arrive
 * with nothing to read a code out of. Unmapped it would reach the unclassified
 * wording, which leaves a parent holding a recording nobody has told them is
 * simply too long — the one thing they could act on.
 */
const MESSAGE_BY_STATUS: Readonly<Record<number, string>> = {
  413: 'ui.record.uploadTooLarge',
  415: 'ui.record.uploadUnsupported',
  404: 'ui.record.uploadNotFound',
  // Listed even though it is a 5xx, and it has to be listed before that check
  // to stay listed: a server that does not implement the route will not
  // implement it on the next tap either, so the generic "wait a minute and try
  // again" would be a promise nothing can keep.
  501: DEVICE_CANNOT_SEND,
};

/**
 * Which sentence to show a parent for a failed upload.
 *
 * Three fallbacks, not one, because "the send failed" is three different facts.
 * Status 0 is the client's own record that no response arrived, so the
 * connection wording is something that was observed. A 5xx is NIEPMD's side
 * failing on bytes that did arrive. Anything else — a 422 from the API's
 * validation handler, a proxy's 4xx with no envelope — is a refusal this build
 * cannot name, and it says so instead of borrowing a cause from the first case.
 *
 * @param error Whatever the upload mutation rejected with.
 * @returns A `ui.record.*` key.
 */
export function uploadErrorMessageKey(error: unknown): string {
  // A rejection that is not an ApiError never reached the response stage:
  // `fetch` throws a TypeError when the request cannot leave the device, which
  // is the ticket call's version of the uploader's status 0.
  if (!(error instanceof ApiError)) return CONNECTION_LOST;
  const byCode = MESSAGE_BY_CODE[error.code ?? error.message];
  if (byCode !== undefined) return byCode;
  const byStatus = MESSAGE_BY_STATUS[error.status];
  if (byStatus !== undefined) return byStatus;
  if (error.status === 0) return CONNECTION_LOST;
  if (error.status >= 500) return SERVER_PROBLEM;
  return UNCLASSIFIED;
}

/**
 * The failures a second attempt could actually clear.
 *
 * Listed, never excluded. The exclusion this replaces named the one refusal a
 * retry cannot fix and offered the button for everything else, so a recording
 * too large, in a format the API will not take, empty, already sent, or from a
 * withdrawn family all invited a parent to send 90 MB of their child again on
 * bytes the server had already decided it would never accept. Listing means a
 * refusal nobody has classified gets no button rather than one by default.
 */
const RETRYABLE_KEYS: ReadonlySet<string> = new Set([CONNECTION_LOST, SERVER_PROBLEM]);

/**
 * Whether offering "try sending again" is honest for this failure.
 *
 * @param key A key from {@link uploadErrorMessageKey}.
 * @returns Whether to show the retry button beside the message.
 */
export function isUploadRetryable(key: string): boolean {
  return RETRYABLE_KEYS.has(key);
}

/** Whether a rejection is the parent's own cancellation rather than a failure. */
export function isUploadCancelled(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError';
}

export function UploadProgress({
  progress,
  onCancel,
}: {
  progress: UploadProgressValue | null;
  onCancel: () => void;
}): React.JSX.Element {
  const t = useTranslations();
  const percent =
    progress === null || progress.total === 0
      ? 0
      : Math.min(100, Math.round((progress.loaded / progress.total) * 100));

  // Announced in tens. A live region that updates on every progress event would
  // interrupt a screen reader several times a second and drown out everything
  // else on the page, which is worse than a coarser count.
  const announced = Math.floor(percent / 10) * 10;

  return (
    <div className="space-y-4">
      <header className="space-y-1">
        <h1 className="text-2xl font-semibold">{t('ui.record.uploading')}</h1>
        <p className="text-sm text-muted-foreground">{t('ui.record.uploadingBody')}</p>
      </header>

      <div
        role="progressbar"
        aria-label={t('ui.record.uploadProgressLabel')}
        aria-valuenow={percent}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuetext={t('ui.record.uploadingPercent', { percent })}
        className="h-3 w-full overflow-hidden rounded-full bg-muted"
      >
        <div
          className="h-full rounded-full bg-primary transition-[width]"
          style={{ width: `${String(percent)}%` }}
        />
      </div>

      <p aria-live="polite" className="text-sm tabular-nums">
        {t('ui.record.uploadingPercent', { percent: announced })}
      </p>

      <Button variant="outline" size="lg" className="w-full sm:w-auto" onClick={onCancel}>
        <Ban className="h-5 w-5" aria-hidden="true" />
        {t('ui.record.uploadCancel')}
      </Button>
    </div>
  );
}
