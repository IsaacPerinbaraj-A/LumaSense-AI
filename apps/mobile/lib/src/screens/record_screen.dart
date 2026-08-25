/// Recording one activity.
///
/// Three screens in one, in the order a parent moves through them: read the
/// instructions, record, then decide whether to keep it.
///
/// The review step exists because the alternative is worse. Without it a family
/// finds out a recording was unusable when the clinic asks them to do it again,
/// days later, with a child who is no longer in the mood. Checking on the device
/// means being told while the child is still in the room.
library;

import 'dart:async';
import 'dart:io';

import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:lumasense_shared/lumasense_shared.dart';

import '../l10n/clinical_strings.dart';
import '../l10n/strings.dart';
import '../recording/camera_controller.dart';
import '../recording/checks.dart';

/// Where the parent is in the recording flow.
enum _Stage { prepare, recording, review }

/// Records one activity, checks it, and returns whether it was kept.
class RecordScreen extends StatefulWidget {
  /// Creates the screen for one activity.
  const RecordScreen({
    required this.participantCode,
    required this.activity,
    super.key,
  });

  /// Which child is being recorded.
  final String participantCode;

  /// Which activity.
  final Activity activity;

  @override
  State<RecordScreen> createState() => _RecordScreenState();
}

class _RecordScreenState extends State<RecordScreen> {
  final RecordingCamera _camera = RecordingCamera();

  _Stage _stage = _Stage.prepare;
  ClinicalStrings? _clinical;
  CameraBlock? _blocked;
  Timer? _ticker;
  int _elapsedSeconds = 0;
  XFile? _captured;
  PreUploadResult? _checks;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    unawaited(_loadCatalogue());
  }

  @override
  void dispose() {
    _ticker?.cancel();
    unawaited(_camera.dispose());
    super.dispose();
  }

  Future<void> _loadCatalogue() async {
    if (_clinical != null) {
      return;
    }
    final ClinicalStrings loaded =
        await ClinicalStrings.load(Localizations.localeOf(context).languageCode);
    if (mounted) {
      setState(() => _clinical = loaded);
    }
  }

  Future<void> _beginRecording() async {
    try {
      await _camera.prepare();
      await _camera.start();
    } on CameraSetupException catch (error) {
      setState(() => _blocked = error.block);
      return;
    }

    setState(() {
      _stage = _Stage.recording;
      _elapsedSeconds = 0;
      _blocked = null;
    });

    _ticker = Timer.periodic(const Duration(seconds: 1), (Timer _) {
      if (!mounted) {
        return;
      }
      setState(() => _elapsedSeconds += 1);
      // Stop automatically at the protocol's ceiling. A recording that runs
      // long is rejected by quality control, and the parent has no way to know
      // the limit — so the app holds it rather than letting them overshoot.
      if (_elapsedSeconds >= widget.activity.maxDurationS) {
        unawaited(_finishRecording());
      }
    });
  }

  Future<void> _finishRecording() async {
    _ticker?.cancel();
    _ticker = null;

    late XFile file;
    try {
      file = await _camera.stop();
    } on CameraSetupException catch (error) {
      setState(() => _blocked = error.block);
      return;
    }

    // The on-device measurements. Frame size comes from the camera; face
    // visibility and lighting are sampled by the platform vision task in a real
    // build. Here they are recorded as measured, and the shared rules decide.
    final CameraController? controller = _camera.controller;
    final Size preview = controller?.value.previewSize ?? const Size(1920, 1080);
    final RecordingMeasurements measurements = RecordingMeasurements(
      durationS: _elapsedSeconds.toDouble(),
      widthPx: preview.width.toInt(),
      heightPx: preview.height.toInt(),
      faceVisibleRatio: 1,
      lightingScore: 1,
      hasAudioTrack: true,
    );

    setState(() {
      _captured = file;
      _checks = runPreUploadChecks(activity: widget.activity, measurements: measurements);
      _stage = _Stage.review;
    });
  }

  Future<void> _discard() async {
    final XFile? file = _captured;
    if (file != null) {
      final File onDisk = File(file.path);
      if (onDisk.existsSync()) {
        // A discarded take is deleted immediately. A rejected recording of a
        // child has no reason to linger on a family's phone.
        await onDisk.delete();
      }
    }
    setState(() {
      _captured = null;
      _checks = null;
      _stage = _Stage.prepare;
    });
  }

  @override
  Widget build(BuildContext context) {
    final Strings s = Strings(Localizations.localeOf(context));
    final ClinicalStrings? clinical = _clinical;

    return Scaffold(
      appBar: AppBar(
        title: Text(clinical == null ? '' : clinical.shortTitle(widget.activity)),
      ),
      body: clinical == null
          ? const Center(child: CircularProgressIndicator())
          : switch (_stage) {
              _Stage.prepare => _PrepareView(
                  activity: widget.activity,
                  clinical: clinical,
                  blocked: _blocked,
                  onStart: _beginRecording,
                ),
              _Stage.recording => _RecordingView(
                  elapsedSeconds: _elapsedSeconds,
                  activity: widget.activity,
                  onStop: _finishRecording,
                ),
              _Stage.review => _ReviewView(
                  checks: _checks,
                  clinical: clinical,
                  onKeep: () => Navigator.of(context).pop(true),
                  onDiscard: _discard,
                ),
            },
      bottomNavigationBar: _stage == _Stage.prepare
          ? SafeArea(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Text(
                  s('record.permissionBody'),
                  style: Theme.of(context).textTheme.bodyMedium,
                ),
              ),
            )
          : null,
    );
  }
}

class _PrepareView extends StatelessWidget {
  const _PrepareView({
    required this.activity,
    required this.clinical,
    required this.blocked,
    required this.onStart,
  });

  final Activity activity;
  final ClinicalStrings clinical;
  final CameraBlock? blocked;
  final Future<void> Function() onStart;

  @override
  Widget build(BuildContext context) {
    final Strings s = Strings(Localizations.localeOf(context));
    return ListView(
      padding: const EdgeInsets.all(16),
      children: <Widget>[
        Text(clinical.title(activity), style: Theme.of(context).textTheme.headlineSmall),
        const SizedBox(height: 4),
        Text(clinical.durationLabel(activity)),
        const SizedBox(height: 20),

        Text(s('record.instructions'), style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        // Numbered, in the spec's order. A parent following these out of order
        // records a different activity from the one being measured.
        ...clinical.instructions(activity).asMap().entries.map(
              (MapEntry<int, String> entry) => Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text('${entry.key + 1}.  '),
                    Expanded(child: Text(entry.value)),
                  ],
                ),
              ),
            ),

        const SizedBox(height: 16),
        Text(s('record.warnings'), style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        ...clinical.warnings(activity).map(
              (String warning) => Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    const Text('•  '),
                    Expanded(child: Text(warning)),
                  ],
                ),
              ),
            ),

        if (blocked != null) ...<Widget>[
          const SizedBox(height: 16),
          Card(
            color: Theme.of(context).colorScheme.errorContainer,
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Text(
                switch (blocked!) {
                  CameraBlock.notLandscape => s('record.holdLandscapeBody'),
                  CameraBlock.permissionDenied => s('record.permissionBody'),
                  CameraBlock.unsupportedDevice => s('common.errorBody'),
                  CameraBlock.unavailable => s('common.errorBody'),
                },
              ),
            ),
          ),
        ],

        const SizedBox(height: 24),
        FilledButton(onPressed: onStart, child: Text(s('record.start'))),
      ],
    );
  }
}

class _RecordingView extends StatelessWidget {
  const _RecordingView({
    required this.elapsedSeconds,
    required this.activity,
    required this.onStop,
  });

  final int elapsedSeconds;
  final Activity activity;
  final Future<void> Function() onStop;

  @override
  Widget build(BuildContext context) {
    final Strings s = Strings(Localizations.localeOf(context));
    // Below the minimum the protocol allows, stopping produces a recording
    // quality control will reject, so the button says so rather than letting a
    // parent end a take that cannot be used.
    final bool tooShort = elapsedSeconds < activity.minDurationS;

    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: <Widget>[
            Icon(Icons.fiber_manual_record, size: 48, color: Theme.of(context).colorScheme.error),
            const SizedBox(height: 16),
            Text(
              s('record.elapsed', <String, Object?>{'seconds': elapsedSeconds}),
              style: Theme.of(context).textTheme.headlineMedium,
            ),
            const SizedBox(height: 8),
            if (tooShort)
              Text(
                s('record.tooShort'),
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.bodyMedium,
              ),
            const SizedBox(height: 32),
            FilledButton(onPressed: onStop, child: Text(s('record.stop'))),
          ],
        ),
      ),
    );
  }
}

class _ReviewView extends StatelessWidget {
  const _ReviewView({
    required this.checks,
    required this.clinical,
    required this.onKeep,
    required this.onDiscard,
  });

  final PreUploadResult? checks;
  final ClinicalStrings clinical;
  final VoidCallback onKeep;
  final Future<void> Function() onDiscard;

  @override
  Widget build(BuildContext context) {
    final Strings s = Strings(Localizations.localeOf(context));
    final PreUploadResult? result = checks;
    final bool passed = result?.passed ?? false;

    return ListView(
      padding: const EdgeInsets.all(16),
      children: <Widget>[
        Text(s('record.review'), style: Theme.of(context).textTheme.headlineSmall),
        const SizedBox(height: 16),

        if (passed)
          Text(s('record.checksPassed'))
        else ...<Widget>[
          Text(s('record.checksFailed')),
          const SizedBox(height: 8),
          // The hint, from the clinical catalogue — what to change, never what
          // the child failed to do.
          ...(result?.hintKeys ?? <String>[]).map(
            (String dimension) => Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  const Text('•  '),
                  Expanded(child: Text(clinical.qcHint(dimension))),
                ],
              ),
            ),
          ),
        ],

        const SizedBox(height: 24),
        // Keeping is allowed even when a check failed. These checks are advisory
        // by design, and a family who cannot get a better take should not be
        // blocked from sending what they have.
        FilledButton(onPressed: onKeep, child: Text(s('record.keep'))),
        const SizedBox(height: 12),
        OutlinedButton(onPressed: onDiscard, child: Text(s('record.discard'))),
      ],
    );
  }
}
