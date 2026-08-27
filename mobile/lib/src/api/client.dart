/// The API client.
///
/// Two things this file is careful about.
///
/// **Tokens never touch ordinary storage.** They live in the platform keychain
/// through `flutter_secure_storage`, because a family's phone is more likely to
/// be shared, lost or rooted than a clinic workstation.
///
/// **Errors never carry the response body upward.** A failed request on this
/// app could contain a participant code or a guardian's address, and an error
/// string is the most likely thing to end up in a log, a screenshot or a
/// support message.
library;

import 'dart:convert';

import 'package:http/http.dart' as http;

import '../config.dart';
import '../storage/secure_store.dart';
import 'models.dart';

/// A request the API refused.
class ApiException implements Exception {
  /// Creates an API exception from a status code and a machine-readable code.
  const ApiException(this.statusCode, this.detail);

  /// HTTP status.
  final int statusCode;

  /// The API's stable machine code, never a sentence and never a payload.
  final String detail;

  /// Whether the caller should sign in again.
  bool get isAuthFailure => statusCode == 401;

  @override
  String toString() => 'ApiException($statusCode, $detail)';
}

/// Talks to the LumaSense API on behalf of a guardian.
class ApiClient {
  /// Creates a client, optionally with an injected transport for tests.
  ApiClient({http.Client? transport, SecureStore? store})
      : _http = transport ?? http.Client(),
        _store = store ?? const SecureStore();

  final http.Client _http;
  final SecureStore _store;

  /// Exchange credentials for tokens, and store them.
  ///
  /// There is no sign-up counterpart. Guardian accounts are provisioned by
  /// NIEPMD staff after consent is taken in person, and an app that offered to
  /// create one would be inviting an unconsented enrolment.
  Future<void> signIn({required String email, required String password}) async {
    final http.Response response = await _http.post(
      Uri.parse('$apiBaseUrl/auth/login'),
      headers: <String, String>{'Content-Type': 'application/json'},
      body: jsonEncode(<String, String>{'email': email, 'password': password}),
    );
    final Map<String, dynamic> body = _decode(response);
    await _store.writeTokens(
      accessToken: body['access_token'] as String,
      refreshToken: body['refresh_token'] as String,
    );
  }

  /// Forget the stored tokens.
  Future<void> signOut() => _store.clear();

  /// Whether a token is held. Not whether it is still valid.
  Future<bool> get hasSession async => (await _store.readAccessToken()) != null;

  /// Read the signed-in user.
  Future<CurrentUser> me() async {
    final Map<String, dynamic> body = _decode(await _get('/auth/me'));
    return CurrentUser.fromJson(body);
  }

  /// List the children this guardian may record for.
  ///
  /// `/me/children`, not `/participants`. The staff route is guarded by the
  /// clinical roles, so a parent calling it received a 403 and this app's home
  /// screen never loaded. This route answers for the signed-in guardian only,
  /// which is also what makes "my children" unambiguous.
  Future<List<LinkedParticipant>> linkedParticipants() async {
    final List<dynamic> items = _decodeList(await _get('/me/children'));
    return items
        .map((dynamic item) => LinkedParticipant.fromJson(item as Map<String, dynamic>))
        .toList();
  }

  /// Open a recording session for one child.
  Future<String> createSession({
    required String participantCode,
    required String timepoint,
  }) async {
    final Map<String, dynamic> body = _decode(
      await _post('/participants/$participantCode/sessions', <String, dynamic>{
        'timepoint': timepoint,
        'uploaded_via': 'mobile',
      }),
    );
    return body['id'] as String;
  }

  /// Reserve a slot for one activity recording.
  ///
  /// Called before any bytes move, so a completed upload always has somewhere
  /// to land and an abandoned one leaves a visible row rather than a gap.
  Future<UploadTicket> createUpload({
    required String sessionId,
    required String activityKey,
  }) async {
    final Map<String, dynamic> body = _decode(
      await _post('/sessions/$sessionId/uploads?activity=$activityKey', <String, dynamic>{}),
    );
    return UploadTicket.fromJson(body);
  }

  /// Register this device for push notifications.
  ///
  /// Failure is swallowed by the caller: a family who cannot receive a reminder
  /// must still be able to record.
  Future<void> registerDevice(String token) async {
    await _post('/notifications/device', <String, dynamic>{'token': token});
  }

  Future<http.Response> _get(String path) async => _http.get(
        Uri.parse('$apiBaseUrl$path'),
        headers: await _headers(),
      );

  Future<http.Response> _post(String path, Map<String, dynamic> body) async => _http.post(
        Uri.parse('$apiBaseUrl$path'),
        headers: await _headers(),
        body: jsonEncode(body),
      );

  Future<Map<String, String>> _headers() async {
    final String? token = await _store.readAccessToken();
    return <String, String>{
      'Content-Type': 'application/json',
      if (token != null) 'Authorization': 'Bearer $token',
    };
  }

  /// Decode a response, or throw with the machine code only.
  Map<String, dynamic> _decode(http.Response response) {
    if (response.statusCode >= 400) {
      String detail = 'request_failed';
      try {
        final dynamic parsed = jsonDecode(response.body);
        if (parsed is Map<String, dynamic> && parsed['detail'] is String) {
          detail = parsed['detail'] as String;
        }
      } on FormatException {
        // A body that is not JSON tells the user nothing useful and may carry
        // more than it should. The status code is enough.
      }
      throw ApiException(response.statusCode, detail);
    }
    if (response.body.isEmpty) {
      return <String, dynamic>{};
    }
    return jsonDecode(response.body) as Map<String, dynamic>;
  }

  /// Decode a response whose body is a JSON array.
  ///
  /// `/me/children` answers with a bare array rather than a paginated envelope.
  /// A failure still answers with an object, so the error path stays [_decode]'s
  /// — there is one place in this file that reads a machine code out of a
  /// response, and it stays that way.
  List<dynamic> _decodeList(http.Response response) {
    if (response.statusCode >= 400) {
      _decode(response); // always throws
    }
    if (response.body.isEmpty) {
      return <dynamic>[];
    }
    return jsonDecode(response.body) as List<dynamic>;
  }

  /// Release the underlying transport.
  void close() => _http.close();
}
