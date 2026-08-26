/// The shapes this app exchanges with the API.
///
/// Deliberately a small subset. The parent app records and uploads; it never
/// sees a rating, a profile, a prognosis or another family's participant. Types
/// for those exist on the server and in the web client, and their absence here
/// is the point.
library;

/// A signed-in user.
class CurrentUser {
  /// Creates a user from the API's `/auth/me` response.
  const CurrentUser({
    required this.id,
    required this.email,
    required this.name,
    required this.role,
  });

  /// Builds a user from decoded JSON.
  factory CurrentUser.fromJson(Map<String, dynamic> json) => CurrentUser(
        id: json['id'] as String,
        email: json['email'] as String,
        name: json['name'] as String,
        role: json['role'] as String,
      );

  /// Server-side identifier.
  final String id;

  /// Sign-in address.
  final String email;

  /// Display name.
  final String name;

  /// Always `parent` for this app; checked rather than assumed.
  final String role;
}

/// A child this guardian may record for.
///
/// Carries the participant **code**, never a name: the name is encrypted on the
/// server and the app has no reason to hold one. A guardian knows which child is
/// theirs without the app telling them.
class LinkedParticipant {
  /// Creates a linked participant.
  const LinkedParticipant({
    required this.code,
    required this.hasOpenSession,
    required this.rerecordRequested,
  });

  /// Builds a linked participant from decoded JSON.
  factory LinkedParticipant.fromJson(Map<String, dynamic> json) => LinkedParticipant(
        code: json['participant_code'] as String,
        hasOpenSession: json['has_open_session'] as bool? ?? false,
        rerecordRequested: json['rerecord_requested'] as int? ?? 0,
      );

  /// The participant code, as it appears on paper records.
  final String code;

  /// Whether a recording session is already open for this child.
  final bool hasOpenSession;

  /// How many activities the clinic has asked to be recorded again.
  final int rerecordRequested;
}

/// Where to send one recording, and under what identity.
class UploadTicket {
  /// Creates an upload ticket.
  const UploadTicket({
    required this.videoId,
    required this.activityKey,
    required this.uploadEndpoint,
    required this.metadata,
  });

  /// Builds a ticket from decoded JSON.
  factory UploadTicket.fromJson(Map<String, dynamic> json) => UploadTicket(
        videoId: json['video_id'] as String,
        activityKey: json['activity'] as String,
        uploadEndpoint: json['upload_endpoint'] as String,
        metadata: (json['upload_metadata'] as Map<String, dynamic>).map(
          (String key, dynamic value) => MapEntry<String, String>(key, value.toString()),
        ),
      );

  /// Server-side identifier for the recording slot.
  final String videoId;

  /// Which activity, a1 to a5.
  final String activityKey;

  /// The tus endpoint to upload to.
  final String uploadEndpoint;

  /// Echoed back to the completion hook, so the server can find the row.
  final Map<String, String> metadata;
}
