/// What is waiting to reach the clinic.
///
/// Shown to a parent because an upload that silently sits for days is worse
/// than one they can watch waiting. The wording avoids blame: a stalled upload
/// is a connection problem, not something the family did wrong.
library;

import 'package:flutter/material.dart';

import '../config.dart';
import '../l10n/strings.dart';
import '../storage/upload_queue.dart';
import '../upload/uploader.dart';

/// Lists queued and completed uploads.
class UploadsScreen extends StatefulWidget {
  /// Creates the screen.
  const UploadsScreen({super.key});

  @override
  State<UploadsScreen> createState() => _UploadsScreenState();
}

class _UploadsScreenState extends State<UploadsScreen> {
  UploadQueue? _queue;
  Uploader? _uploader;
  List<QueuedUpload> _entries = <QueuedUpload>[];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _open();
  }

  @override
  void dispose() {
    _uploader?.close();
    super.dispose();
  }

  Future<void> _open() async {
    final UploadQueue queue = await UploadQueue.open();
    if (!mounted) {
      await queue.close();
      return;
    }
    setState(() {
      _queue = queue;
      _uploader = Uploader(queue: queue, tusEndpoint: tusEndpoint);
    });
    await _refresh();
  }

  Future<void> _refresh() async {
    final UploadQueue? queue = _queue;
    if (queue == null) {
      return;
    }
    final List<QueuedUpload> entries = await queue.all();
    if (mounted) {
      setState(() {
        _entries = entries;
        _loading = false;
      });
    }
  }

  Future<void> _drain() async {
    await _uploader?.drain();
    await _refresh();
  }

  @override
  Widget build(BuildContext context) {
    final Strings s = Strings(Localizations.localeOf(context));

    return Scaffold(
      appBar: AppBar(title: Text(s('upload.title'))),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : RefreshIndicator(
              onRefresh: _drain,
              child: _entries.isEmpty
                  ? ListView(
                      padding: const EdgeInsets.all(24),
                      children: <Widget>[
                        Text(s('upload.empty'), textAlign: TextAlign.center),
                      ],
                    )
                  : ListView(
                      padding: const EdgeInsets.all(16),
                      children: <Widget>[
                        Text(s('upload.keepOpen')),
                        const SizedBox(height: 4),
                        // Said plainly. A family on a metered plan deserves to
                        // know before 90 MB leaves their allowance.
                        Text(
                          s('upload.wifiHint'),
                          style: Theme.of(context).textTheme.bodyMedium,
                        ),
                        const SizedBox(height: 16),
                        ..._entries.map((QueuedUpload entry) => _EntryTile(entry: entry)),
                      ],
                    ),
            ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _drain,
        icon: const Icon(Icons.upload),
        label: Text(s('upload.retry')),
      ),
    );
  }
}

class _EntryTile extends StatelessWidget {
  const _EntryTile({required this.entry});

  final QueuedUpload entry;

  @override
  Widget build(BuildContext context) {
    final Strings s = Strings(Localizations.localeOf(context));
    final String statusKey = switch (entry.state) {
      QueueState.pending => 'upload.waiting',
      QueueState.uploading => 'upload.sending',
      QueueState.uploaded => 'upload.sent',
      QueueState.failed => 'upload.failed',
    };

    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Text('${entry.participantCode} · ${entry.activityKey.toUpperCase()}'),
            const SizedBox(height: 6),
            Text(
              s(statusKey),
              style: TextStyle(
                color: entry.state == QueueState.failed
                    ? Theme.of(context).colorScheme.error
                    : null,
              ),
            ),
            if (entry.state == QueueState.uploading) ...<Widget>[
              const SizedBox(height: 8),
              LinearProgressIndicator(value: entry.progress),
            ],
          ],
        ),
      ),
    );
  }
}
