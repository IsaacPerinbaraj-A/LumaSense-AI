/// The guard on "no analytics, ever".
///
/// This app runs on a family's phone and handles video of a disabled child. The
/// DPDP Act forbids behavioural monitoring of children, and a crash reporter
/// that uploads a stack trace containing a file path containing a participant
/// code is a disclosure whether or not anyone intended it.
///
/// Discipline is not enough for a rule that only breaks silently, so this test
/// reads the manifest and the source and fails if either grows a tracker.
library;

import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

/// Packages that must never appear in this app's dependencies.
///
/// Named individually rather than matched by keyword: a list of names is
/// reviewable, and someone adding one has to delete a line here and explain it.
const List<String> forbiddenPackages = <String>[
  'firebase_analytics',
  'firebase_crashlytics',
  'firebase_performance',
  'sentry',
  'sentry_flutter',
  'amplitude_flutter',
  'mixpanel_flutter',
  'segment',
  'posthog',
  'appsflyer',
  'facebook_app_events',
  'google_analytics',
  'flutter_umeng',
  'onesignal_flutter',
  'bugsnag',
  'datadog_flutter_plugin',
];

/// Identifiers that would carry a device or advertising identity off-device.
const List<String> forbiddenIdentifiers = <String>[
  'advertisingId',
  'AdvertisingId',
  'androidId',
  'idfa',
  'IDFA',
];

void main() {
  test('the manifest contains no analytics or crash-reporting package', () {
    final String pubspec = File('pubspec.yaml').readAsStringSync();
    for (final String package in forbiddenPackages) {
      expect(
        pubspec.contains(package),
        isFalse,
        reason: '$package is a tracker. This app must not carry one.',
      );
    }
  });

  test('no source file reads a device or advertising identifier', () {
    final Iterable<File> sources = Directory('lib')
        .listSync(recursive: true)
        .whereType<File>()
        .where((File file) => file.path.endsWith('.dart'));

    for (final File source in sources) {
      final String text = source.readAsStringSync();
      for (final String identifier in forbiddenIdentifiers) {
        expect(
          text.contains(identifier),
          isFalse,
          reason: '${source.path} reads $identifier, which identifies a device.',
        );
      }
    }
  });

  test('nothing writes a token outside secure storage', () {
    // A token in SharedPreferences is world-readable on a rooted device, and a
    // family phone is more likely to be rooted or shared than a clinic
    // workstation. secure_store.dart is the only place tokens belong.
    final Iterable<File> sources = Directory('lib')
        .listSync(recursive: true)
        .whereType<File>()
        .where((File file) => file.path.endsWith('.dart'));

    for (final File source in sources) {
      final String text = source.readAsStringSync();
      expect(
        text.contains('shared_preferences'),
        isFalse,
        reason: '${source.path} uses SharedPreferences. Tokens go in the keychain.',
      );
    }
  });
}
