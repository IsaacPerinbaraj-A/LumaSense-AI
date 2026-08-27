/**
 * What the camera recorder must do with the hardware, and with the truth.
 *
 * Two kinds of claim are pinned here. The first is that the camera light goes
 * out: every path that puts a stream down actually stops its tracks, closes the
 * audio graph and detaches the recorder, and no path that takes a new stream
 * can leave an older one running in a family's home with nothing holding a
 * reference to it. The second is that no number leaves this component saying
 * more than the browser measured — the length reported for a take the client
 * itself cut, and the separation between "an audio track exists" and "somebody
 * made a sound".
 *
 * WHAT THIS FILE CANNOT REACH. There is no DOM here: the web workspace has no
 * `jsdom` and no `@testing-library/react`, and installing either is out of
 * scope for this round. So these tests exercise the extracted decisions the
 * component calls, not the component. The wiring between them — that the
 * unmount cleanup really calls `release`, that `openCamera` really consults
 * `claimStream` before assigning, that `onstop` really returns early when the
 * screen is gone — is still only guaranteed by reading `camera-recorder.tsx`.
 * A render-level suite is the thing that would close that gap.
 */
import { ACTIVITIES, ACTIVITY_KEYS } from '@lumasense/shared';
import { describe, expect, it } from 'vitest';

import {
  AUDIO_SILENCE_RMS,
  autoStopDurationS,
  claimStream,
  faultFor,
  hasAudioEvidence,
  hasLiveAudioTrack,
  peakRmsWith,
  releaseCapture,
} from './camera-recorder';

/** A track that records whether anything ever stopped it. */
interface FakeTrack {
  kind: 'audio' | 'video';
  readyState: 'live' | 'ended';
  enabled: boolean;
  muted: boolean;
  stops: number;
  stop: () => void;
}

function fakeTrack(kind: 'audio' | 'video', overrides: Partial<FakeTrack> = {}): FakeTrack {
  const track: FakeTrack = {
    kind,
    readyState: 'live',
    enabled: true,
    muted: false,
    stops: 0,
    stop: (): void => {
      track.stops += 1;
      track.readyState = 'ended';
    },
    ...overrides,
  };
  return track;
}

/** A stream over `tracks`, shaped like the three getters this component uses. */
function fakeStream(tracks: FakeTrack[]): MediaStream {
  return {
    getTracks: () => tracks,
    getAudioTracks: () => tracks.filter((track) => track.kind === 'audio'),
    getVideoTracks: () => tracks.filter((track) => track.kind === 'video'),
  } as unknown as MediaStream;
}

/** A camera-and-microphone stream, which is what every activity asks for. */
function fakeCaptureStream(): { stream: MediaStream; tracks: FakeTrack[] } {
  const tracks = [fakeTrack('video'), fakeTrack('audio')];
  return { stream: fakeStream(tracks), tracks };
}

interface FakeContext {
  state: AudioContextState;
  closes: number;
  close: () => Promise<void>;
}

function fakeContext(state: AudioContextState = 'running'): FakeContext {
  const context: FakeContext = {
    state,
    closes: 0,
    close: (): Promise<void> => {
      context.closes += 1;
      context.state = 'closed';
      return Promise.resolve();
    },
  };
  return context;
}

/**
 * A recorder that fires `onstop` when it is stopped, as a real one does.
 *
 * That callback is the whole point of the fake: the bug being guarded against
 * is `onstop` running — assembling a blob and handing it to `onCaptured` — for
 * a component that no longer exists.
 */
interface FakeRecorder {
  state: RecordingState;
  stops: number;
  deliveries: number;
  chunks: number;
  ondataavailable: (() => void) | null;
  onstop: (() => void) | null;
  stop: () => void;
}

function fakeRecorder(state: RecordingState = 'recording'): FakeRecorder {
  const recorder: FakeRecorder = {
    state,
    stops: 0,
    deliveries: 0,
    chunks: 0,
    // Attached like the real one, so that "detached" is an observable change
    // rather than a property that was always null.
    ondataavailable: (): void => {
      recorder.chunks += 1;
    },
    onstop: (): void => {
      recorder.deliveries += 1;
    },
    stop: (): void => {
      recorder.stops += 1;
      recorder.state = 'inactive';
      recorder.onstop?.();
    },
  };
  return recorder;
}

describe('releaseCapture', () => {
  it('stops every track and closes the audio graph', () => {
    const { stream, tracks } = fakeCaptureStream();
    const context = fakeContext();

    releaseCapture({
      stream,
      audioContext: context as unknown as AudioContext,
      recorder: null,
    });

    expect(tracks.map((track) => track.readyState)).toEqual(['ended', 'ended']);
    expect(context.closes).toBe(1);
  });

  it('detaches and stops a recorder that is still running', () => {
    const { stream } = fakeCaptureStream();
    const recorder = fakeRecorder('recording');

    releaseCapture({
      stream,
      audioContext: fakeContext() as unknown as AudioContext,
      recorder: recorder as unknown as MediaRecorder,
    });

    expect(recorder.stops).toBe(1);
    expect(recorder.onstop).toBeNull();
    expect(recorder.ondataavailable).toBeNull();
  });

  it('does not deliver a take from the recording it stopped', () => {
    // The unmount-mid-recording case. Stopping the tracks makes a live
    // `MediaRecorder` fire `stop`, and before the handlers were detached that
    // ran `setCaptured` and `onCaptured` on a screen the parent had left.
    const { stream } = fakeCaptureStream();
    const recorder = fakeRecorder('recording');

    releaseCapture({
      stream,
      audioContext: null,
      recorder: recorder as unknown as MediaRecorder,
    });

    expect(recorder.deliveries).toBe(0);
  });

  it('leaves an inactive recorder alone rather than stopping it twice', () => {
    // The ordinary finish: `onstop` calls `release`, by which point the
    // recorder has already stopped itself. Stopping it again throws.
    const recorder = fakeRecorder('inactive');

    releaseCapture({
      stream: null,
      audioContext: null,
      recorder: recorder as unknown as MediaRecorder,
    });

    expect(recorder.stops).toBe(0);
    expect(recorder.onstop).toBeNull();
  });

  it('is safe on nothing, and on a context already closed', () => {
    const closed = fakeContext('closed');

    expect(() => {
      releaseCapture({ stream: null, audioContext: null, recorder: null });
      releaseCapture({
        stream: null,
        audioContext: closed as unknown as AudioContext,
        recorder: null,
      });
    }).not.toThrow();
    expect(closed.closes).toBe(0);
  });
});

describe('claimStream', () => {
  it('hands the stream to the attempt still in charge', () => {
    const { stream, tracks } = fakeCaptureStream();

    expect(claimStream(stream, true)).toBe(true);
    expect(tracks.every((track) => track.readyState === 'live')).toBe(true);
  });

  it('stops a stream that arrives after the screen is gone', () => {
    // `getUserMedia` resolves when the parent answers the permission prompt,
    // which can be long after they navigated away. Nothing else will ever hold
    // this stream, so if it is not stopped here the camera stays on.
    const { stream, tracks } = fakeCaptureStream();

    expect(claimStream(stream, false)).toBe(false);
    expect(tracks.map((track) => track.readyState)).toEqual(['ended', 'ended']);
    expect(tracks.map((track) => track.stops)).toEqual([1, 1]);
  });

  it('orphans neither stream when a second open supersedes the first', () => {
    // Two taps, both requests in flight. The generation counter makes exactly
    // one of them current; the other must not simply be dropped on the floor.
    const first = fakeCaptureStream();
    const second = fakeCaptureStream();
    let openGeneration = 0;
    openGeneration += 1;
    const firstAttempt = openGeneration;
    openGeneration += 1;
    const secondAttempt = openGeneration;

    const firstKept = claimStream(first.stream, firstAttempt === openGeneration);
    const secondKept = claimStream(second.stream, secondAttempt === openGeneration);

    expect(firstKept).toBe(false);
    expect(secondKept).toBe(true);
    expect(first.tracks.every((track) => track.readyState === 'ended')).toBe(true);
    expect(second.tracks.every((track) => track.readyState === 'live')).toBe(true);
  });
});

describe('autoStopDurationS', () => {
  it('keeps the take running below the ceiling', () => {
    expect(autoStopDurationS(0, 60)).toBeNull();
    expect(autoStopDurationS(59.999, 60)).toBeNull();
  });

  it('reports exactly the maximum, whatever the overshoot', () => {
    // The point of the rule. `setInterval` re-arms after its callback runs, so
    // the reading that trips the stop is always a little past the ceiling, and
    // a throttled tab can be a long way past it. This component truncated the
    // footage at the ceiling either way, so the ceiling is what it reports;
    // the pipeline's quality control re-measures the file.
    for (const overshootS of [0, 0.001, 0.25, 0.31, 5, 120]) {
      expect(autoStopDurationS(60 + overshootS, 60)).toBe(60);
    }
  });

  it('agrees with the mobile client for every activity', () => {
    // `record_screen.dart` reports `maxDurationS` for a take it auto-stopped.
    // Two clients must not describe the same footage differently.
    for (const key of ACTIVITY_KEYS) {
      const maxDurationS = ACTIVITIES[key].maxDurationS;
      expect(autoStopDurationS(maxDurationS + 0.4, maxDurationS)).toBe(maxDurationS);
    }
  });

  it('is the whole duration an auto-stopped take reports', () => {
    // Mirrors the expression in `onstop`: the truncation point wins, and the
    // wall clock is only used for a stop the parent pressed, which cannot
    // cross the ceiling.
    const maxDurationS = ACTIVITIES.a5.maxDurationS;
    const wallClockS = maxDurationS + 0.37;

    expect(autoStopDurationS(wallClockS, maxDurationS) ?? wallClockS).toBe(maxDurationS);
    expect(autoStopDurationS(12, maxDurationS) ?? 12).toBe(12);
  });
});

describe('hasAudioEvidence', () => {
  it('passes a live track in a silent room', () => {
    // Deliberate. The dimension is `audio_available` — whether a usable track
    // exists — and a child who says nothing has not lost their microphone.
    // Making this harder to satisfy sends families back to re-record footage
    // that was fine. What the room sounded like travels separately.
    const { stream } = fakeCaptureStream();

    expect(hasAudioEvidence(stream, null)).toBe(true);
    expect(hasAudioEvidence(stream, 0)).toBe(true);
  });

  it('fails when no track is live and nothing was ever heard', () => {
    expect(hasAudioEvidence(null, null)).toBe(false);
    expect(hasAudioEvidence(fakeStream([fakeTrack('video')]), null)).toBe(false);
    expect(hasAudioEvidence(fakeStream([fakeTrack('audio', { muted: true })]), null)).toBe(false);
    expect(hasAudioEvidence(fakeStream([fakeTrack('audio', { enabled: false })]), null)).toBe(
      false,
    );
    expect(hasAudioEvidence(fakeStream([fakeTrack('audio', { readyState: 'ended' })]), null)).toBe(
      false,
    );
  });

  it('keeps what was already captured when the microphone is taken away', () => {
    // A microphone unplugged after the child finished speaking does not
    // retract the sound already on the recording.
    expect(hasAudioEvidence(null, AUDIO_SILENCE_RMS)).toBe(true);
    expect(hasAudioEvidence(null, AUDIO_SILENCE_RMS / 2)).toBe(false);
  });
});

describe('peakRmsWith', () => {
  it('measures the level of one window', () => {
    // A constant window's root-mean-square is its own amplitude.
    expect(peakRmsWith(null, new Float32Array(8).fill(0.5))).toBeCloseTo(0.5, 10);
    expect(peakRmsWith(null, new Float32Array(8))).toBe(0);
  });

  it('never falls back once something loud has been heard', () => {
    const loud = peakRmsWith(null, new Float32Array(8).fill(0.4));

    expect(peakRmsWith(loud, new Float32Array(8))).toBe(loud);
    expect(peakRmsWith(loud, new Float32Array(8).fill(0.01))).toBe(loud);
  });

  it('reports a quiet room as quiet rather than as nothing', () => {
    // The separation the review screen needs: a track can exist while the peak
    // sits under the threshold, and only the peak may be used to tell a parent
    // that sound is coming through.
    const peak = peakRmsWith(null, new Float32Array(8).fill(AUDIO_SILENCE_RMS / 10));

    expect(peak).toBeGreaterThan(0);
    expect(peak).toBeLessThan(AUDIO_SILENCE_RMS);
    expect(hasAudioEvidence(null, peak)).toBe(false);
  });

  it('treats an empty window as nothing heard', () => {
    expect(peakRmsWith(null, new Float32Array(0))).toBe(0);
    expect(peakRmsWith(0.2, new Float32Array(0))).toBe(0.2);
  });
});

describe('hasLiveAudioTrack', () => {
  it('is false for a released stream', () => {
    expect(hasLiveAudioTrack(null)).toBe(false);
  });

  it('needs only one live track among several', () => {
    const stream = fakeStream([
      fakeTrack('audio', { readyState: 'ended' }),
      fakeTrack('audio'),
      fakeTrack('video'),
    ]);

    expect(hasLiveAudioTrack(stream)).toBe(true);
  });
});

describe('faultFor', () => {
  it('names the faults a parent can do something about', () => {
    expect(faultFor(new DOMException('', 'NotFoundError'))).toBe('noCamera');
    expect(faultFor(new DOMException('', 'OverconstrainedError'))).toBe('noCamera');
    expect(faultFor(new DOMException('', 'NotReadableError'))).toBe('cameraBusy');
    expect(faultFor(new DOMException('', 'NotAllowedError'))).toBe('permissionDenied');
  });

  it('falls back to the wording with an action in it', () => {
    // An unrecognised rejection is still most likely a blocked camera, and
    // "check your browser's site settings" costs nothing when it is not.
    expect(faultFor(new Error('something else'))).toBe('permissionDenied');
    expect(faultFor(undefined)).toBe('permissionDenied');
  });
});
