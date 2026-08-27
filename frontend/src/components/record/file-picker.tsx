'use client';

/**
 * A video the family already has, offered beside the camera.
 *
 * The second way into the review screen and deliberately not a second way past
 * it. A chosen file produces the same {@link RecordingMeasurements} the recorder
 * produces, so `checkRecording` and `canUpload` decide it by the same rules, and
 * it is sent through the same single PUT to the same reserved slot. Only where
 * the bytes came from differs.
 *
 * WHAT A BROWSER CAN HONESTLY MEASURE FROM A FILE, and what it cannot:
 *
 *  - Length and frame size come from `loadedmetadata`, with one repair: a WebM
 *    written by `MediaRecorder` — which is what this very app produces on a
 *    laptop, and so what a parent may hand back to it — carries no duration in
 *    its header and reports `Infinity` until the element has seeked past the
 *    end. See {@link settledDuration}.
 *  - Lighting is the mean of a dozen frames drawn to a tiny canvas, on the same
 *    scale `camera-recorder.tsx` uses. The same footage must not score
 *    differently because of how it arrived.
 *  - `faceVisibleRatio` is null, exactly as the recorder reports it. Detecting a
 *    face would mean shipping a model to a family's phone, which this project
 *    does not do.
 *  - `fps` is null. Frames presented while this component seeks measure this
 *    laptop's decoder, not the recording, and the API's `fps` is optional for
 *    exactly the case where nothing was measured.
 *  - Whether an audio track exists has NO portable API. {@link probeAudioTrack}
 *    asks four non-standard questions and answers true, false, or NOT MEASURED.
 *    A file it cannot answer for is refused here rather than offered for review:
 *    `hasAudioTrack` is a boolean with no room for "unknown", `audio_available`
 *    is a blocking dimension, and both of the lies available — reporting a track
 *    nobody found, or reporting a missing one nobody looked for — end with a
 *    family recording again for a reason nobody established.
 */
import type { RecordingMeasurements } from '@lumasense/shared';
import { FileVideo } from 'lucide-react';
import { useFormatter, useTranslations } from 'next-intl';
import { useCallback, useEffect, useRef, useState } from 'react';

import type { CapturedRecording } from './camera-recorder';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

/** Why a chosen file never reached the review screen. */
export type FileRefusal = 'notVideo' | 'wrongFormat' | 'tooLarge' | 'unreadable';

/**
 * What each refusal says.
 *
 * `wrongFormat` is worded as the sentence stating which containers can be sent,
 * not as "that file is not a video": a `.mov` from an iPhone is very much a
 * video, and telling a parent otherwise about a file they can watch reads as the
 * app being broken.
 */
const REFUSAL_MESSAGE_KEYS: Readonly<Record<FileRefusal, string>> = {
  notVideo: 'ui.record.chooseFileNotVideo',
  wrongFormat: 'ui.record.chooseFileFormats',
  tooLarge: 'ui.record.chooseFileTooLarge',
  unreadable: 'ui.record.chooseFileUnreadable',
};

/**
 * The containers the API will take, from `DIRECT_UPLOAD_SUFFIXES` in
 * `backend/lumasense_api/api/routers/media.py`.
 *
 * Anything else is refused with a 415 *after* the whole file has been sent — the
 * upload is one request, and a home connection can spend minutes on it — so it
 * is refused here instead. The same two strings are the input's `accept`, which
 * only narrows what the file dialog offers and is not a check: a parent can
 * always pick "all files".
 */
const SENDABLE_CONTENT_TYPES = ['video/mp4', 'video/webm'] as const;

/**
 * The default of `LUMASENSE_MAX_UPLOAD_BYTES`, 512 MiB.
 *
 * Nothing the API returns carries the cap — an upload ticket names an endpoint
 * and an expiry and nothing else — so this is the documented default rather than
 * a reading of the deployment. It exists to refuse a file before a family spends
 * ten minutes sending one that cannot land, and it promises nothing in the other
 * direction: a deployment that lowered the limit still refuses with 413, which
 * `uploadErrorMessageKey` words as `ui.record.uploadTooLarge`. The server stays
 * the authority on its own limit.
 */
const MAX_UPLOAD_BYTES = 536_870_912;

/**
 * Bytes in the megabyte the size is worded in.
 *
 * 1024², so the cap reads as the round "512 MB" the backend setting describes
 * itself with. The decimal reading of the same number is 536.9 MB, and a limit
 * quoted to one decimal place invites a parent to shave a video down to it.
 */
const BYTES_PER_MEGABYTE = 1024 * 1024;

/**
 * Luminance sampling, copied from `camera-recorder.tsx`.
 *
 * Copied rather than imported because they are module-private there and that
 * file is a different component's business. If either side changes, both must:
 * the whole point of matching the canvas size and the coefficients is that one
 * recording gets one lighting score whether it was made here or brought here.
 */
const LUMA_SAMPLE_WIDTH = 32;
const LUMA_SAMPLE_HEIGHT = 18;

/**
 * How the file is sampled for lighting.
 *
 * The recorder takes one sample a second across the take. Doing that to a file
 * would cost 240 seeks for a four-minute recording, on the phone, before the
 * parent is shown anything — so the cadence is the same until it reaches the
 * ceiling, after which the same number of samples is spread across the whole
 * recording. Either way the score is the mean of per-frame means, which is the
 * quantity `MIN_LIGHTING_SCORE` is compared against.
 */
const LUMA_SAMPLE_INTERVAL_S = 1;
const MAX_LUMA_SAMPLES = 12;

/**
 * How long each step of the inspection may take before the file is given up on.
 *
 * Generous, because this runs on a family's phone against a file that may be
 * half a gigabyte, and a timeout here refuses a recording that is probably fine.
 */
const METADATA_TIMEOUT_MS = 30_000;
const SEEK_TIMEOUT_MS = 10_000;
const WARMUP_TIMEOUT_MS = 1_000;
/**
 * Short, because it only confirms a paint that has usually already happened and
 * the frame is drawn either way. Waiting a seek's worth here for every sample
 * would leave a parent watching a spinner for two minutes.
 */
const FRAME_TIMEOUT_MS = 1_000;

/**
 * A time no recording of a child reaches, used to make a browser settle on a
 * duration its container never stated. See {@link settledDuration}.
 */
const SEEK_PAST_END_S = 1e9;

/** Whether the API would accept this media type at all. */
function sendableContentType(type: string): boolean {
  return (SENDABLE_CONTENT_TYPES as readonly string[]).includes(type);
}

/**
 * Refuse a file on what its type and size alone establish, before any decoding.
 *
 * An empty type is treated as a format refusal rather than as "not a video":
 * some Android file providers hand over a perfectly good MP4 with no type at
 * all, and the honest thing to say about it is which containers can be sent —
 * not to tell a parent that the video they just watched is not one. It cannot be
 * sent either way, because the type is what travels as the Content-Type and the
 * API matches on it.
 *
 * @param file The chosen file's type and size.
 * @returns The refusal, or null when the file is worth decoding.
 */
export function refuseBeforeDecoding(file: { type: string; size: number }): FileRefusal | null {
  if (file.type !== '' && !file.type.startsWith('video/')) return 'notVideo';
  if (!sendableContentType(file.type)) return 'wrongFormat';
  if (file.size > MAX_UPLOAD_BYTES) return 'tooLarge';
  return null;
}

/**
 * Mean relative luminance of one frame, 0 to 1.
 *
 * Rec. 709 coefficients over the sRGB values the canvas returns, identical to
 * `meanLuminance` in `camera-recorder.tsx`. Detects a picture that is too dark
 * and nothing else.
 *
 * @param frame Pixel data from the downscaled sample canvas.
 * @returns Mean luminance, or null when the frame carried no pixels.
 */
export function meanLuminance(frame: { readonly data: Uint8ClampedArray }): number | null {
  const { data } = frame;
  let total = 0;
  let counted = 0;
  for (let index = 0; index + 2 < data.length; index += 4) {
    const red = data[index] ?? 0;
    const green = data[index + 1] ?? 0;
    const blue = data[index + 2] ?? 0;
    total += (0.2126 * red + 0.7152 * green + 0.0722 * blue) / 255;
    counted += 1;
  }
  return counted === 0 ? null : total / counted;
}

/**
 * How many frames to sample from a recording of this length.
 *
 * @param durationS The measured length.
 * @returns At least one sample, at most {@link MAX_LUMA_SAMPLES}.
 */
export function lumaSampleCount(durationS: number): number {
  const perSecond = Math.floor(durationS / LUMA_SAMPLE_INTERVAL_S);
  return Math.min(MAX_LUMA_SAMPLES, Math.max(1, perSecond));
}

/** Read one property of an object the DOM types do not admit to having. */
function property(target: object, name: string): unknown {
  return (target as Record<string, unknown>)[name];
}

/** That property as a boolean, or null where the browser does not define it. */
function booleanProperty(target: object, name: string): boolean | null {
  const value = property(target, name);
  return typeof value === 'boolean' ? value : null;
}

/** That property as a number, or null where the browser does not define it. */
function numberProperty(target: object, name: string): number | null {
  const value = property(target, name);
  return typeof value === 'number' ? value : null;
}

/** That property as a callable, or null where the browser does not define it. */
function methodProperty(target: object, name: string): ((...args: unknown[]) => unknown) | null {
  const value = property(target, name);
  return typeof value === 'function' ? (value as (...args: unknown[]) => unknown) : null;
}

/** Call a method that may not exist and may throw, for a value nothing depends on. */
function tryCall(target: object, name: string, ...args: unknown[]): unknown {
  const method = methodProperty(target, name);
  if (method === null) return undefined;
  try {
    return method.call(target, ...args);
  } catch {
    return undefined;
  }
}

/**
 * Count the audio tracks in a stream captured from the element, and put the
 * capture straight back down.
 *
 * Chromium answers here (`captureStream`) and so does Firefox (`mozCaptureStream`).
 * The tracks are stopped again immediately: this is a question being asked, not
 * a capture being used, and a live track left behind holds the element's output
 * open for as long as the tab is.
 *
 * @param element The media element being inspected.
 * @param method Which capture method to try.
 * @returns The number of audio tracks, or null where nothing could be captured.
 */
function capturedAudioTrackCount(element: object, method: string): number | null {
  const stream = tryCall(element, method);
  if (typeof stream !== 'object' || stream === null) return null;

  const audioTracks = tryCall(stream, 'getAudioTracks');

  // Put the capture down before returning, whatever the count turned out to be:
  // video tracks included, since `getAudioTracks` never listed those.
  const everyTrack = tryCall(stream, 'getTracks');
  if (Array.isArray(everyTrack)) {
    for (const track of everyTrack as unknown[]) {
      if (typeof track === 'object' && track !== null) tryCall(track, 'stop');
    }
  }

  if (!Array.isArray(audioTracks)) return null;

  // A capture that produced NO tracks at all - not even video - did not answer
  // the question, and must not be read as evidence of silence. A browser that
  // exposes `captureStream` but declines to capture returns exactly that, and
  // counting its zero audio tracks as `hasAudioTrack: false` would send a
  // family back to re-record a video whose sound was never examined.
  if (Array.isArray(everyTrack) && everyTrack.length === 0) return null;

  return audioTracks.length;
}

/**
 * Whether the file carries an audio track: true, false, or NOT MEASURED.
 *
 * There is no portable API for this, so four non-standard questions are asked
 * and the answers are weighed rather than taken in order:
 *
 *  1. `mozHasAudio` — Firefox states it outright, valid from `loadedmetadata`.
 *  2. `audioTracks` — WebKit populates an `AudioTrackList`; Chromium does not
 *     expose one at all, and Firefox only behind a pref, so an absent list is
 *     no answer rather than an empty one.
 *  3. `captureStream()` / `mozCaptureStream()` — Chromium and Firefox build the
 *     stream from what the player found in the container.
 *  4. `webkitAudioDecodedByteCount` — bytes decoded prove a track exists.
 *
 * A positive from any of them wins, because each one only ever says "there is
 * audio here" for a reason. A negative counts only when nothing positive was
 * found, and the byte counter is read as positive evidence alone: zero bytes
 * decoded is equally consistent with a browser that has decoded nothing yet.
 * When nothing answers at all the result is null, and null is the one thing
 * this function must never round to a boolean — see the module docstring.
 *
 * @param element The media element that has already loaded the file.
 * @returns True, false, or null for not measured.
 */
export function probeAudioTrack(element: object): boolean | null {
  const trackList = property(element, 'audioTracks');
  const listedTracks =
    typeof trackList === 'object' && trackList !== null
      ? numberProperty(trackList, 'length')
      : null;
  const captured =
    capturedAudioTrackCount(element, 'captureStream') ??
    capturedAudioTrackCount(element, 'mozCaptureStream');
  const decodedBytes = numberProperty(element, 'webkitAudioDecodedByteCount');

  const signals: readonly (boolean | null)[] = [
    booleanProperty(element, 'mozHasAudio'),
    listedTracks === null ? null : listedTracks > 0,
    captured === null ? null : captured > 0,
    decodedBytes !== null && decodedBytes > 0 ? true : null,
  ];

  if (signals.includes(true)) return true;
  if (signals.includes(false)) return false;
  return null;
}

/**
 * Wait for one of `events` on `element`.
 *
 * Resolves false rather than rejecting on the element's own `error` event and on
 * the timeout, because both mean the same thing to every caller: this browser
 * did not tell us what we asked, and nothing may be inferred from that.
 *
 * @param element The element being inspected.
 * @param events Any of which settles the wait.
 * @param timeoutMs How long to wait before giving up.
 * @returns Whether one of the events actually arrived.
 */
function waitFor(
  element: HTMLVideoElement,
  events: readonly string[],
  timeoutMs: number,
): Promise<boolean> {
  return new Promise<boolean>((resolve) => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      settle(false);
    }, timeoutMs);

    function settle(arrived: boolean): void {
      clearTimeout(timer);
      // Every listener registered below carries this signal, so one abort
      // detaches all of them - including the ones that did not fire.
      controller.abort();
      resolve(arrived);
    }

    for (const name of events) {
      element.addEventListener(
        name,
        () => {
          settle(true);
        },
        { once: true, signal: controller.signal },
      );
    }
    element.addEventListener(
      'error',
      () => {
        settle(false);
      },
      { once: true, signal: controller.signal },
    );
  });
}

/**
 * Wait for the element to actually present a frame, where the browser offers a
 * way to know.
 *
 * `seeked` says the element has moved to the time asked for; it does not say the
 * frame has been painted, and on WebKit it can arrive first. Drawing then copies
 * a surface the decoder has not written to, which reads as pure black — and pure
 * black is a lighting failure, a blocking one, for footage that may be perfectly
 * lit. Where `requestVideoFrameCallback` is missing this resolves at once and
 * the sample is taken on `seeked` alone.
 *
 * @param video The element being inspected.
 * @returns Nothing; it is the waiting that matters.
 */
async function nextPresentedFrame(video: HTMLVideoElement): Promise<void> {
  if (methodProperty(video, 'requestVideoFrameCallback') === null) return;
  await new Promise<void>((resolve) => {
    // Timed out rather than awaited indefinitely: a browser that has the method
    // but never presents a frame for a paused element would otherwise hang the
    // whole inspection, and the draw below is worth attempting regardless.
    const timer = setTimeout(resolve, FRAME_TIMEOUT_MS);
    const done = (): void => {
      clearTimeout(timer);
      resolve();
    };
    if (tryCall(video, 'requestVideoFrameCallback', done) === undefined) done();
  });
}

/**
 * Move to one instant and wait until it can be drawn.
 *
 * @param video The element being inspected.
 * @param timeS Where to seek to.
 * @returns Whether the element got there.
 */
async function seekTo(video: HTMLVideoElement, timeS: number): Promise<boolean> {
  video.currentTime = timeS;
  if (!(await waitFor(video, ['seeked'], SEEK_TIMEOUT_MS))) return false;
  await nextPresentedFrame(video);
  return true;
}

/**
 * The recording's length, including for a container that never stated one.
 *
 * A WebM written by `MediaRecorder` has no duration in its header, and every
 * browser reports `Infinity` for it until the element has seeked past the end.
 * That file is what this app itself produces on a laptop, so a parent handing
 * back a recording made here last week is the ordinary case, not an exotic one —
 * without the seek it would be refused as unreadable. Seeking to a time no
 * recording reaches makes the browser settle on the real length.
 *
 * @param video The element that has loaded metadata.
 * @returns The length in seconds, or null when the browser never settled on one.
 */
async function settledDuration(video: HTMLVideoElement): Promise<number | null> {
  if (Number.isFinite(video.duration) && video.duration > 0) return video.duration;

  video.currentTime = SEEK_PAST_END_S;
  await waitFor(video, ['durationchange', 'seeked', 'timeupdate'], SEEK_TIMEOUT_MS);
  if (!Number.isFinite(video.duration) || video.duration <= 0) return null;

  // Back to the start, so the sampling below seeks forward from a known place.
  video.currentTime = 0;
  await waitFor(video, ['seeked'], SEEK_TIMEOUT_MS);
  return video.duration;
}

/**
 * Play a moment, muted, before the audio questions are asked.
 *
 * Two of the four signals only exist once the browser has configured an audio
 * decoder, and a file that is only ever seeked may never have one. Muted
 * playback is permitted without a gesture under every browser's autoplay policy;
 * a rejection is not a failure, and the probe falls back to the signals that
 * need no playback.
 *
 * @param video The element being inspected.
 */
async function warmDecoders(video: HTMLVideoElement): Promise<void> {
  video.muted = true;
  try {
    await video.play();
  } catch {
    return;
  }
  await waitFor(video, ['timeupdate'], WARMUP_TIMEOUT_MS);
  video.pause();
}

/**
 * The mean luminance of a spread of frames, on the recorder's scale.
 *
 * @param video The element being inspected.
 * @param durationS The measured length.
 * @returns The score, or null when not one frame could be read.
 */
async function sampleLighting(video: HTMLVideoElement, durationS: number): Promise<number | null> {
  const canvas = document.createElement('canvas');
  canvas.width = LUMA_SAMPLE_WIDTH;
  canvas.height = LUMA_SAMPLE_HEIGHT;
  const context = canvas.getContext('2d', { willReadFrequently: true });
  if (context === null) return null;

  const count = lumaSampleCount(durationS);
  const samples: number[] = [];
  for (let index = 0; index < count; index += 1) {
    // The midpoint of each equal slice. A fade-in, a black leader and a phone
    // being put down all live in the first and last moments of a file, and the
    // recorder never samples an instant its camera was not already running.
    const at = (durationS * (index + 0.5)) / count;
    // Sequential on purpose: an element has one playback position, and two
    // seeks in flight measure whichever frame arrived last, twice.
    //
    // A seek that never lands ends the sampling rather than costing another ten
    // seconds eleven more times: a decoder that missed one is not about to
    // answer the rest, and a parent watching a spinner for two minutes decides
    // the app has hung. The mean of the samples already taken is still a real
    // measurement of this footage; if the first seek fails there are none, and
    // the caller refuses the file.
    if (!(await seekTo(video, at))) break;
    try {
      context.drawImage(video, 0, 0, LUMA_SAMPLE_WIDTH, LUMA_SAMPLE_HEIGHT);
      const luma = meanLuminance(context.getImageData(0, 0, LUMA_SAMPLE_WIDTH, LUMA_SAMPLE_HEIGHT));
      if (luma !== null) samples.push(luma);
    } catch {
      // A frame that cannot be drawn or read back is not a dark frame. Skipping
      // it keeps the mean honest; if every frame skips, the caller refuses the
      // file rather than reporting a score of zero nobody measured.
      continue;
    }
  }

  if (samples.length === 0) return null;
  return samples.reduce((running, value) => running + value, 0) / samples.length;
}

/**
 * Everything the browser can honestly say about a file it has been handed.
 *
 * Every failure returns null, and null means the file is refused rather than
 * reviewed. There is no partial answer here: `checkRecording` reads a
 * `RecordingMeasurements` with no field for "not measured" except the face
 * ratio, so a gap anywhere else could only be filled with a number nobody took.
 *
 * @param url An object URL for the chosen file.
 * @returns The measurements, or null when this device could not check the file.
 */
async function measurePickedVideo(url: string): Promise<RecordingMeasurements | null> {
  const video = document.createElement('video');
  video.preload = 'auto';
  video.muted = true;
  video.playsInline = true;
  video.src = url;

  try {
    if (!(await waitFor(video, ['loadedmetadata'], METADATA_TIMEOUT_MS))) return null;

    const durationS = await settledDuration(video);
    if (durationS === null) return null;

    const widthPx = video.videoWidth;
    const heightPx = video.videoHeight;
    // No picture at all: an audio file, or a container this browser can parse
    // but not decode. Either way there is nothing here to check.
    if (widthPx === 0 || heightPx === 0) return null;

    await warmDecoders(video);

    const lightingScore = await sampleLighting(video, durationS);
    if (lightingScore === null) return null;

    const hasAudioTrack = probeAudioTrack(video);
    if (hasAudioTrack === null) return null;

    return {
      durationS,
      widthPx,
      heightPx,
      // Null by construction, exactly as the recorder reports it. Nothing in
      // this file may set it.
      faceVisibleRatio: null,
      lightingScore,
      hasAudioTrack,
    };
  } finally {
    // The decoder holds the file until the element lets go of it, and this
    // element is unreachable from anywhere else the moment this returns.
    video.pause();
    video.removeAttribute('src');
    video.load();
  }
}

export function FilePicker({
  onChosen,
}: {
  onChosen: (recording: CapturedRecording) => void;
}): React.JSX.Element {
  const t = useTranslations();
  const format = useFormatter();

  const inputRef = useRef<HTMLInputElement | null>(null);
  const [refusal, setRefusal] = useState<FileRefusal | null>(null);
  const [checking, setChecking] = useState(false);
  // The URL under inspection, so leaving mid-check still revokes it. A blob URL
  // that outlives this component keeps a video of a child alive in the tab for
  // as long as it stays open.
  const urlRef = useRef<string | null>(null);
  const aliveRef = useRef(true);

  useEffect(() => {
    // Re-armed on mount rather than trusting the initial value: React's
    // development double-invoke mounts, cleans up and mounts again, and a flag
    // only ever cleared would leave the second mount unable to check anything.
    aliveRef.current = true;
    return () => {
      aliveRef.current = false;
      if (urlRef.current !== null) {
        URL.revokeObjectURL(urlRef.current);
        urlRef.current = null;
      }
    };
  }, []);

  const inspect = useCallback(
    async (file: File): Promise<void> => {
      const refused = refuseBeforeDecoding(file);
      if (refused !== null) {
        setRefusal(refused);
        return;
      }

      setRefusal(null);
      setChecking(true);
      const url = URL.createObjectURL(file);
      urlRef.current = url;
      try {
        const measurements = await measurePickedVideo(url);
        if (!aliveRef.current) return;
        if (measurements === null) {
          setRefusal('unreadable');
          return;
        }
        // The file itself is the upload body - it is never read into memory
        // here, and this component keeps no reference to it once it is handed
        // over. `fps` and `audioPeakRms` are null because neither was measured:
        // the review screen and the upload both read null as "not measured",
        // and the API leaves an unmeasured frame rate out of the request.
        onChosen({
          blob: file,
          contentType: file.type,
          measurements,
          fps: null,
          audioPeakRms: null,
        });
      } finally {
        URL.revokeObjectURL(url);
        if (urlRef.current === url) urlRef.current = null;
        if (aliveRef.current) setChecking(false);
      }
    },
    [onChosen],
  );

  const limit = format.number(MAX_UPLOAD_BYTES / BYTES_PER_MEGABYTE, {
    style: 'unit',
    unit: 'megabyte',
    unitDisplay: 'short',
    maximumFractionDigits: 0,
  });

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="text-base">{t('ui.record.chooseFileTitle')}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        <p>{t('ui.record.chooseFileBody')}</p>
        <p className="text-muted-foreground">{t('ui.record.chooseFileSameChecks')}</p>
        <p className="text-muted-foreground">{t('ui.record.chooseFileOnDevice')}</p>
        <p className="text-muted-foreground">{t('ui.record.chooseFileFormats')}</p>

        {/* `limit` is interpolated by `chooseFileTooLarge` alone; the other three
            messages carry no placeholder and ignore it. It is passed as an
            already-formatted size rather than a number, so the copy never has to
            name a unit. */}
        {refusal !== null && (
          <Alert tone="danger">{t(REFUSAL_MESSAGE_KEYS[refusal], { limit })}</Alert>
        )}

        {/* Driven by the button below rather than shown: a file input styles
            differently in every browser, and the label a parent reads has to be
            the catalogue's wording. `display: none` keeps it out of the
            accessibility tree entirely, so the button is the only control
            announced and it carries the name. */}
        <input
          ref={inputRef}
          type="file"
          accept={SENDABLE_CONTENT_TYPES.join(',')}
          className="hidden"
          onChange={(event) => {
            const input = event.currentTarget;
            const file = input.files?.[0];
            // Cleared straight away so the same file can be chosen twice: after
            // a refusal a parent may well pick it again, and `change` does not
            // fire when the value has not changed.
            input.value = '';
            if (file === undefined) return;
            void inspect(file);
          }}
        />

        <Button
          size="lg"
          variant="outline"
          className="w-full sm:w-auto"
          disabled={checking}
          onClick={() => {
            inputRef.current?.click();
          }}
        >
          <FileVideo className="h-5 w-5" aria-hidden="true" />
          {t('ui.record.chooseFile')}
        </Button>

        {/* The check runs for a few seconds on a long file, and it decodes
            frames on a phone. Saying so is the difference between a slow app
            and a broken one. */}
        <p role="status" aria-live="polite" className="min-h-5 text-xs text-muted-foreground">
          {checking ? t('ui.state.loading') : ''}
        </p>
      </CardContent>
    </Card>
  );
}
