/// The offline upload queue.
///
/// Persisted in SQLite, not held in memory. A 90 MB upload on a low-end phone
/// gets the app killed by the OS routinely — during a call, under memory
/// pressure, when the screen locks. An in-memory queue would lose the fact that
/// a recording was ever made, and the family would find out at the next clinic
/// visit.
///
/// The file stays on the device until the server confirms the upload. Deleting
/// it earlier to save space would mean a failed upload has destroyed the only
/// copy of a session that took a family an hour to record.
library;

import 'dart:io';

import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';
import 'package:sqflite/sqflite.dart';

/// Where one queued recording has got to.
enum QueueState {
  /// Recorded and waiting for a connection.
  pending,

  /// Currently being sent.
  uploading,

  /// The server has every byte.
  uploaded,

  /// The server refused it; a human needs to look.
  failed,
}

/// One recording waiting to reach the server.
class QueuedUpload {
  /// Creates a queued upload.
  const QueuedUpload({
    required this.id,
    required this.participantCode,
    required this.sessionId,
    required this.activityKey,
    required this.videoId,
    required this.filePath,
    required this.uploadUrl,
    required this.bytesSent,
    required this.totalBytes,
    required this.state,
    required this.attempts,
    required this.createdAt,
  });

  /// Builds an entry from a database row.
  factory QueuedUpload.fromRow(Map<String, Object?> row) => QueuedUpload(
        id: row['id']! as int,
        participantCode: row['participant_code']! as String,
        sessionId: row['session_id']! as String,
        activityKey: row['activity_key']! as String,
        videoId: row['video_id']! as String,
        filePath: row['file_path']! as String,
        uploadUrl: row['upload_url'] as String?,
        bytesSent: row['bytes_sent']! as int,
        totalBytes: row['total_bytes']! as int,
        state: QueueState.values.byName(row['state']! as String),
        attempts: row['attempts']! as int,
        createdAt: DateTime.parse(row['created_at']! as String),
      );

  /// Local row id.
  final int id;

  /// Which child the recording belongs to.
  final String participantCode;

  /// The recording session it is part of.
  final String sessionId;

  /// Which activity, a1 to a5.
  final String activityKey;

  /// The server-side video id reserved for it.
  final String videoId;

  /// Where the file sits on this device.
  final String filePath;

  /// The tus upload URL once created, so a retry resumes.
  final String? uploadUrl;

  /// Bytes the server has confirmed.
  final int bytesSent;

  /// Total size of the recording.
  final int totalBytes;

  /// Where this entry has got to.
  final QueueState state;

  /// How many attempts have been made.
  final int attempts;

  /// When the recording was made.
  final DateTime createdAt;

  /// Fraction uploaded, 0 to 1.
  double get progress => totalBytes == 0 ? 0 : bytesSent / totalBytes;
}

/// Reads and writes the persisted upload queue.
class UploadQueue {
  UploadQueue._(this._db);

  final Database _db;

  /// Open the queue, creating the table on first run.
  static Future<UploadQueue> open({String? overridePath}) async {
    final String path = overridePath ??
        p.join((await getApplicationDocumentsDirectory()).path, 'upload_queue.db');
    final Database db = await openDatabase(
      path,
      version: 1,
      onCreate: (Database db, int version) async {
        await db.execute('''
          CREATE TABLE uploads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            participant_code TEXT NOT NULL,
            session_id TEXT NOT NULL,
            activity_key TEXT NOT NULL,
            video_id TEXT NOT NULL,
            file_path TEXT NOT NULL,
            upload_url TEXT,
            bytes_sent INTEGER NOT NULL DEFAULT 0,
            total_bytes INTEGER NOT NULL,
            state TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
          )
        ''');
        // One row per activity per session: a second recording of the same
        // activity replaces the first rather than queueing both, or a family
        // who re-records after a bad take would upload twice.
        await db.execute(
          'CREATE UNIQUE INDEX uq_uploads_session_activity '
          'ON uploads (session_id, activity_key)',
        );
      },
    );
    return UploadQueue._(db);
  }

  /// Add a recording to the queue, replacing any earlier take of the activity.
  Future<int> enqueue({
    required String participantCode,
    required String sessionId,
    required String activityKey,
    required String videoId,
    required String filePath,
    required int totalBytes,
  }) async {
    return _db.insert(
      'uploads',
      <String, Object?>{
        'participant_code': participantCode,
        'session_id': sessionId,
        'activity_key': activityKey,
        'video_id': videoId,
        'file_path': filePath,
        'upload_url': null,
        'bytes_sent': 0,
        'total_bytes': totalBytes,
        'state': QueueState.pending.name,
        'attempts': 0,
        'created_at': DateTime.now().toUtc().toIso8601String(),
      },
      conflictAlgorithm: ConflictAlgorithm.replace,
    );
  }

  /// Everything not yet confirmed by the server, oldest first.
  ///
  /// Oldest first on purpose: a family recording a second session should not
  /// push the first one's recordings behind it.
  Future<List<QueuedUpload>> pending() async {
    final List<Map<String, Object?>> rows = await _db.query(
      'uploads',
      where: 'state IN (?, ?)',
      whereArgs: <Object?>[QueueState.pending.name, QueueState.uploading.name],
      orderBy: 'created_at ASC',
    );
    return rows.map(QueuedUpload.fromRow).toList();
  }

  /// Everything in the queue, for the uploads screen.
  Future<List<QueuedUpload>> all() async {
    final List<Map<String, Object?>> rows =
        await _db.query('uploads', orderBy: 'created_at DESC');
    return rows.map(QueuedUpload.fromRow).toList();
  }

  /// Record progress against one entry.
  Future<void> updateProgress({
    required int id,
    required String uploadUrl,
    required int bytesSent,
  }) async {
    await _db.update(
      'uploads',
      <String, Object?>{
        'upload_url': uploadUrl,
        'bytes_sent': bytesSent,
        'state': QueueState.uploading.name,
      },
      where: 'id = ?',
      whereArgs: <Object?>[id],
    );
  }

  /// Mark an entry finished and remove the local file.
  ///
  /// The file is deleted only here — once the server has confirmed every byte.
  /// Deleting earlier to reclaim space would risk destroying the only copy of a
  /// session a family spent an hour recording.
  Future<void> markUploaded(int id) async {
    final List<Map<String, Object?>> rows = await _db.query(
      'uploads',
      where: 'id = ?',
      whereArgs: <Object?>[id],
    );
    await _db.update(
      'uploads',
      <String, Object?>{'state': QueueState.uploaded.name},
      where: 'id = ?',
      whereArgs: <Object?>[id],
    );

    final Map<String, Object?>? row = rows.isEmpty ? null : rows.first;
    if (row == null) {
      return;
    }
    final File file = File(row['file_path']! as String);
    if (file.existsSync()) {
      await file.delete();
    }
  }

  /// Mark an entry as needing a human, after too many failures.
  Future<void> markFailed(int id) async {
    await _db.update(
      'uploads',
      <String, Object?>{'state': QueueState.failed.name},
      where: 'id = ?',
      whereArgs: <Object?>[id],
    );
  }

  /// Count one more attempt against an entry.
  Future<void> recordAttempt(int id) async {
    await _db.rawUpdate('UPDATE uploads SET attempts = attempts + 1 WHERE id = ?', <Object?>[id]);
  }

  /// Close the database.
  Future<void> close() => _db.close();
}
