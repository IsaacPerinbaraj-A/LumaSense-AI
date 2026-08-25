/// What a family is agreeing to, shown before the first recording.
///
/// This is a **display**, not a consent form. Consent is taken in person by
/// NIEPMD, on paper, with a clinician able to answer questions — an app tap is
/// not informed consent for recording a disabled child, and treating it as one
/// would be worse than not asking at all.
///
/// What this screen does is make sure a parent standing in their own home,
/// about to point a camera at their child, knows what happens to the recording.
/// The button says "I understand", not "I agree", and it grants nothing.
library;

import 'package:flutter/material.dart';

import '../l10n/strings.dart';

/// Shows the recording explanation and returns when acknowledged.
class ConsentScreen extends StatelessWidget {
  /// Creates the screen.
  const ConsentScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final Strings s = Strings(Localizations.localeOf(context));
    return Scaffold(
      appBar: AppBar(title: Text(s('consent.title'))),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(24),
          children: <Widget>[
            Text(s('consent.body'), style: Theme.of(context).textTheme.bodyLarge),
            const SizedBox(height: 20),
            Text(s('consent.questions'), style: Theme.of(context).textTheme.bodyMedium),
            const SizedBox(height: 32),
            FilledButton(
              onPressed: () => Navigator.of(context).pop(true),
              // "I understand", never "I agree": nothing here grants anything,
              // and a button that implied otherwise would misrepresent what
              // the family already signed.
              child: Text(s('consent.understood')),
            ),
          ],
        ),
      ),
    );
  }
}
