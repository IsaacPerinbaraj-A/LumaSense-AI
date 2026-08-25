/// The clinical message catalogue.
///
/// Loaded from `package:lumasense_shared`'s bundled assets, which the codegen
/// writes from `packages/shared/spec`. Activity titles, instructions, warnings
/// and quality-control hints all come from here.
///
/// **Nothing in this app restates a clinical string.** A parent reading an
/// instruction while a child is in front of the camera must be reading the same
/// reviewed words the clinic sees — a paraphrase in app code changes what the
/// recording captures, and nobody would notice until the video was analysed.
library;

import 'dart:convert';

import 'package:flutter/services.dart' show rootBundle;
import 'package:lumasense_shared/lumasense_shared.dart';

/// Reads clinical strings for one locale.
class ClinicalStrings {
  ClinicalStrings._(this._messages, this._fallback);

  final Map<String, String> _messages;
  final Map<String, String> _fallback;

  /// Load the catalogue for a language, with English as the fallback.
  ///
  /// The fallback is loaded too, so a key added to the spec but not yet
  /// translated renders in English rather than as a raw key in front of a
  /// family. Coverage is enforced by the codegen, so this is a safety net
  /// rather than an expectation.
  static Future<ClinicalStrings> load(String languageCode) async {
    final Map<String, String> english = await _read('en');
    if (languageCode == 'en') {
      return ClinicalStrings._(english, english);
    }
    final String code = supportedLocales.contains(languageCode) ? languageCode : 'en';
    return ClinicalStrings._(await _read(code), english);
  }

  static Future<Map<String, String>> _read(String languageCode) async {
    final String raw = await rootBundle.loadString(
      'packages/lumasense_shared/assets/i18n/$languageCode.json',
    );
    final Map<String, dynamic> decoded = jsonDecode(raw) as Map<String, dynamic>;
    return decoded.map(
      (String key, dynamic value) => MapEntry<String, String>(key, value.toString()),
    );
  }

  /// Look up a message key.
  ///
  /// Returns the key itself when nothing matches: a visible `activity.a1.title`
  /// on screen gets reported and fixed, where an empty string looks like a
  /// deliberately blank heading.
  String operator [](String key) => _messages[key] ?? _fallback[key] ?? key;

  /// The title of one activity.
  String title(Activity activity) => this[activity.titleKey];

  /// The short title, for a list row.
  String shortTitle(Activity activity) => this[activity.shortTitleKey];

  /// Roughly how long the activity should take, as a phrase.
  String durationLabel(Activity activity) => this[activity.durationLabelKey];

  /// The numbered instructions for an activity, in order.
  ///
  /// Built from the count the spec declares rather than by probing until a key
  /// is missing: a silently truncated instruction list would leave a parent
  /// doing four fifths of an activity.
  List<String> instructions(Activity activity) => List<String>.generate(
        activity.instructionCount,
        (int index) => this['activity.${activity.key}.parent_instructions.$index'],
      );

  /// The warnings for an activity — what to avoid while recording.
  List<String> warnings(Activity activity) => List<String>.generate(
        activity.warningCount,
        (int index) => this['activity.${activity.key}.parent_warnings.$index'],
      );

  /// The plain-language hint for one quality-control dimension.
  ///
  /// This is what a parent is told when a recording needs doing again, so it
  /// comes from the reviewed catalogue and never from app code.
  String qcHint(String dimensionKey) {
    final String? key = qcParentHintKeys[dimensionKey];
    return key == null ? '' : this[key];
  }
}
