/// The five-activity session.
///
/// Activities appear in the protocol's fixed order with what has been recorded
/// marked. A parent can stop after any one and come back — a session with a
/// child who has multiple disabilities is not something to be completed on
/// demand in one sitting, and an app that insisted would simply be abandoned.
library;

import 'package:flutter/material.dart';
import 'package:lumasense_shared/lumasense_shared.dart';

import '../l10n/clinical_strings.dart';
import '../l10n/strings.dart';
import 'record_screen.dart';

/// Lists the five activities for one child.
class SessionScreen extends StatefulWidget {
  /// Creates the screen for a participant.
  const SessionScreen({required this.participantCode, super.key});

  /// Which child this session belongs to.
  final String participantCode;

  @override
  State<SessionScreen> createState() => _SessionScreenState();
}

class _SessionScreenState extends State<SessionScreen> {
  final Set<String> _recorded = <String>{};
  ClinicalStrings? _clinical;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _loadCatalogue();
  }

  Future<void> _loadCatalogue() async {
    final ClinicalStrings loaded =
        await ClinicalStrings.load(Localizations.localeOf(context).languageCode);
    if (mounted) {
      setState(() => _clinical = loaded);
    }
  }

  @override
  Widget build(BuildContext context) {
    final Strings s = Strings(Localizations.localeOf(context));
    final ClinicalStrings? clinical = _clinical;
    final List<Activity> activities = Activity.values;

    return Scaffold(
      appBar: AppBar(title: Text(widget.participantCode)),
      body: clinical == null
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(16),
              children: <Widget>[
                Text(
                  s('session.progress', <String, Object?>{
                    'done': _recorded.length,
                    'total': activities.length,
                  }),
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const SizedBox(height: 6),
                LinearProgressIndicator(value: _recorded.length / activities.length),
                const SizedBox(height: 20),
                ...activities.map(
                  (Activity activity) => _ActivityCard(
                    activity: activity,
                    clinical: clinical,
                    done: _recorded.contains(activity.key),
                    onRecord: () => _record(activity),
                  ),
                ),
                const SizedBox(height: 8),
                Text(s('session.finishHint'), style: Theme.of(context).textTheme.bodyMedium),
              ],
            ),
    );
  }

  Future<void> _record(Activity activity) async {
    final bool? kept = await Navigator.of(context).push<bool>(
      MaterialPageRoute<bool>(
        builder: (BuildContext context) => RecordScreen(
          participantCode: widget.participantCode,
          activity: activity,
        ),
      ),
    );
    if ((kept ?? false) && mounted) {
      setState(() => _recorded.add(activity.key));
    }
  }
}

class _ActivityCard extends StatelessWidget {
  const _ActivityCard({
    required this.activity,
    required this.clinical,
    required this.done,
    required this.onRecord,
  });

  final Activity activity;
  final ClinicalStrings clinical;
  final bool done;
  final VoidCallback onRecord;

  @override
  Widget build(BuildContext context) {
    final Strings s = Strings(Localizations.localeOf(context));
    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            CircleAvatar(
              backgroundColor: done
                  ? Theme.of(context).colorScheme.primary
                  : Theme.of(context).colorScheme.surfaceContainerHighest,
              child: done
                  ? Icon(Icons.check, color: Theme.of(context).colorScheme.onPrimary)
                  : Text('${activity.number}'),
            ),
            const SizedBox(width: 16),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  // Titles come from the generated catalogue. Restating one here
                  // would give a parent different words from the clinic.
                  Text(clinical.title(activity),
                      style: Theme.of(context).textTheme.titleMedium),
                  const SizedBox(height: 2),
                  Text(
                    clinical.durationLabel(activity),
                    style: Theme.of(context).textTheme.bodyMedium,
                  ),
                  const SizedBox(height: 4),
                  Text(done ? s('session.activityDone') : s('session.activityPending')),
                  const SizedBox(height: 12),
                  FilledButton.tonal(
                    onPressed: onRecord,
                    child: Text(done ? s('session.rerecord') : s('session.record')),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
