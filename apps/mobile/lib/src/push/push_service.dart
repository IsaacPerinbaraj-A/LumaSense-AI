/// Push notifications.
///
/// **A push message carries no clinical content.** It says there is something
/// to look at and names nothing else — not a rating, not a diagnosis, not a
/// child's name. Notification text appears on a lock screen, in a notification
/// shade, and in whatever backup the phone makes; none of those is a place a
/// child's assessment belongs.
///
/// The server sends a message key and parameters. This app renders the text
/// from its own catalogue, so a family reads it in their own language whatever
/// language the clinic was working in.
library;

import 'package:firebase_messaging/firebase_messaging.dart';

/// What a push message asks the app to show.
class PushContent {
  /// Creates push content from a message key and its parameters.
  const PushContent({required this.messageKey, required this.participantCode});

  /// Builds content from an FCM data payload.
  ///
  /// Reads the `data` map rather than `notification`: a server-composed
  /// notification body would be pre-rendered text in one language, and would
  /// arrive on the lock screen without this app ever seeing it.
  factory PushContent.fromData(Map<String, dynamic> data) => PushContent(
        messageKey: data['message_key'] as String? ?? 'push.generic',
        participantCode: data['participant_code'] as String?,
      );

  /// Which message to render.
  final String messageKey;

  /// The participant code, if the message concerns one. Never a name.
  final String? participantCode;
}

/// Registers for push and surfaces incoming messages.
class PushService {
  /// Creates the service.
  PushService({FirebaseMessaging? messaging})
      : _messaging = messaging ?? FirebaseMessaging.instance;

  final FirebaseMessaging _messaging;

  /// Ask permission and return the device token, or null if refused.
  ///
  /// A refusal is not an error. Push is a convenience; every notification also
  /// exists in the app, and a family who declines must still be able to record.
  Future<String?> register() async {
    final NotificationSettings settings = await _messaging.requestPermission();
    if (settings.authorizationStatus == AuthorizationStatus.denied) {
      return null;
    }
    return _messaging.getToken();
  }

  /// Messages arriving while the app is open.
  Stream<PushContent> get onMessage => FirebaseMessaging.onMessage
      .map((RemoteMessage message) => PushContent.fromData(message.data));

  /// Messages that opened the app from a notification.
  Stream<PushContent> get onMessageOpened => FirebaseMessaging.onMessageOpenedApp
      .map((RemoteMessage message) => PushContent.fromData(message.data));
}
