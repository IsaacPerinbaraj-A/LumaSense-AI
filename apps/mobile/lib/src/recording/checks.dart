/// On-device checks, run before a recording is queued for upload.
///
/// The rules themselves live in `package:lumasense_shared` and are generated
/// from the clinical spec — this file only measures. Restating a duration bound
/// here would mean two sources for one clinical fact, and the app's copy would
/// be the one nobody updates.
///
/// These checks are deliberately **more permissive** than server-side QC. They
/// exist to stop a family uploading 90 MB over mobile data that was never going
/// to be usable — a recording in portrait, or with the camera facing a wall.
/// Deciding whether a recording is clinically adequate is the pipeline's job,
/// and second-guessing it here would send families back to re-record things
/// that were fine.
library;

import 'package:lumasense_shared/lumasense_shared.dart';

/// The outcome of the pre-upload checks for one recording.
class PreUploadResult {
  /// Creates a result from the issues found.
  const PreUploadResult(this.issues);

  /// Every issue found, in the order the rules declare them.
  final List<PreUploadIssue> issues;

  /// Whether the recording may be queued.
  bool get passed => issues.isEmpty;

  /// The QC dimension keys the issues map to, for the hint the parent sees.
  List<String> get hintKeys =>
      issues.map((PreUploadIssue issue) => issue.qcDimensionKey).toList();
}

/// Run every on-device check for one activity.
///
/// Returns the issues rather than a bare boolean: a parent told only "that did
/// not work" cannot do anything differently, and the whole point of checking on
/// the device is to say what to change while the child is still in the room.
PreUploadResult runPreUploadChecks({
  required Activity activity,
  required RecordingMeasurements measurements,
}) {
  return PreUploadResult(checkRecording(activity, measurements));
}
