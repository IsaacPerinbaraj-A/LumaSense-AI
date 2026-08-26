/// On-device recording rules for the parent app (build spec 2.8, 2.9, Section 7).
///
/// These are the checks the camera and review screens run *before* upload, so a
/// parent learns a recording is unusable while the child is still in front of the
/// camera - rather than receiving a re-record notification hours later.
///
/// They are a fast local approximation of server-side QC, never a replacement:
/// the authoritative QC runs in the pipeline and is what sets a video's status.
library;

import 'generated/constants.dart';

/// Why an on-device pre-upload check failed.
///
/// Each value maps to the server-side QC dimension that would also have caught
/// it, so the parent sees the same explanation in both places.
enum PreUploadIssue {
  /// The recording is not in landscape orientation.
  orientation('orientation'),

  /// The recording is shorter than the activity allows.
  tooShort('duration'),

  /// The recording is longer than the activity allows.
  tooLong('duration'),

  /// The frame height is below the 1080p minimum.
  resolution('resolution'),

  /// No face was detected often enough during the recording.
  faceNotVisible('face_visible'),

  /// The scene was too dark or too strongly backlit.
  lighting('lighting'),

  /// No usable audio track was captured.
  audioMissing('audio_available'),
  ;

  const PreUploadIssue(this.qcDimensionKey);

  /// The server-side QC dimension this issue corresponds to.
  final String qcDimensionKey;

  /// Localisation key for the parent-facing hint explaining how to fix this.
  String get parentHintKey =>
      qcParentHintKeys[qcDimensionKey] ?? 'qc.video.integrity.parent_hint';

  /// Whether this issue would block analysis server-side.
  ///
  /// A blocking issue must be fixed before upload; a non-blocking one is shown
  /// as advice and the parent may continue.
  bool get isBlocking => qcDimensionIsBlocking[qcDimensionKey] ?? true;
}

/// What the camera captured, as measured on device before upload.
class RecordingMeasurements {
  /// Creates a set of on-device measurements for one recording.
  const RecordingMeasurements({
    required this.durationS,
    required this.widthPx,
    required this.heightPx,
    required this.faceVisibleRatio,
    required this.lightingScore,
    required this.hasAudioTrack,
  });

  /// Recording length in seconds.
  final double durationS;

  /// Frame width in pixels.
  final int widthPx;

  /// Frame height in pixels.
  final int heightPx;

  /// Proportion of sampled frames in which a face was detected, 0 to 1.
  final double faceVisibleRatio;

  /// Lighting adequacy, 0 (unusable) to 1 (ideal).
  final double lightingScore;

  /// Whether a non-silent audio track was captured.
  final bool hasAudioTrack;

  /// Whether the frame is wider than it is tall.
  bool get isLandscape => widthPx > heightPx;
}

/// Minimum proportion of frames a face must be visible in to pass on device.
///
/// Deliberately more permissive than server-side QC: the on-device check exists
/// to catch obviously unusable recordings, not to second-guess the pipeline.
const double minFaceVisibleRatio = 0.35;

/// Minimum lighting score accepted on device.
const double minLightingScore = 0.25;

/// Run every on-device pre-upload check for one activity.
///
/// Returns the issues found, in the order the review screen should present them.
/// An empty list means the recording may be uploaded.
List<PreUploadIssue> checkRecording(
  Activity activity,
  RecordingMeasurements measurements,
) {
  final List<PreUploadIssue> issues = <PreUploadIssue>[];

  if (!measurements.isLandscape) {
    issues.add(PreUploadIssue.orientation);
  }
  if (measurements.durationS < activity.minDurationS) {
    issues.add(PreUploadIssue.tooShort);
  } else if (measurements.durationS > activity.maxDurationS) {
    issues.add(PreUploadIssue.tooLong);
  }
  if (measurements.heightPx < recordingMinHeightPx) {
    issues.add(PreUploadIssue.resolution);
  }
  if (measurements.faceVisibleRatio < minFaceVisibleRatio) {
    issues.add(PreUploadIssue.faceNotVisible);
  }
  if (measurements.lightingScore < minLightingScore) {
    issues.add(PreUploadIssue.lighting);
  }
  if (activity.audioRequired && !measurements.hasAudioTrack) {
    issues.add(PreUploadIssue.audioMissing);
  }

  return issues;
}

/// Whether the recording may be uploaded, given the issues found.
///
/// Only blocking issues prevent upload. A recording with advisory issues is
/// uploaded with the parent's confirmation.
bool canUpload(List<PreUploadIssue> issues) =>
    !issues.any((PreUploadIssue issue) => issue.isBlocking);
