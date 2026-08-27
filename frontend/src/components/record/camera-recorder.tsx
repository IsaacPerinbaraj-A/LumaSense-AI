'use client';

/**
 * The browser camera, and the only place footage is captured on the web.
 *
 * `getUserMedia` + `MediaRecorder`, no library. What it measures is what a
 * browser can honestly measure — length, frame size, whether a usable audio
 * track was captured, and how bright the picture was — and nothing else. In
 * particular it reports `faceVisibleRatio: null`: detecting a face would mean
 * shipping a model to a family's phone, which this project does not do, and
 * substituting a proxy would let the review screen tell a parent a check passed
 * that was never run. `checkRecording` skips a null face ratio, and the review
 * screen names it as checked after upload. See
 * `shared/typescript/src/recording-rules.ts`.
 *
 * `fps` is null on the same principle when no frame count and no track setting
 * are available. Nothing here may stand a protocol target in for a reading the
 * browser did not take: that number would reach a child's clinical record
 * indistinguishable from a measured one.
 *
 * Every threshold and every duration comes from the shared catalogue. This file
 * contains no number a clinician chose.
 *
 * Two obligations here that are not features. The camera light goes out: every
 * track is stopped when recording finishes and again on unmount, because a
 * camera left live in a family's home is not acceptable. And the audio graph is
 * closed with it — an `AudioContext` left open holds the microphone just as
 * surely as a track does. `releaseCapture` is the single place all three are
 * let go, so no path can put down two of them and keep the third.
 */
import {
  ACTIVITIES,
  MIN_LIGHTING_SCORE,
  isLandscape,
  type ActivityKey,
  type RecordingMeasurements,
} from '@lumasense/shared';
import { Camera, Mic, MicOff, Square, Sun } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useCallback, useEffect, useRef, useState } from 'react';

import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';

/** One recording, as it leaves this component. */
export interface CapturedRecording {
  /** The encoded bytes. Never read into a string; handed to the uploader as-is. */
  readonly blob: Blob;
  /** The container `MediaRecorder` actually produced, sent as the Content-Type. */
  readonly contentType: string;
  readonly measurements: RecordingMeasurements;
  /**
   * Frames per second, or null where the browser offered nothing to measure.
   *
   * Null means "not measured" and must travel as null. The protocol's target
   * rate is not an answer to this question.
   */
  readonly fps: number | null;
  /**
   * The loudest analyser window heard during the take, as a root-mean-square
   * over one 2048-sample window, or null where no window was ever sampled.
   *
   * `measurements.hasAudioTrack` answers the `audio_available` dimension, and
   * that dimension asks whether a usable audio track exists — not whether the
   * room made a sound. This number is the separate, weaker thing the browser
   * actually heard, carried alongside so a screen can only tell a parent sound
   * is coming through when something was. Null is "not measured" and is not
   * evidence of silence; neither is a low value, since a child may be quiet.
   */
  readonly audioPeakRms: number | null;
}

/** Why the camera could not be opened, as a wording prefix. */
type CameraFault = 'permissionDenied' | 'noCamera' | 'cameraBusy' | 'unsupported';

type Phase = 'idle' | 'ready' | 'recording' | 'failed';

/**
 * Containers to try, best first.
 *
 * mp4 ahead of webm because the API accepts both and mp4 is what an iPhone
 * produces. The API drops codec parameters before matching the media type, so
 * the exact string here only has to be one `MediaRecorder` accepts.
 */
const MIME_CANDIDATES = [
  'video/mp4;codecs=avc1.42E01E,mp4a.40.2',
  'video/mp4',
  'video/webm;codecs=vp9,opus',
  'video/webm;codecs=vp8,opus',
  'video/webm',
] as const;

/** How often the counter runs, and how many of those ticks sample the picture. */
const TICK_MS = 250;
const SAMPLE_EVERY_TICKS = 4;

/**
 * Root-mean-square above which the microphone is audibly carrying something.
 *
 * Not a clinical threshold — the spec's `audio_available` dimension is a
 * boolean, and crossing this only confirms that the track is delivering sound.
 * Never falling below it is not evidence of anything: a child can be quiet. The
 * pipeline's audio quality control is the authority on usable audio.
 *
 * Exported so a screen wording `audioPeakRms` for a parent compares against the
 * same number this component heard with, rather than picking its own.
 */
export const AUDIO_SILENCE_RMS = 0.005;

/** Luminance sampling canvas. Tiny on purpose: a mean does not need pixels. */
const LUMA_SAMPLE_WIDTH = 32;
const LUMA_SAMPLE_HEIGHT = 18;

/**
 * Mean relative luminance of one frame, 0 to 1.
 *
 * Rec. 709 coefficients over the sRGB values the canvas returns. This detects a
 * picture that is too dark and nothing else — a strongly backlit child, which
 * server-side quality control also fails, reads as well lit here. That is the
 * limit of a mean, and the reason this score is advisory.
 *
 * @param frame Pixel data from the downscaled sample canvas.
 * @returns Mean luminance, or null when the frame carried no pixels.
 */
function meanLuminance(frame: ImageData): number | null {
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
 * Frames the element has presented since it started playing.
 *
 * Wrapped in a `try` because the DOM types declare `getVideoPlaybackQuality` on
 * every `HTMLVideoElement` while some older browsers genuinely lack it, where
 * calling it throws rather than returning undefined.
 *
 * @param video The preview element.
 * @returns The frame count, or null where the browser keeps none.
 */
function presentedFrames(video: HTMLVideoElement): number | null {
  try {
    return video.getVideoPlaybackQuality().totalVideoFrames;
  } catch {
    return null;
  }
}

/**
 * Whether the stream still carries an audio track the browser says is running.
 *
 * `muted` on a track is the browser's own statement that no samples are
 * arriving — an operating-system mute, or a microphone taken away mid-take —
 * and is unrelated to the muted preview element. This is the browser's direct
 * answer to what `audio_available` asks, which is why it decides the dimension
 * rather than a level reading taken from a fraction of the recording.
 *
 * @param stream The capture stream, or null once it has been released.
 * @returns True when at least one audio track is live, enabled and unmuted.
 */
export function hasLiveAudioTrack(stream: MediaStream | null): boolean {
  return (stream?.getAudioTracks() ?? []).some(
    (track) => track.readyState === 'live' && track.enabled && !track.muted,
  );
}

/**
 * The `audio_available` answer, from one expression so that the live indicator
 * and the blocking check on the review screen cannot disagree.
 *
 * The dimension asks whether a usable audio track was captured, and it blocks
 * upload. Deciding it on the level reading alone refused takes the microphone
 * had recorded perfectly well: the analyser sees one 2048-sample window per
 * tick, a sliver of the recording, so a parent who spoke between windows was
 * sent to do the whole activity again with the child. The track being live and
 * unmuted is the browser's own answer; a peak that crossed the threshold
 * corroborates it and sticks, so a microphone unplugged after the child
 * finished speaking does not retract what was already captured.
 *
 * This says a track exists, and deliberately nothing more. Whether anyone made
 * a sound is `peakRms`, which travels beside it — see `CapturedRecording`.
 *
 * @param stream The capture stream, or null once it has been released.
 * @param peakRms The loudest window heard so far, or null if none was sampled.
 * @returns True when the recording has an audio track worth uploading.
 */
export function hasAudioEvidence(stream: MediaStream | null, peakRms: number | null): boolean {
  return (peakRms ?? 0) >= AUDIO_SILENCE_RMS || hasLiveAudioTrack(stream);
}

/**
 * Fold one analyser window into the running peak level.
 *
 * A maximum rather than a mean, because the question the peak answers is
 * whether the microphone ever carried anything, and averaging a shout across a
 * minute of a quiet room hides it.
 *
 * @param previous The peak so far, or null before any window was read.
 * @param window One block of time-domain samples, each nominally -1 to 1.
 * @returns The larger of `previous` and this window's root-mean-square.
 */
export function peakRmsWith(previous: number | null, window: Float32Array): number {
  let squares = 0;
  for (const value of window) {
    squares += value * value;
  }
  const rms = window.length === 0 ? 0 : Math.sqrt(squares / window.length);
  return Math.max(previous ?? 0, rms);
}

/**
 * The length to report when a ticker reading reaches the activity ceiling.
 *
 * The maximum exactly, with no tolerance on the overshoot. When this returns a
 * number the component itself is about to cut the footage at that boundary, so
 * the boundary is what the file contains — this is not a measurement of the
 * encoded bytes, and nothing here reads them. Reporting the ticker's own
 * reading instead reported the moment the decision was taken, always a little
 * past the ceiling because `setInterval` re-arms after its callback runs, and
 * `checkRecording` then failed the take as `tooLong` — a blocking failure for a
 * recording the app itself ended at the limit, with no way for the parent to
 * comply except by recording shorter than the protocol allows. A tolerance band
 * only narrowed the window that happened in. `record_screen.dart` reports the
 * maximum unconditionally for the same cut, and the two clients must not
 * disagree about the same footage. The pipeline's quality control re-measures
 * the uploaded file and is the authority on its real length.
 *
 * @param elapsedS Wall clock since the recorder started.
 * @param maxDurationS The activity's maximum, from the shared catalogue.
 * @returns The length to report, or null while the take may keep running.
 */
export function autoStopDurationS(elapsedS: number, maxDurationS: number): number | null {
  return elapsedS >= maxDurationS ? maxDurationS : null;
}

/**
 * Seconds as `m:ss`, for a parent watching a counter.
 *
 * @param seconds Elapsed or remaining seconds.
 * @returns The formatted time.
 */
function formatDuration(seconds: number): string {
  const whole = Math.max(0, Math.floor(seconds));
  return `${String(Math.floor(whole / 60))}:${(whole % 60).toString().padStart(2, '0')}`;
}

/**
 * Which wording a `getUserMedia` rejection deserves.
 *
 * An unrecognised rejection falls to the blocked-camera wording. That is the
 * only branch with something a parent can actually do, and telling them to check
 * their browser's site settings costs nothing when the real cause was something
 * else.
 *
 * @param error Whatever the promise rejected with.
 * @returns The matching fault.
 */
export function faultFor(error: unknown): CameraFault {
  const name = error instanceof DOMException ? error.name : '';
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'noCamera';
  if (name === 'NotReadableError') return 'cameraBusy';
  return 'permissionDenied';
}

/** Everything one open of the camera holds, and all of it must be let go together. */
export interface CaptureResources {
  readonly stream: MediaStream | null;
  readonly audioContext: AudioContext | null;
  readonly recorder: MediaRecorder | null;
}

/**
 * Put down the camera, the microphone and the recorder.
 *
 * The recorder is detached and stopped *first*. Stopping a stream's tracks
 * makes a running `MediaRecorder` fire `stop`, and that handler assembles the
 * blob and hands it to `onCaptured` — so releasing tracks while a live recorder
 * still had its handlers attached delivered a take to a screen that had already
 * unmounted. Detaching before stopping drops the partial take, which is the
 * right outcome: a release happens because the parent left or because a second
 * open superseded this one, and neither is a finished recording.
 *
 * Safe on resources that are already gone, so callers may release twice.
 *
 * @param resources The stream, audio graph and recorder to let go.
 */
export function releaseCapture({ stream, audioContext, recorder }: CaptureResources): void {
  if (recorder !== null) {
    recorder.ondataavailable = null;
    recorder.onstop = null;
    if (recorder.state !== 'inactive') recorder.stop();
  }
  stream?.getTracks().forEach((track) => {
    track.stop();
  });
  if (audioContext !== null && audioContext.state !== 'closed') {
    void audioContext.close();
  }
}

/**
 * Whether the stream a `getUserMedia` promise just resolved with may be kept.
 *
 * The prompt in front of that promise is answered on the parent's own time,
 * which can be after they left the screen or after they tapped again and
 * started a second open. A stream that arrives for an attempt no longer in
 * charge is stopped here rather than returned, because nothing else will ever
 * hold a reference to it: the camera light would stay on in a family's home
 * with no UI attached to it.
 *
 * @param stream The stream the promise resolved with.
 * @param isCurrent Whether the attempt that asked for it is still the live one.
 * @returns True when the caller may store the stream.
 */
export function claimStream(stream: MediaStream, isCurrent: boolean): boolean {
  if (isCurrent) return true;
  stream.getTracks().forEach((track) => {
    track.stop();
  });
  return false;
}

export function CameraRecorder({
  activity,
  onCaptured,
}: {
  activity: ActivityKey;
  onCaptured: (recording: CapturedRecording) => void;
}): React.JSX.Element {
  const t = useTranslations();
  const info = ACTIVITIES[activity];

  const [phase, setPhase] = useState<Phase>('idle');
  const [fault, setFault] = useState<CameraFault | null>(null);
  const [elapsedS, setElapsedS] = useState(0);
  const [frameSize, setFrameSize] = useState<{ width: number; height: number } | null>(null);
  const [liveLuma, setLiveLuma] = useState<number | null>(null);
  const [liveAudio, setLiveAudio] = useState(false);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const audioContextRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const tickerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const startedAtRef = useRef(0);
  const startFramesRef = useRef<number | null>(null);
  const lumaSamplesRef = useRef<number[]>([]);
  // The loudest analyser window of this take, or null while none has been read.
  // Null travels to `CapturedRecording` as null: no window was sampled is not
  // the same statement as the room was silent.
  const peakRmsRef = useRef<number | null>(null);
  // A ref as well as a phase, because the auto-stop runs inside an interval
  // callback that closed over an earlier render. A stale `phase` there would let
  // a recording run past the activity's maximum, and stopping twice would throw.
  const stoppingRef = useRef(false);
  // The length to report for a take this component ended itself, or null when
  // the parent pressed stop. Set by the ticker, at the reading that tripped it.
  const truncatedAtRef = useRef<number | null>(null);
  // False from the moment the cleanup runs. `getUserMedia` resolves whenever the
  // parent answers the permission prompt, which can be after they have navigated
  // away, and anything the setup path assigns after that point is unreachable by
  // `release` — a live camera in a family's home with no UI attached to it.
  const aliveRef = useRef(true);
  // Bumped on every tap of the open button. Only the newest attempt may store
  // what it opened; an earlier one that resolves later stops its stream instead.
  const openGenerationRef = useRef(0);

  /** Release the camera, the microphone, the recorder and the timer. Safe to call twice. */
  const release = useCallback((): void => {
    if (tickerRef.current !== null) {
      clearInterval(tickerRef.current);
      tickerRef.current = null;
    }
    // The refs are cleared before anything is torn down, so the `stop` a
    // detached recorder might still queue finds nothing left to release and
    // cannot double-stop a track.
    const resources: CaptureResources = {
      stream: streamRef.current,
      audioContext: audioContextRef.current,
      recorder: recorderRef.current,
    };
    streamRef.current = null;
    audioContextRef.current = null;
    recorderRef.current = null;
    analyserRef.current = null;
    chunksRef.current = [];
    releaseCapture(resources);
    if (videoRef.current !== null) {
      videoRef.current.srcObject = null;
    }
  }, []);

  // The camera must not survive this component under any exit: the parent
  // navigating away mid-recording, the route changing, or a crash above.
  // Re-arming on mount rather than relying on the initial ref value, because
  // React's development double-invoke mounts, cleans up, and mounts again; a
  // flag only ever cleared would leave the second mount unable to open the
  // camera at all.
  useEffect(() => {
    aliveRef.current = true;
    return () => {
      aliveRef.current = false;
      release();
    };
  }, [release]);

  // Attaching the preview belongs here rather than in `openCamera`, which runs
  // from the `idle` and `failed` branches — both of which return before the
  // <video> element is rendered. Assigning `srcObject` there hits a null ref and
  // silently does nothing, leaving a black preview, a frame size of 0x0 and no
  // luminance samples at all: every take would then fail orientation, resolution
  // and lighting, three blocking dimensions, with no way for a parent to
  // succeed. `phase` is the dependency because the render that moves it to
  // `ready` is the one that first mounts the element, and `streamRef` is already
  // set by then.
  useEffect(() => {
    const video = videoRef.current;
    const stream = streamRef.current;
    if (video === null || stream === null) return;
    if (video.srcObject !== stream) {
      video.srcObject = stream;
    }
  }, [phase]);

  /** The `audio_available` answer for the stream and level this take has seen. */
  const audioPresent = useCallback(
    (): boolean => hasAudioEvidence(streamRef.current, peakRmsRef.current),
    [],
  );

  /**
   * Everything the browser measured, as one snapshot.
   *
   * `faceVisibleRatio` is null by construction. Nothing in this file may set it.
   */
  const snapshot = useCallback(
    (durationS: number): RecordingMeasurements => {
      const video = videoRef.current;
      const samples = lumaSamplesRef.current;
      return {
        durationS,
        widthPx: video?.videoWidth ?? 0,
        heightPx: video?.videoHeight ?? 0,
        faceVisibleRatio: null,
        lightingScore:
          samples.length === 0
            ? 0
            : samples.reduce((running, value) => running + value, 0) / samples.length,
        hasAudioTrack: audioPresent(),
      };
    },
    [audioPresent],
  );

  /** Take one luminance sample, and refresh the frame size with it. */
  const sampleFrame = useCallback((): void => {
    const video = videoRef.current;
    if (video === null || video.videoWidth === 0) return;
    setFrameSize({ width: video.videoWidth, height: video.videoHeight });
    canvasRef.current ??= document.createElement('canvas');
    const canvas = canvasRef.current;
    canvas.width = LUMA_SAMPLE_WIDTH;
    canvas.height = LUMA_SAMPLE_HEIGHT;
    const context = canvas.getContext('2d', { willReadFrequently: true });
    if (context === null) return;
    context.drawImage(video, 0, 0, LUMA_SAMPLE_WIDTH, LUMA_SAMPLE_HEIGHT);
    const luma = meanLuminance(context.getImageData(0, 0, LUMA_SAMPLE_WIDTH, LUMA_SAMPLE_HEIGHT));
    if (luma !== null) {
      lumaSamplesRef.current.push(luma);
      // The indicator shows the frame just sampled; the check on the review
      // screen uses the mean of every sample. They can differ for a moment, and
      // the one that decides whether a recording may be sent is the mean.
      setLiveLuma(luma);
    }
  }, []);

  /** Listen to one analyser window, and update what the parent is shown. */
  const sampleAudio = useCallback((): void => {
    const analyser = analyserRef.current;
    if (analyser !== null) {
      const buffer = new Float32Array(analyser.fftSize);
      analyser.getFloatTimeDomainData(buffer);
      // A running peak, which is also what leaves the component as
      // `audioPeakRms`. Keeping the loudest window rather than the latest makes
      // the indicator sticky: a child who is quiet for ten seconds has not lost
      // their microphone, and an indicator that flickers off during every pause
      // teaches a parent to ignore it.
      peakRmsRef.current = peakRmsWith(peakRmsRef.current, buffer);
    }
    setLiveAudio(audioPresent());
  }, [audioPresent]);

  /** Ask for the camera and show the preview. Runs on a parent's tap, never on load. */
  const openCamera = useCallback(async (): Promise<void> => {
    if (typeof MediaRecorder === 'undefined' || typeof navigator.mediaDevices === 'undefined') {
      setFault('unsupported');
      setPhase('failed');
      return;
    }

    // Every tap is its own attempt, and only the newest one may keep what it
    // opens. Two taps in a row used to leave both requests in flight; whichever
    // resolved second overwrote `streamRef` and `audioContextRef` by assignment,
    // and the first camera and microphone stayed live with nothing left holding
    // a reference to them — the camera light on in a family's home, and no way
    // for `release` to reach it. `aliveRef` does not cover this: the component
    // is very much alive.
    const generation = openGenerationRef.current + 1;
    openGenerationRef.current = generation;

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        // 1080p is the protocol's minimum, asked for as `ideal` so a camera that
        // cannot reach it still opens. The review step then reports the real
        // frame size, which is more use than a request that failed with nothing
        // on screen to explain it.
        video: { width: { ideal: 1920 }, height: { ideal: 1080 }, facingMode: 'user' },
        // Required by every activity in the spec, so it is not optional here.
        audio: true,
      });
      // The only await in the setup path, and the permission prompt in front of
      // it can be answered long after the parent has left the screen or tapped
      // again. Either way this attempt is no longer the one in charge: the
      // cleanup found `streamRef.current` still null and stopped nothing, or a
      // later attempt owns the refs. `claimStream` stops the tracks in that
      // case, and none of the state below is taken — no `AudioContext`, no
      // `setState`.
      if (!claimStream(stream, aliveRef.current && generation === openGenerationRef.current)) {
        return;
      }
      // Whatever a previous attempt left behind goes now, before the refs are
      // overwritten, because an assignment on top of a live stream is exactly
      // how the camera was orphaned.
      release();
      streamRef.current = stream;
      // The preview is NOT attached here — see `useEffect` on `phase` above.
      // At this point the component is still rendering the `idle` or `failed`
      // branch, both of which return before the <video> element exists.

      // Created after the tap, so the context starts running rather than
      // suspended, and torn down with the stream in `release`.
      const context = new AudioContext();
      // Stored before the graph is wired rather than after: `createAnalyser` or
      // `createMediaStreamSource` throwing would otherwise leave a running
      // context with nothing holding it, and an AudioContext holds the
      // microphone open just as a live track does.
      audioContextRef.current = context;
      const analyser = context.createAnalyser();
      context.createMediaStreamSource(stream).connect(analyser);
      analyserRef.current = analyser;

      // Seeded from the same evidence the review screen will use, so the card
      // does not sit on "no microphone" for the whole preview and then let the
      // recording through — an indicator that contradicts the check it stands
      // for is worse than none.
      setLiveAudio(audioPresent());
      setFault(null);
      setPhase('ready');
    } catch (error) {
      // A superseded attempt owns nothing and must release nothing. A first
      // prompt that is denied can reject after a second, granted one has
      // already opened the camera; releasing here would put the working camera
      // down and a failure on a screen that is showing a live preview.
      if (generation !== openGenerationRef.current) return;
      release();
      // A rejection can arrive after the unmount too — a denied prompt on a
      // screen the parent has already left. There is no fault to report to a
      // component that is gone, and `release` above has already run.
      if (!aliveRef.current) return;
      setFault(faultFor(error));
      setPhase('failed');
    }
  }, [audioPresent, release]);

  /** Stop the recorder. The blob is assembled in its `onstop` handler. */
  const stop = useCallback((): void => {
    if (stoppingRef.current) return;
    stoppingRef.current = true;
    if (tickerRef.current !== null) {
      clearInterval(tickerRef.current);
      tickerRef.current = null;
    }
    recorderRef.current?.stop();
  }, []);

  /** Begin recording, and arm the auto-stop at the activity's maximum length. */
  const start = useCallback((): void => {
    const stream = streamRef.current;
    if (stream === null) return;

    const mimeType = MIME_CANDIDATES.find((candidate) => MediaRecorder.isTypeSupported(candidate));
    if (mimeType === undefined) {
      release();
      setFault('unsupported');
      setPhase('failed');
      return;
    }

    chunksRef.current = [];
    lumaSamplesRef.current = [];
    peakRmsRef.current = null;
    stoppingRef.current = false;
    truncatedAtRef.current = null;
    startedAtRef.current = performance.now();
    startFramesRef.current = videoRef.current === null ? null : presentedFrames(videoRef.current);

    const recorder = new MediaRecorder(stream, { mimeType });
    recorderRef.current = recorder;

    recorder.ondataavailable = (event: BlobEvent): void => {
      if (event.data.size > 0) chunksRef.current.push(event.data);
    };

    recorder.onstop = (): void => {
      // Nothing to deliver to a component that is gone. `release` detaches this
      // handler, so on the ordinary unmount path it never runs at all; this
      // covers a `stop` already queued when the cleanup ran, which would
      // otherwise call `setCaptured` and `onCaptured` on an unmounted screen.
      if (!aliveRef.current) return;
      // `onstop` fires after the encoder has flushed, later still than the
      // reading that armed the stop, so the wall clock here always overshoots a
      // take this component cut short. Reporting that raw number made
      // `checkRecording` push `tooLong` — a blocking failure — for a recording
      // the app itself ended at the limit, leaving the parent told to redo the
      // activity and no way to comply except by recording shorter than the
      // protocol allows. `truncatedAtRef` is the ceiling the ticker truncated
      // the footage at, so it is the length of the file that exists, not a
      // measurement nobody took; the mobile app reports the same ceiling for
      // the same cut (mobile/lib/src/screens/record_screen.dart). Only a stop
      // the parent pressed reports the wall clock, and that one cannot cross
      // the ceiling.
      const durationS = truncatedAtRef.current ?? (performance.now() - startedAtRef.current) / 1000;
      // Read before `release`, which detaches the stream and zeroes the
      // element's frame size.
      const measurements = snapshot(durationS);
      const endFrames = videoRef.current === null ? null : presentedFrames(videoRef.current);
      const startFrames = startFramesRef.current;
      const trackFps = stream.getVideoTracks()[0]?.getSettings().frameRate;

      // Frames presented over the wall clock, which is what the camera actually
      // delivered. Where the browser keeps no frame count the track's own report
      // stands in, and where neither exists this stays null. It used to fall
      // back to `RECORDING_TARGET_FPS`, which put the rate the protocol asks for
      // into a child's record as though a camera had been observed running at
      // it — a value nobody took, indistinguishable afterwards from one that
      // was. The API's `fps` is optional for exactly this case.
      const measured =
        endFrames !== null && startFrames !== null && durationS > 0
          ? (endFrames - startFrames) / durationS
          : 0;
      let fps: number | null = null;
      if (measured > 0) {
        fps = measured;
      } else if (trackFps !== undefined && trackFps > 0) {
        fps = trackFps;
      }

      const blob = new Blob(chunksRef.current, { type: recorder.mimeType });
      const audioPeakRms = peakRmsRef.current;
      release();
      onCaptured({ blob, contentType: recorder.mimeType, measurements, fps, audioPeakRms });
    };

    recorder.start();
    setPhase('recording');
    setElapsedS(0);

    let ticks = 0;
    tickerRef.current = setInterval(() => {
      ticks += 1;
      const seconds = (performance.now() - startedAtRef.current) / 1000;
      setElapsedS(seconds);
      // Audio every tick, the picture every fourth. `audio_available` is
      // blocking and one window covers 2048 samples, so more windows is fewer
      // takes refused over a pause; a luminance mean has converged long before
      // it needs four readings a second, and drawing a frame to a canvas is the
      // expensive half of a sample.
      sampleAudio();
      if (ticks % SAMPLE_EVERY_TICKS === 0) sampleFrame();
      // Stopping at the maximum rather than letting the parent overrun: an
      // over-length recording is a blocking quality-control failure, and finding
      // that out after the child has left the room costs the whole session.
      const truncatedAtS = autoStopDurationS(seconds, info.maxDurationS);
      if (truncatedAtS !== null) {
        truncatedAtRef.current = truncatedAtS;
        stop();
      }
    }, TICK_MS);
  }, [info.maxDurationS, onCaptured, release, sampleAudio, sampleFrame, snapshot, stop]);

  if (phase === 'failed' && fault !== null) {
    return (
      <div className="space-y-4">
        <Alert tone="danger" title={t(`ui.record.${fault}Title`)}>
          {t(`ui.record.${fault}Body`)}
        </Alert>
        {fault !== 'unsupported' && (
          <Button
            size="lg"
            onClick={() => {
              void openCamera();
            }}
          >
            {t('ui.action.retry')}
          </Button>
        )}
      </div>
    );
  }

  if (phase === 'idle') {
    return (
      <div className="space-y-4">
        <Alert tone="info" title={t('ui.record.permissionTitle')}>
          {t('ui.record.permissionBody')}
        </Alert>
        <p className="text-sm text-muted-foreground">{t('ui.record.privacyOnDevice')}</p>
        <Button
          size="lg"
          className="w-full sm:w-auto"
          onClick={() => {
            void openCamera();
          }}
        >
          <Camera className="h-5 w-5" aria-hidden="true" />
          {t('ui.record.permissionAllow')}
        </Button>
      </div>
    );
  }

  const recording = phase === 'recording';
  const belowMinimum = recording && elapsedS < info.minDurationS;
  const remainingS = Math.max(0, info.maxDurationS - elapsedS);
  // The shared rule decides, not a comparison written here, so the advice on
  // this screen and the blocking check on the next one can never disagree.
  const portrait =
    frameSize !== null &&
    !isLandscape({
      durationS: elapsedS,
      widthPx: frameSize.width,
      heightPx: frameSize.height,
      faceVisibleRatio: null,
      lightingScore: liveLuma ?? 0,
      hasAudioTrack: liveAudio,
    });

  return (
    <div className="space-y-4">
      <div className="overflow-hidden rounded-lg bg-black">
        <video
          ref={videoRef}
          autoPlay
          muted
          playsInline
          aria-label={t('ui.record.cameraPreviewLabel')}
          className="aspect-video w-full object-cover"
          onLoadedMetadata={(event) => {
            const element = event.currentTarget;
            setFrameSize({ width: element.videoWidth, height: element.videoHeight });
          }}
        />
      </div>

      {portrait && (
        <Alert tone="warning" title={t('ui.record.rotateTitle')}>
          {t('ui.record.rotateBody')}
        </Alert>
      )}

      {/* One live region for the state of the recording. The counter below is
          deliberately outside it: announcing a new time four times a second
          would make a screen reader unusable. */}
      <p role="status" aria-live="polite" className="min-h-5 text-sm font-medium">
        {recording ? t('ui.record.recording') : ''}
        {belowMinimum
          ? ` ${t('ui.record.minimumNotReached', { time: formatDuration(info.minDurationS) })}`
          : ''}
      </p>

      {recording && (
        <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1 text-sm tabular-nums">
          <span className="font-medium">
            {t('ui.record.elapsed', { time: formatDuration(elapsedS) })}
          </span>
          <span className="text-muted-foreground">
            {t('ui.record.timeRemaining', { time: formatDuration(remainingS) })}
          </span>
        </div>
      )}

      <Card>
        <CardContent className="space-y-2 p-4 text-sm">
          <p className="font-medium">{t('ui.record.liveChecksTitle')}</p>
          <LiveCheck
            icon={Sun}
            label={t('ui.record.lightLabel')}
            ok={liveLuma !== null && liveLuma >= MIN_LIGHTING_SCORE}
            okText={t('ui.record.lightOk')}
            problemText={t('ui.record.lightLow')}
            hint={t('qc.environment.lighting.parent_hint')}
          />
          <LiveCheck
            icon={liveAudio ? Mic : MicOff}
            label={t('ui.record.audioLabel')}
            ok={liveAudio}
            okText={t('ui.record.audioOk')}
            problemText={t('ui.record.audioMissing')}
            hint={t('qc.audio.audio_available.parent_hint')}
          />
        </CardContent>
      </Card>

      {recording ? (
        <Button size="lg" variant="destructive" className="w-full" onClick={stop}>
          <Square className="h-5 w-5" aria-hidden="true" />
          {t('ui.record.stop')}
        </Button>
      ) : (
        <Button size="lg" className="w-full" onClick={start}>
          <Camera className="h-5 w-5" aria-hidden="true" />
          {t('ui.record.start')}
        </Button>
      )}
    </div>
  );
}

/**
 * One live indicator during recording.
 *
 * The short label says what looks wrong; the sentence saying what to do about it
 * is the catalogue's parent hint for the matching quality-control dimension,
 * never a second wording written here.
 */
function LiveCheck({
  icon: Icon,
  label,
  ok,
  okText,
  problemText,
  hint,
}: {
  icon: typeof Sun;
  label: string;
  ok: boolean;
  okText: string;
  problemText: string;
  hint: string;
}): React.JSX.Element {
  return (
    <div className="flex items-start gap-2">
      <Icon className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
      <div>
        <p>
          <span className="text-muted-foreground">{label}: </span>
          {ok ? okText : problemText}
        </p>
        {!ok && <p className="text-xs text-muted-foreground">{hint}</p>}
      </div>
    </div>
  );
}
