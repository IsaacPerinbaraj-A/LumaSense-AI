/// The recording rules, the localisation catalogues and the retry policy.
///
/// Everything here runs without a device, an emulator or a network, so it can
/// be checked in CI on the same machine that builds the web app.
library;

import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lumasense_parent/src/l10n/strings.dart';
import 'package:lumasense_parent/src/recording/camera_controller.dart';
import 'package:lumasense_parent/src/recording/checks.dart';
import 'package:lumasense_parent/src/upload/tus_client.dart';
import 'package:lumasense_parent/src/upload/uploader.dart';
import 'package:lumasense_shared/lumasense_shared.dart';

RecordingMeasurements _good({
  double durationS = 90,
  int widthPx = 1920,
  int heightPx = 1080,
  double faceVisibleRatio = 0.9,
  double lightingScore = 0.8,
  bool hasAudioTrack = true,
}) {
  return RecordingMeasurements(
    durationS: durationS,
    widthPx: widthPx,
    heightPx: heightPx,
    faceVisibleRatio: faceVisibleRatio,
    lightingScore: lightingScore,
    hasAudioTrack: hasAudioTrack,
  );
}

void main() {
  group('pre-upload checks', () {
    test('a good recording passes', () {
      final PreUploadResult result = runPreUploadChecks(
        activity: Activity.a2,
        measurements: _good(),
      );
      expect(result.passed, isTrue);
      expect(result.issues, isEmpty);
    });

    test('a portrait recording is refused', () {
      // The pipeline's pose and gaze estimation is calibrated for landscape.
      // A portrait video is not slightly worse; it wastes the session.
      final PreUploadResult result = runPreUploadChecks(
        activity: Activity.a2,
        measurements: _good(widthPx: 1080, heightPx: 1920),
      );
      expect(result.issues, contains(PreUploadIssue.orientation));
    });

    test('a recording shorter than the activity allows is refused', () {
      final PreUploadResult result = runPreUploadChecks(
        activity: Activity.a2,
        measurements: _good(durationS: 10),
      );
      expect(result.issues, contains(PreUploadIssue.tooShort));
    });

    test('a low-resolution recording is refused', () {
      final PreUploadResult result = runPreUploadChecks(
        activity: Activity.a2,
        measurements: _good(widthPx: 1280, heightPx: 720),
      );
      expect(result.issues, contains(PreUploadIssue.resolution));
    });

    test('every issue names a quality-control dimension a parent can act on', () {
      // An issue with no hint tells a family nothing they can do differently,
      // which defeats the point of checking on the device at all.
      final PreUploadResult result = runPreUploadChecks(
        activity: Activity.a2,
        measurements: _good(widthPx: 1080, heightPx: 1920, durationS: 5),
      );
      expect(result.hintKeys, isNotEmpty);
      for (final String key in result.hintKeys) {
        expect(qcParentHintKeys.containsKey(key), isTrue, reason: 'no parent hint for $key');
      }
    });
  });

  group('camera specification', () {
    test('accepts landscape at the protocol minimum', () {
      expect(meetsRecordingSpec(widthPx: 1920, heightPx: 1080), isTrue);
    });

    test('rejects portrait however large', () {
      expect(meetsRecordingSpec(widthPx: 1080, heightPx: 1920), isFalse);
    });

    test('rejects landscape below the protocol minimum', () {
      expect(meetsRecordingSpec(widthPx: 1280, heightPx: 720), isFalse);
    });

    test('accepts a frame rate inside the tolerance and rejects one outside', () {
      expect(frameRateAcceptable(recordingTargetFps.toDouble()), isTrue);
      expect(frameRateAcceptable(recordingTargetFps + recordingFpsTolerance - 1), isTrue);
      expect(frameRateAcceptable(recordingTargetFps + recordingFpsTolerance + 5), isFalse);
    });
  });

  group('upload retry', () {
    test('backoff grows and then stops growing', () {
      expect(Uploader.backoffFor(0) < Uploader.backoffFor(3), isTrue);
      expect(Uploader.backoffFor(20), equals(maxBackoff));
    });

    test('tus metadata is base64 of the value, per the protocol', () {
      // `dmlkZW8tMQ==` is base64 of `video-1`. A raw value here is silently
      // accepted by some servers and rejected by others.
      expect(base64OfUtf8('video-1'), equals('dmlkZW8tMQ=='));
    });
  });

  group('localisation', () {
    test('both catalogues carry the same keys', () {
      // A missing Tamil key would render an English string mid-sentence to a
      // family reading in Tamil.
      expect(Strings.tamilKeys.toSet(), equals(Strings.englishKeys.toSet()));
    });

    test('no interface string is empty', () {
      for (final String locale in appLocales) {
        final Strings strings = Strings(Locale(locale));
        for (final String key in Strings.englishKeys) {
          expect(strings(key).trim(), isNotEmpty, reason: '$locale/$key is blank');
        }
      }
    });

    test('a placeholder is substituted rather than left on screen', () {
      final Strings strings = Strings(const Locale('en'));
      final String greeting = strings('home.greeting', <String, Object?>{'name': 'Meena'});
      expect(greeting, contains('Meena'));
      expect(greeting, isNot(contains('{name}')));
    });

    test('an unknown key returns the key, not a blank', () {
      // A visible `home.missing` gets reported and fixed; a blank space does not.
      final Strings strings = Strings(const Locale('en'));
      expect(strings('home.missing'), equals('home.missing'));
    });
  });
}
