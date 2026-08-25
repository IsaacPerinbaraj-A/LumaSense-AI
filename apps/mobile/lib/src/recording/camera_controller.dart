/// Camera setup and enforcement.
///
/// The recording specification is fixed by the clinical protocol and comes from
/// `package:lumasense_shared`: landscape, at least 1080p, about 30 fps. This
/// file makes the camera obey it, and refuses to record when it cannot.
///
/// **Refusing is the point.** A portrait recording is not a slightly worse
/// recording — the pipeline's pose and gaze estimation is calibrated for
/// landscape framing, and a portrait video wastes a family's session. Better to
/// hold the shutter and say "turn the phone" than to accept something that
/// fails quality control an hour later.
library;

import 'dart:async';

import 'package:camera/camera.dart';
import 'package:flutter/services.dart';
import 'package:lumasense_shared/lumasense_shared.dart';

/// Why the camera will not record.
enum CameraBlock {
  /// The phone is upright; the protocol needs landscape.
  notLandscape,

  /// Permission was refused.
  permissionDenied,

  /// No camera on this device meets the protocol.
  unsupportedDevice,

  /// The camera failed to start.
  unavailable,
}

/// Thrown when the camera cannot be prepared.
class CameraSetupException implements Exception {
  /// Creates an exception carrying the reason.
  const CameraSetupException(this.block);

  /// Why recording is blocked.
  final CameraBlock block;

  @override
  String toString() => 'CameraSetupException($block)';
}

/// Prepares and holds the camera for one recording.
class RecordingCamera {
  /// Creates a wrapper around the platform camera.
  RecordingCamera();

  CameraController? _controller;

  /// The live controller, once [prepare] has succeeded.
  CameraController? get controller => _controller;

  /// Lock the app to landscape and start the back camera at protocol quality.
  ///
  /// Landscape is locked at the app level rather than merely requested: a phone
  /// with rotation lock on would otherwise sit in portrait with the preview
  /// sideways, and a parent has no way to know that is wrong.
  Future<void> prepare() async {
    await SystemChrome.setPreferredOrientations(<DeviceOrientation>[
      DeviceOrientation.landscapeLeft,
      DeviceOrientation.landscapeRight,
    ]);

    late List<CameraDescription> cameras;
    try {
      cameras = await availableCameras();
    } on CameraException {
      throw const CameraSetupException(CameraBlock.unavailable);
    }
    if (cameras.isEmpty) {
      throw const CameraSetupException(CameraBlock.unsupportedDevice);
    }

    // The back camera: the parent holds the phone and the child is in front of
    // it. The front camera would put the parent in frame instead.
    final CameraDescription camera = cameras.firstWhere(
      (CameraDescription candidate) => candidate.lensDirection == CameraLensDirection.back,
      orElse: () => cameras.first,
    );

    final CameraController controller = CameraController(
      camera,
      // veryHigh targets 1080p. `max` is deliberately avoided: on a flagship it
      // produces 4K, and a five-activity session at 4K is several gigabytes on
      // a family's data plan for no clinical gain.
      ResolutionPreset.veryHigh,
      // Audio is required by several activities in the protocol, so it is on
      // from the start rather than toggled per activity.
      enableAudio: true,
    );

    try {
      await controller.initialize();
      await controller.lockCaptureOrientation(DeviceOrientation.landscapeRight);
    } on CameraException catch (error) {
      await controller.dispose();
      throw CameraSetupException(
        error.code == 'CameraAccessDenied'
            ? CameraBlock.permissionDenied
            : CameraBlock.unavailable,
      );
    }

    _controller = controller;
  }

  /// Begin recording.
  Future<void> start() async {
    final CameraController? controller = _controller;
    if (controller == null || !controller.value.isInitialized) {
      throw const CameraSetupException(CameraBlock.unavailable);
    }
    await controller.startVideoRecording();
  }

  /// Stop recording and return the file.
  Future<XFile> stop() async {
    final CameraController? controller = _controller;
    if (controller == null) {
      throw const CameraSetupException(CameraBlock.unavailable);
    }
    return controller.stopVideoRecording();
  }

  /// Release the camera and restore free rotation.
  ///
  /// Restoring orientation matters: leaving the whole phone locked to landscape
  /// after the session would be a strange thing to do to someone's device.
  Future<void> dispose() async {
    await _controller?.dispose();
    _controller = null;
    await SystemChrome.setPreferredOrientations(DeviceOrientation.values);
  }
}

/// Whether a captured frame size satisfies the protocol.
///
/// Checked against the generated constants rather than literals here, so a
/// change to the recording specification reaches the app through codegen.
bool meetsRecordingSpec({required int widthPx, required int heightPx}) {
  final bool landscape = widthPx > heightPx;
  return landscape && heightPx >= recordingMinHeightPx;
}

/// Whether a measured frame rate is within the protocol's tolerance.
bool frameRateAcceptable(double fps) {
  return (fps - recordingTargetFps).abs() <= recordingFpsTolerance;
}
