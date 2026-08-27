/**
 * What the file picker must refuse, and what it must never claim to have
 * measured.
 *
 * The invariant under test is the audio one. `RecordingMeasurements.hasAudioTrack`
 * is a boolean with no room for "unknown", and `audio_available` blocks upload,
 * so a browser that cannot answer the question must produce a refusal rather
 * than either lie: a track reported present that nobody found, or one reported
 * missing that nobody looked for. `probeAudioTrack` returning null is what makes
 * that refusal possible, so null is pinned here from every direction.
 *
 * WHAT THIS FILE CANNOT REACH, exactly as `camera-recorder.test.tsx` cannot:
 * there is no DOM in this workspace, so the decisions are exercised through the
 * functions the component calls, not through the component. That the picker
 * really refuses on a null probe, really revokes its object URL and really hands
 * the file over untouched is still only guaranteed by reading `file-picker.tsx`.
 */
import { describe, expect, it } from 'vitest';

import {
  lumaSampleCount,
  meanLuminance,
  probeAudioTrack,
  refuseBeforeDecoding,
} from './file-picker';

/** A stream with the tracks a probe would find, each counting its own stop. */
function fakeStream(
  audio: number,
  video = 1,
): { getAudioTracks: () => object[]; getTracks: () => { stopped: boolean; stop: () => void }[] } {
  const tracks = Array.from({ length: audio + video }, () => {
    const track = {
      stopped: false,
      stop: (): void => {
        track.stopped = true;
      },
    };
    return track;
  });
  return {
    getAudioTracks: () => tracks.slice(0, audio),
    getTracks: () => tracks,
  };
}

describe('refusing a file before anything is decoded', () => {
  it('refuses what is not a video at all', () => {
    expect(refuseBeforeDecoding({ type: 'application/pdf', size: 1000 })).toBe('notVideo');
    expect(refuseBeforeDecoding({ type: 'image/jpeg', size: 1000 })).toBe('notVideo');
  });

  it('refuses a video in a container the API will not take', () => {
    // A .mov from an iPhone. It is a video, and telling a parent it is not one
    // about a file they can watch reads as the app being broken - the refusal
    // has to be the one that names the formats.
    expect(refuseBeforeDecoding({ type: 'video/quicktime', size: 1000 })).toBe('wrongFormat');
    expect(refuseBeforeDecoding({ type: 'video/3gpp', size: 1000 })).toBe('wrongFormat');
  });

  it('refuses a file whose type the device never stated', () => {
    // The type travels as the Content-Type and the API matches on it, so an
    // empty one cannot be sent whatever the bytes turn out to be.
    expect(refuseBeforeDecoding({ type: '', size: 1000 })).toBe('wrongFormat');
  });

  it('takes the two containers the API accepts', () => {
    expect(refuseBeforeDecoding({ type: 'video/mp4', size: 1000 })).toBeNull();
    expect(refuseBeforeDecoding({ type: 'video/webm', size: 1000 })).toBeNull();
  });

  it('refuses a file past the cap before any bytes move', () => {
    expect(refuseBeforeDecoding({ type: 'video/mp4', size: 536_870_913 })).toBe('tooLarge');
    expect(refuseBeforeDecoding({ type: 'video/mp4', size: 536_870_912 })).toBeNull();
  });

  it('names the format before the size, so a .mov is not called too large', () => {
    expect(refuseBeforeDecoding({ type: 'video/quicktime', size: 999_999_999 })).toBe(
      'wrongFormat',
    );
  });
});

describe('whether the file carries an audio track', () => {
  it('says nothing at all when no browser answers', () => {
    // The whole point. An element with none of the four properties is not an
    // element with no audio, and this must not round to false.
    expect(probeAudioTrack({})).toBeNull();
  });

  it('reads Firefox mozHasAudio in both directions', () => {
    expect(probeAudioTrack({ mozHasAudio: true })).toBe(true);
    expect(probeAudioTrack({ mozHasAudio: false })).toBe(false);
  });

  it('reads a WebKit audio track list in both directions', () => {
    expect(probeAudioTrack({ audioTracks: { length: 1 } })).toBe(true);
    expect(probeAudioTrack({ audioTracks: { length: 0 } })).toBe(false);
  });

  it('reads a captured stream in both directions', () => {
    expect(probeAudioTrack({ captureStream: () => fakeStream(1) })).toBe(true);
    expect(probeAudioTrack({ captureStream: () => fakeStream(0) })).toBe(false);
    expect(probeAudioTrack({ mozCaptureStream: () => fakeStream(1) })).toBe(true);
  });

  it('puts every captured track down again', () => {
    // A probe, not a capture: a track left live holds the element's output open
    // for as long as the tab is.
    const stream = fakeStream(1);
    expect(probeAudioTrack({ captureStream: () => stream })).toBe(true);
    expect(stream.getTracks().every((track) => track.stopped)).toBe(true);
  });

  it('treats decoded audio bytes as evidence of a track and nothing as evidence of none', () => {
    expect(probeAudioTrack({ webkitAudioDecodedByteCount: 4096 })).toBe(true);
    // Zero is equally consistent with a browser that has decoded nothing yet,
    // so it is not an answer.
    expect(probeAudioTrack({ webkitAudioDecodedByteCount: 0 })).toBeNull();
  });

  it('lets any positive signal beat a negative one', () => {
    // Each positive says "there is audio here" for a reason; a capture that came
    // back empty may simply have been asked too early.
    expect(
      probeAudioTrack({ captureStream: () => fakeStream(0), webkitAudioDecodedByteCount: 4096 }),
    ).toBe(true);
    expect(probeAudioTrack({ mozHasAudio: true, audioTracks: { length: 0 } })).toBe(true);
  });

  it('ignores properties of the wrong type rather than coercing them', () => {
    expect(probeAudioTrack({ mozHasAudio: 'yes' })).toBeNull();
    expect(probeAudioTrack({ audioTracks: 3 })).toBeNull();
    expect(probeAudioTrack({ captureStream: 'no' })).toBeNull();
  });

  it('survives a browser whose capture method throws', () => {
    expect(
      probeAudioTrack({
        captureStream: () => {
          throw new Error('not supported for this element');
        },
      }),
    ).toBeNull();
  });
});

describe('the lighting sample', () => {
  it('is on the recorder’s scale', () => {
    // Mid grey is 128/255 by the Rec. 709 weights, which sum to 1. The same
    // footage must score the same whether it was recorded here or brought here,
    // and this is the number that says so.
    const grey = new Uint8ClampedArray(4 * 16).fill(128);
    for (let index = 3; index < grey.length; index += 4) grey[index] = 255;
    expect(meanLuminance({ data: grey })).toBeCloseTo(128 / 255, 6);
  });

  it('reports nothing for a frame with no pixels', () => {
    expect(meanLuminance({ data: new Uint8ClampedArray(0) })).toBeNull();
  });

  it('takes one sample a second, up to a ceiling', () => {
    expect(lumaSampleCount(6)).toBe(6);
    expect(lumaSampleCount(240)).toBe(12);
  });

  it('always takes at least one sample of a recording shorter than a second', () => {
    // Such a recording fails the duration check anyway, but a zero-sample mean
    // would refuse it as unreadable instead - which says the device could not
    // open it, when it opened it perfectly well.
    expect(lumaSampleCount(0.5)).toBe(1);
  });
});
