// ---------------------------------------------------------------------------
// GENERATED FILE - DO NOT EDIT.
//
// Source of truth : packages/shared/spec/*.json
// Generator       : packages/shared/codegen/emit_dart.py
// Spec digest     : 804ea9d5fdd4dff4
//
// Regenerate with : python packages/shared/codegen/generate.py
// Verify in CI    : python packages/shared/codegen/generate.py --check
// ---------------------------------------------------------------------------

/// Clinical constants for the LumaSense AI parent app, generated from the
/// shared specification. Do not edit; edit packages/shared/spec/*.json.
library;

// --- system metadata -------------------------------------------------------

const String productName = 'LumaSense AI';
const String specVersion = '1.0.0';
const String featureSchemaVersion = 'v1';
const String participantCodePattern = '^[A-Z]{2,5}-[0-9]{4,6}\$';
const String defaultLocale = 'en';
const String specDigest = '804ea9d5fdd4dff4';
const List<String> supportedLocales = ['en', 'ta'];

// --- verbatim clinical wording (build spec 2.6, 2.9, 2.10, 2.11) -----------
//
// Contractual strings. The parent app renders the re-record message exactly as
// written here, in the parent's chosen locale.

const String disclaimer = 'Decision support — not a replacement for clinical assessment.';
const String interventionPrioritiesTitle = 'Suggested intervention priorities for SLP review';
const String rerecordMessage = 'Please record this activity again.';
const String notPhysicallyDemonstrable = 'Not physically demonstrable';

// --- enumerations ----------------------------------------------------------

/// Role-based access roles.
enum Role {
  parent('parent'),
  slp('slp'),
  researcher('researcher'),
  admin('admin'),
  ;

  const Role(this.key);

  /// The wire value used by the API and by the shared specification.
  final String key;

  /// Parse a wire value, or throw if it is not a known Role.
  static Role fromKey(String value) =>
      Role.values.firstWhere((item) => item.key == value);
}

/// Participant groups (build spec 2.4).
enum ParticipantGroup {
  g1('g1'),
  g2('g2'),
  g3('g3'),
  ;

  const ParticipantGroup(this.key);

  /// The wire value used by the API and by the shared specification.
  final String key;

  /// Parse a wire value, or throw if it is not a known ParticipantGroup.
  static ParticipantGroup fromKey(String value) =>
      ParticipantGroup.values.firstWhere((item) => item.key == value);
}

/// Video processing status shown on the activity checklist.
enum VideoStatus {
  uploaded('uploaded'),
  qcPending('qc_pending'),
  qcFailed('qc_failed'),
  processing('processing'),
  processed('processed'),
  error('error'),
  ;

  const VideoStatus(this.key);

  /// The wire value used by the API and by the shared specification.
  final String key;

  /// Parse a wire value, or throw if it is not a known VideoStatus.
  static VideoStatus fromKey(String value) =>
      VideoStatus.values.firstWhere((item) => item.key == value);
}

/// Push and in-app notification types.
enum NotificationType {
  rerecord('rerecord'),
  followupDue('followup_due'),
  reportReady('report_ready'),
  uploadReceived('upload_received'),
  ;

  const NotificationType(this.key);

  /// The wire value used by the API and by the shared specification.
  final String key;

  /// Parse a wire value, or throw if it is not a known NotificationType.
  static NotificationType fromKey(String value) =>
      NotificationType.values.firstWhere((item) => item.key == value);
}

/// Outcome of a single QC dimension.
enum QcOutcome {
  pass('pass'),
  warn('warn'),
  fail('fail'),
  notApplicable('not_applicable'),
  ;

  const QcOutcome(this.key);

  /// The wire value used by the API and by the shared specification.
  final String key;

  /// Parse a wire value, or throw if it is not a known QcOutcome.
  static QcOutcome fromKey(String value) =>
      QcOutcome.values.firstWhere((item) => item.key == value);
}

/// Every automatic video QC dimension (build spec 2.9).
enum QcDimensionKey {
  orientation('orientation'),
  duration('duration'),
  integrity('integrity'),
  resolution('resolution'),
  frameRate('frame_rate'),
  childDetected('child_detected'),
  faceVisible('face_visible'),
  bodyVisible('body_visible'),
  handsVisible('hands_visible'),
  parentVisible('parent_visible'),
  lighting('lighting'),
  excessiveMovement('excessive_movement'),
  backgroundActivity('background_activity'),
  audioAvailable('audio_available'),
  backgroundNoise('background_noise'),
  multipleSpeakers('multiple_speakers'),
  ;

  const QcDimensionKey(this.key);

  /// The wire value used by the API and by the shared specification.
  final String key;

  /// Parse a wire value, or throw if it is not a known QcDimensionKey.
  static QcDimensionKey fromKey(String value) =>
      QcDimensionKey.values.firstWhere((item) => item.key == value);
}

/// The six communication domains, in canonical order (build spec 2.1).
enum DomainKey {
  requesting('requesting'),
  sharing('sharing'),
  rja('rja'),
  intentionality('intentionality'),
  imitation('imitation'),
  socialEngagement('social_engagement'),
  ;

  const DomainKey(this.key);

  /// The wire value used by the API and by the shared specification.
  final String key;

  /// Parse a wire value, or throw if it is not a known DomainKey.
  static DomainKey fromKey(String value) =>
      DomainKey.values.firstWhere((item) => item.key == value);
}

/// The five-activity video protocol (build spec 2.8).
///
/// [minDurationS] and [maxDurationS] are enforced by the camera screen; the
/// recording is rejected on device before upload if it falls outside them.
enum Activity {
  a1(
    key: 'a1',
    number: 1,
    titleKey: 'activity.a1.title',
    shortTitleKey: 'activity.a1.short_title',
    durationLabelKey: 'activity.a1.approx_duration_label',
    targetDurationS: 60,
    minDurationS: 40,
    maxDurationS: 120,
    instructionCount: 4,
    warningCount: 2,
    handsVisibleRequired: false,
    audioRequired: true,
  ),
  a2(
    key: 'a2',
    number: 2,
    titleKey: 'activity.a2.title',
    shortTitleKey: 'activity.a2.short_title',
    durationLabelKey: 'activity.a2.approx_duration_label',
    targetDurationS: 90,
    minDurationS: 60,
    maxDurationS: 180,
    instructionCount: 4,
    warningCount: 2,
    handsVisibleRequired: true,
    audioRequired: true,
  ),
  a3(
    key: 'a3',
    number: 3,
    titleKey: 'activity.a3.title',
    shortTitleKey: 'activity.a3.short_title',
    durationLabelKey: 'activity.a3.approx_duration_label',
    targetDurationS: 90,
    minDurationS: 60,
    maxDurationS: 180,
    instructionCount: 4,
    warningCount: 2,
    handsVisibleRequired: true,
    audioRequired: true,
  ),
  a4(
    key: 'a4',
    number: 4,
    titleKey: 'activity.a4.title',
    shortTitleKey: 'activity.a4.short_title',
    durationLabelKey: 'activity.a4.approx_duration_label',
    targetDurationS: 90,
    minDurationS: 60,
    maxDurationS: 180,
    instructionCount: 4,
    warningCount: 2,
    handsVisibleRequired: true,
    audioRequired: true,
  ),
  a5(
    key: 'a5',
    number: 5,
    titleKey: 'activity.a5.title',
    shortTitleKey: 'activity.a5.short_title',
    durationLabelKey: 'activity.a5.approx_duration_label',
    targetDurationS: 150,
    minDurationS: 120,
    maxDurationS: 240,
    instructionCount: 3,
    warningCount: 1,
    handsVisibleRequired: true,
    audioRequired: true,
  ),
  ;

  const Activity({
    required this.key,
    required this.number,
    required this.titleKey,
    required this.shortTitleKey,
    required this.durationLabelKey,
    required this.targetDurationS,
    required this.minDurationS,
    required this.maxDurationS,
    required this.instructionCount,
    required this.warningCount,
    required this.handsVisibleRequired,
    required this.audioRequired,
  });

  /// Wire value: the activity tag stored on every video.
  final String key;

  /// Position in the protocol, 1 to 5.
  final int number;

  /// Localisation key for the activity title.
  final String titleKey;

  /// Localisation key for the short title used on the checklist.
  final String shortTitleKey;

  /// Localisation key for the parent-facing approximate duration.
  final String durationLabelKey;

  /// Duration the on-screen timer counts toward, in seconds.
  final int targetDurationS;

  /// Shortest acceptable recording, in seconds. Enforced before upload.
  final int minDurationS;

  /// Longest acceptable recording, in seconds. Enforced before upload.
  final int maxDurationS;

  /// Number of localised instruction lines for this activity.
  final int instructionCount;

  /// Number of localised warning lines for this activity.
  final int warningCount;

  /// Whether the child's hands must be visible for this activity.
  final bool handsVisibleRequired;

  /// Whether a usable audio track is required for this activity.
  final bool audioRequired;

  /// Localisation keys for this activity's instruction lines, in order.
  List<String> get instructionKeys => List<String>.generate(
        instructionCount,
        (index) => 'activity.$key.parent_instructions.$index',
      );

  /// Localisation keys for this activity's warning lines, in order.
  List<String> get warningKeys => List<String>.generate(
        warningCount,
        (index) => 'activity.$key.parent_warnings.$index',
      );

  /// Parse a wire value, or throw if it is not a known activity.
  static Activity fromKey(String value) =>
      Activity.values.firstWhere((item) => item.key == value);
}

// --- recording specification (build spec 2.8) ------------------------------
//
// Enforced by the camera screen: the app locks orientation, requests the
// minimum height and target frame rate, and re-checks before upload.

const String recordingOrientation = 'landscape';
const int recordingMinHeightPx = 1080;
const int recordingTargetFps = 30;
const int recordingFpsTolerance = 5;

// --- capability flags (build spec 2.6) -------------------------------------

/// Motor and sensory safeguard flag keys, in canonical order.
const List<String> capabilityFlagKeys = ['pointing_possible', 'reaching_possible', 'upper_limb_restricted', 'vision_adequate', 'hearing_adequate', 'uses_aac'];

// --- QC dimensions the parent app can explain ------------------------------

/// Localisation key for a QC dimension's parent-facing hint.
const Map<String, String> qcParentHintKeys = <String, String>{
  'orientation': 'qc.video.orientation.parent_hint',
  'duration': 'qc.video.duration.parent_hint',
  'integrity': 'qc.video.integrity.parent_hint',
  'resolution': 'qc.video.resolution.parent_hint',
  'frame_rate': 'qc.video.frame_rate.parent_hint',
  'child_detected': 'qc.child.child_detected.parent_hint',
  'face_visible': 'qc.child.face_visible.parent_hint',
  'body_visible': 'qc.child.body_visible.parent_hint',
  'hands_visible': 'qc.child.hands_visible.parent_hint',
  'parent_visible': 'qc.child.parent_visible.parent_hint',
  'lighting': 'qc.environment.lighting.parent_hint',
  'excessive_movement': 'qc.environment.excessive_movement.parent_hint',
  'background_activity': 'qc.environment.background_activity.parent_hint',
  'audio_available': 'qc.audio.audio_available.parent_hint',
  'background_noise': 'qc.audio.background_noise.parent_hint',
  'multiple_speakers': 'qc.audio.multiple_speakers.parent_hint',
};

/// Whether a failing QC dimension blocks analysis and forces a re-record.
const Map<String, bool> qcDimensionIsBlocking = <String, bool>{
  'orientation': true,
  'duration': true,
  'integrity': true,
  'resolution': false,
  'frame_rate': false,
  'child_detected': true,
  'face_visible': true,
  'body_visible': true,
  'hands_visible': true,
  'parent_visible': false,
  'lighting': true,
  'excessive_movement': true,
  'background_activity': false,
  'audio_available': true,
  'background_noise': false,
  'multiple_speakers': false,
};
