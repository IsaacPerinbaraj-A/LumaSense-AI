/**
 * Pre-upload recording checks for the browser (build spec 2.8, 2.9, Section 7).
 *
 * The TypeScript mirror of `shared/dart/lib/src/recording_rules.dart`, value for
 * value: a parent recording from a laptop and a parent recording from the phone
 * must be told the same thing about the same footage. These checks run *before*
 * upload so a problem is found while the child is still in front of the camera,
 * rather than as a re-record notification hours later. They approximate
 * server-side QC and never replace it - the pipeline sets a video's status.
 *
 * ONE DELIBERATE DEGRADATION AGAINST THE MOBILE APP. `faceVisibleRatio` is
 * `number | null` here, because detecting a face in the browser would mean
 * shipping a detection model to the client, which this project does not do. When
 * it is `null` the face rule is SKIPPED, and a skipped check is not a passed
 * check: nothing may report `face_visible` as satisfied on the strength of a
 * measurement that was never taken. `WEB_UNMEASURED_QC_DIMENSIONS` names the
 * dimensions in that position so the review screen can tell the parent which
 * checks only run after upload, instead of showing them an all-clear the browser
 * cannot honestly give.
 *
 * The thresholds below are duplicated from the Dart file by hand and guarded by
 * `backend/tests/shared/test_recording_rules_parity.py`.
 */

import {
  ACTIVITIES,
  QC_DIMENSION_IS_BLOCKING,
  QC_PARENT_HINT_KEYS,
  RECORDING_MIN_HEIGHT_PX,
  type ActivityKey,
  type QcDimensionKey,
} from './generated/constants';

/**
 * Why an on-device pre-upload check failed, and the QC dimension it approximates.
 *
 * Each issue maps to the server-side dimension that would also have caught it, so
 * the parent sees the same explanation in both places. `tooShort` and `tooLong`
 * share a dimension because server-side QC reports one duration verdict.
 */
export const PRE_UPLOAD_ISSUES = {
  orientation: 'orientation',
  tooShort: 'duration',
  tooLong: 'duration',
  resolution: 'resolution',
  faceNotVisible: 'face_visible',
  lighting: 'lighting',
  audioMissing: 'audio_available',
} as const satisfies Readonly<Record<string, QcDimensionKey>>;

/** One reason a recording failed a pre-upload check. */
export type PreUploadIssue = keyof typeof PRE_UPLOAD_ISSUES;

/** The QC dimension `issue` corresponds to server-side. */
export function qcDimensionForIssue(issue: PreUploadIssue): QcDimensionKey {
  return PRE_UPLOAD_ISSUES[issue];
}

/** Localisation key for the parent-facing hint explaining how to fix `issue`. */
export function parentHintKeyForIssue(issue: PreUploadIssue): string {
  return QC_PARENT_HINT_KEYS[PRE_UPLOAD_ISSUES[issue]];
}

/**
 * Whether `issue` would block analysis server-side.
 *
 * A blocking issue must be fixed before upload; a non-blocking one is shown as
 * advice and the parent may continue.
 */
export function isBlockingIssue(issue: PreUploadIssue): boolean {
  return QC_DIMENSION_IS_BLOCKING[PRE_UPLOAD_ISSUES[issue]];
}

/** What the camera captured, as measured in the browser before upload. */
export interface RecordingMeasurements {
  /** Recording length in seconds. */
  readonly durationS: number;
  /** Frame width in pixels. */
  readonly widthPx: number;
  /** Frame height in pixels. */
  readonly heightPx: number;
  /**
   * Proportion of sampled frames in which a face was detected, 0 to 1, or `null`
   * when the browser could not measure it. `null` skips the face rule; it never
   * passes it.
   */
  readonly faceVisibleRatio: number | null;
  /** Lighting adequacy, 0 (unusable) to 1 (ideal). */
  readonly lightingScore: number;
  /** Whether a non-silent audio track was captured. */
  readonly hasAudioTrack: boolean;
}

/**
 * QC dimensions the browser cannot measure, and therefore does not check.
 *
 * The review screen lists these as "checked after upload". Presenting them as
 * passed would tell a parent their recording is usable when nothing established
 * that it is.
 */
export const WEB_UNMEASURED_QC_DIMENSIONS = ['face_visible'] as const;

/**
 * Minimum proportion of frames a face must be visible in to pass pre-upload.
 *
 * Deliberately more permissive than server-side QC: the pre-upload check exists
 * to catch obviously unusable recordings, not to second-guess the pipeline.
 */
export const MIN_FACE_VISIBLE_RATIO = 0.35;

/** Minimum lighting score accepted before upload. */
export const MIN_LIGHTING_SCORE = 0.25;

/** Whether the frame is wider than it is tall. */
export function isLandscape(measurements: RecordingMeasurements): boolean {
  return measurements.widthPx > measurements.heightPx;
}

/**
 * Run every pre-upload check for one activity.
 *
 * Returns the issues found, in the order the review screen should present them.
 * An empty list means the recording may be uploaded.
 */
export function checkRecording(
  activity: ActivityKey,
  measurements: RecordingMeasurements,
): readonly PreUploadIssue[] {
  const info = ACTIVITIES[activity];
  const issues: PreUploadIssue[] = [];

  if (!isLandscape(measurements)) {
    issues.push('orientation');
  }
  if (measurements.durationS < info.minDurationS) {
    issues.push('tooShort');
  } else if (measurements.durationS > info.maxDurationS) {
    issues.push('tooLong');
  }
  if (measurements.heightPx < RECORDING_MIN_HEIGHT_PX) {
    issues.push('resolution');
  }
  // Skipped, not passed, when the browser measured nothing. See the module
  // docstring: reporting an unmeasured dimension as satisfied is the failure
  // mode this branch exists to avoid.
  const faceRatio = measurements.faceVisibleRatio;
  if (faceRatio !== null && faceRatio < MIN_FACE_VISIBLE_RATIO) {
    issues.push('faceNotVisible');
  }
  if (measurements.lightingScore < MIN_LIGHTING_SCORE) {
    issues.push('lighting');
  }
  if (info.audioRequired && !measurements.hasAudioTrack) {
    issues.push('audioMissing');
  }

  return issues;
}

/**
 * Whether the recording may be uploaded, given the issues found.
 *
 * Only blocking issues prevent upload. A recording with advisory issues is
 * uploaded with the parent's confirmation.
 */
export function canUpload(issues: readonly PreUploadIssue[]): boolean {
  return !issues.some(isBlockingIssue);
}
