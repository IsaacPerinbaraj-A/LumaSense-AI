/// A minimal tus 1.0.0 client.
///
/// Written directly rather than pulled from a package. The protocol is three
/// requests, and the available packages carry dependencies this app has no
/// business shipping to a family's phone.
///
/// Resumability is the whole reason tus is here. A 90 MB recording over a rural
/// mobile connection will be interrupted — by a call, a tunnel, a battery saver
/// killing the app. Restarting from zero each time would burn a family's data
/// allowance and, eventually, their willingness to take part in the study.
library;

import 'dart:convert';
import 'dart:io';
import 'dart:math' as math;

import 'package:http/http.dart' as http;

/// tus protocol version this client speaks.
const String tusVersion = '1.0.0';

/// Bytes sent per PATCH.
///
/// Small enough that an interrupted chunk loses little, large enough that the
/// per-request overhead does not dominate on a slow link.
const int chunkSizeBytes = 4 * 1024 * 1024;

/// How the upload ended.
enum UploadOutcome {
  /// Every byte was accepted.
  completed,

  /// The transfer stopped part-way and can be resumed later.
  interrupted,

  /// The server rejected the upload outright; resuming will not help.
  rejected,
}

/// The result of one upload attempt.
class UploadAttempt {
  /// Creates an attempt result.
  const UploadAttempt({
    required this.outcome,
    required this.uploadUrl,
    required this.bytesSent,
  });

  /// How the attempt ended.
  final UploadOutcome outcome;

  /// The upload URL, so a later attempt resumes rather than restarts.
  final String? uploadUrl;

  /// Total bytes the server has confirmed.
  final int bytesSent;
}

/// Uploads one file to a tus server, resumably.
class TusClient {
  /// Creates a client, optionally with an injected transport for tests.
  TusClient({http.Client? transport}) : _http = transport ?? http.Client();

  final http.Client _http;

  /// Create an upload and return its URL.
  ///
  /// Metadata is base64 per the tus spec. It carries the video id the server
  /// issued — never a participant name, which has no reason to travel in a
  /// header that proxies and logs will see.
  Future<String> create({
    required String endpoint,
    required int length,
    required Map<String, String> metadata,
    required String bearerToken,
  }) async {
    final String encoded = metadata.entries
        .map((MapEntry<String, String> entry) =>
            '${entry.key} ${base64OfUtf8(entry.value)}')
        .join(',');

    final http.Response response = await _http.post(
      Uri.parse(endpoint),
      headers: <String, String>{
        'Tus-Resumable': tusVersion,
        'Upload-Length': length.toString(),
        'Upload-Metadata': encoded,
        'Authorization': 'Bearer $bearerToken',
      },
    );

    if (response.statusCode != HttpStatus.created) {
      throw HttpException('tus create refused with ${response.statusCode}');
    }
    final String? location = response.headers['location'];
    if (location == null) {
      throw const HttpException('tus create returned no Location');
    }
    return _resolve(endpoint, location);
  }

  /// Ask the server how much it already holds.
  ///
  /// Always asked before resuming rather than trusting a local counter: the
  /// last chunk of a killed upload may or may not have landed, and guessing
  /// wrong corrupts the file in a way nobody notices until QC fails.
  Future<int> offset({required String uploadUrl, required String bearerToken}) async {
    final http.Response response = await _http.head(
      Uri.parse(uploadUrl),
      headers: <String, String>{
        'Tus-Resumable': tusVersion,
        'Authorization': 'Bearer $bearerToken',
      },
    );
    if (response.statusCode == HttpStatus.notFound ||
        response.statusCode == HttpStatus.gone) {
      throw const HttpException('tus upload expired');
    }
    return int.tryParse(response.headers['upload-offset'] ?? '') ?? 0;
  }

  /// Send the file from the server's current offset onward.
  Future<UploadAttempt> upload({
    required String uploadUrl,
    required File file,
    required String bearerToken,
    void Function(int sent, int total)? onProgress,
  }) async {
    final int total = await file.length();
    int sent;
    try {
      sent = await offset(uploadUrl: uploadUrl, bearerToken: bearerToken);
    } on HttpException {
      return const UploadAttempt(
        outcome: UploadOutcome.rejected,
        uploadUrl: null,
        bytesSent: 0,
      );
    }

    while (sent < total) {
      final int end = math.min(sent + chunkSizeBytes, total);
      final List<int> chunk = await _readRange(file, sent, end);

      late http.Response response;
      try {
        response = await _http.patch(
          Uri.parse(uploadUrl),
          headers: <String, String>{
            'Tus-Resumable': tusVersion,
            'Upload-Offset': sent.toString(),
            'Content-Type': 'application/offset+octet-stream',
            'Authorization': 'Bearer $bearerToken',
          },
          body: chunk,
        );
      } on IOException {
        // The connection dropped. Everything confirmed so far stands, and the
        // queue will come back to this.
        return UploadAttempt(
          outcome: UploadOutcome.interrupted,
          uploadUrl: uploadUrl,
          bytesSent: sent,
        );
      }

      if (response.statusCode == HttpStatus.conflict) {
        // Someone else advanced the offset, or a retried chunk already landed.
        // Re-read rather than assume.
        sent = await offset(uploadUrl: uploadUrl, bearerToken: bearerToken);
        continue;
      }
      if (response.statusCode != HttpStatus.noContent) {
        return UploadAttempt(
          outcome: UploadOutcome.rejected,
          uploadUrl: uploadUrl,
          bytesSent: sent,
        );
      }

      sent = int.tryParse(response.headers['upload-offset'] ?? '') ?? end;
      onProgress?.call(sent, total);
    }

    return UploadAttempt(
      outcome: UploadOutcome.completed,
      uploadUrl: uploadUrl,
      bytesSent: sent,
    );
  }

  Future<List<int>> _readRange(File file, int start, int end) async {
    final RandomAccessFile handle = await file.open();
    try {
      await handle.setPosition(start);
      return await handle.read(end - start);
    } finally {
      await handle.close();
    }
  }

  static String _resolve(String endpoint, String location) {
    final Uri base = Uri.parse(endpoint);
    return base.resolve(location).toString();
  }

  /// Release the underlying transport.
  void close() => _http.close();
}

/// Base64-encode a UTF-8 string, as tus metadata requires.
String base64OfUtf8(String value) => base64.encode(utf8.encode(value));
