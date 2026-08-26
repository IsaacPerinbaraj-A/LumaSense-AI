/// Drains the upload queue.
///
/// Waits for a usable connection rather than retrying blindly: a family on a
/// metered plan should not have their data spent on attempts that cannot
/// succeed, and a phone with no signal retrying every few seconds flattens its
/// battery for nothing.
///
/// Backoff is exponential with a ceiling. A recording that has failed a handful
/// of times is not going to succeed on the next attempt, and at that point the
/// right answer is to tell someone rather than keep trying.
library;

import 'dart:async';
import 'dart:io';

import 'package:connectivity_plus/connectivity_plus.dart';

import '../storage/secure_store.dart';
import '../storage/upload_queue.dart';
import 'tus_client.dart';

/// Attempts before an entry is handed to a human.
const int maxUploadAttempts = 6;

/// Longest wait between attempts.
const Duration maxBackoff = Duration(minutes: 15);

/// Sends queued recordings when a connection allows.
class Uploader {
  /// Creates an uploader over a queue.
  Uploader({
    required UploadQueue queue,
    required String tusEndpoint,
    TusClient? client,
    SecureStore store = const SecureStore(),
    Connectivity? connectivity,
  })  : _queue = queue,
        _tusEndpoint = tusEndpoint,
        _client = client ?? TusClient(),
        _store = store,
        _connectivity = connectivity ?? Connectivity();

  final UploadQueue _queue;
  final String _tusEndpoint;
  final TusClient _client;
  final SecureStore _store;
  final Connectivity _connectivity;

  bool _running = false;

  /// Whether a drain is currently in progress.
  bool get isRunning => _running;

  /// Try to send everything outstanding, once.
  ///
  /// Safe to call repeatedly; overlapping calls are ignored rather than
  /// queued, so a screen that refreshes cannot start a second uploader.
  Future<void> drain() async {
    if (_running) {
      return;
    }
    _running = true;
    try {
      if (!await _hasConnection()) {
        return;
      }
      final String? token = await _store.readAccessToken();
      if (token == null) {
        return;
      }

      for (final QueuedUpload entry in await _queue.pending()) {
        await _send(entry, token);
      }
    } finally {
      _running = false;
    }
  }

  Future<void> _send(QueuedUpload entry, String token) async {
    final File file = File(entry.filePath);
    if (!file.existsSync()) {
      // The file is gone but the row says it was never uploaded. Nothing can be
      // recovered, and pretending otherwise would leave it retrying forever.
      await _queue.markFailed(entry.id);
      return;
    }

    await _queue.recordAttempt(entry.id);

    try {
      final String uploadUrl = entry.uploadUrl ??
          await _client.create(
            endpoint: _tusEndpoint,
            length: entry.totalBytes,
            metadata: <String, String>{'video_id': entry.videoId},
            bearerToken: token,
          );

      final UploadAttempt attempt = await _client.upload(
        uploadUrl: uploadUrl,
        file: file,
        bearerToken: token,
        onProgress: (int sent, int total) {
          unawaited(_queue.updateProgress(id: entry.id, uploadUrl: uploadUrl, bytesSent: sent));
        },
      );

      switch (attempt.outcome) {
        case UploadOutcome.completed:
          await _queue.markUploaded(entry.id);
        case UploadOutcome.interrupted:
          await _queue.updateProgress(
            id: entry.id,
            uploadUrl: uploadUrl,
            bytesSent: attempt.bytesSent,
          );
        case UploadOutcome.rejected:
          await _failOrRetry(entry);
      }
    } on IOException {
      // A dropped connection is expected, not exceptional. The entry keeps its
      // progress and the next drain resumes from the server's offset.
    } on HttpException {
      await _failOrRetry(entry);
    }
  }

  Future<void> _failOrRetry(QueuedUpload entry) async {
    if (entry.attempts + 1 >= maxUploadAttempts) {
      await _queue.markFailed(entry.id);
    }
  }

  Future<bool> _hasConnection() async {
    final List<ConnectivityResult> results = await _connectivity.checkConnectivity();
    return results.any((ConnectivityResult result) => result != ConnectivityResult.none);
  }

  /// How long to wait before the next attempt.
  ///
  /// Exposed so the retry policy is testable without waiting for real time to
  /// pass, which is the only way a backoff bug is ever caught.
  static Duration backoffFor(int attempts) {
    final int seconds = 5 * (1 << attempts.clamp(0, 8));
    final Duration candidate = Duration(seconds: seconds);
    return candidate > maxBackoff ? maxBackoff : candidate;
  }

  /// Release the transport.
  void close() => _client.close();
}
