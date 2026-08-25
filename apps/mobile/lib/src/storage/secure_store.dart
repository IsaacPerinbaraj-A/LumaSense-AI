/// Token storage.
///
/// The platform keychain, never SharedPreferences. A parent's phone is more
/// likely to be shared within a family, lost, or rooted than a clinic
/// workstation, and a bearer token in world-readable preferences is a standing
/// invitation on any of those.
library;

import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Reads and writes the guardian's session tokens.
class SecureStore {
  /// Creates a store over the platform keychain.
  const SecureStore();

  static const FlutterSecureStorage _storage = FlutterSecureStorage(
    aOptions: AndroidOptions(encryptedSharedPreferences: true),
    iOptions: IOSOptions(accessibility: KeychainAccessibility.first_unlock_this_device),
  );

  static const String _accessKey = 'lumasense.access_token';
  static const String _refreshKey = 'lumasense.refresh_token';

  /// Store a freshly issued token pair.
  Future<void> writeTokens({
    required String accessToken,
    required String refreshToken,
  }) async {
    await _storage.write(key: _accessKey, value: accessToken);
    await _storage.write(key: _refreshKey, value: refreshToken);
  }

  /// Read the access token, or null when signed out.
  Future<String?> readAccessToken() => _storage.read(key: _accessKey);

  /// Read the refresh token, or null when signed out.
  Future<String?> readRefreshToken() => _storage.read(key: _refreshKey);

  /// Forget both tokens.
  ///
  /// Deletes rather than overwrites: a cleared-but-present key is still a key,
  /// and this runs when a guardian signs out of a device they may be handing on.
  Future<void> clear() async {
    await _storage.delete(key: _accessKey);
    await _storage.delete(key: _refreshKey);
  }
}
