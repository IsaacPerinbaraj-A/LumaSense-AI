/// The home screen: choose a child, then start or continue a session.
library;

import 'dart:async';

import 'package:flutter/material.dart';

import '../api/client.dart';
import '../api/models.dart';
import '../l10n/strings.dart';
import '../push/push_service.dart';
import 'consent_screen.dart';
import 'session_screen.dart';
import 'uploads_screen.dart';

/// Lists the children this guardian may record for.
class HomeScreen extends StatefulWidget {
  /// Creates the screen.
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final ApiClient _api = ApiClient();
  Future<List<LinkedParticipant>>? _children;
  CurrentUser? _user;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _api.close();
    super.dispose();
  }

  void _load() {
    setState(() {
      _children = _api.linkedParticipants();
    });
    unawaited(_loadUser());
    unawaited(_registerForPush());
  }

  /// Register this device for reminders and re-record requests.
  ///
  /// Every failure is swallowed. A family who declines notifications, or whose
  /// phone has no Play Services, must still be able to record — push is a
  /// nudge toward something the app already shows.
  Future<void> _registerForPush() async {
    try {
      final String? token = await PushService().register();
      if (token != null) {
        await _api.registerDevice(token);
      }
    } on Exception {
      // Nothing to tell the parent: there is nothing they could do about it.
    }
  }

  /// Fetch the signed-in user, for the greeting.
  ///
  /// Failure is swallowed on purpose: the greeting is a courtesy, and the list
  /// below is what a parent opened the app to use.
  Future<void> _loadUser() async {
    try {
      final CurrentUser user = await _api.me();
      if (mounted) {
        setState(() => _user = user);
      }
    } on Exception {
      // Leave the greeting off.
    }
  }

  @override
  Widget build(BuildContext context) {
    final Strings s = Strings(Localizations.localeOf(context));
    return Scaffold(
      appBar: AppBar(
        title: Text(s('app.title')),
        actions: <Widget>[
          IconButton(
            icon: const Icon(Icons.cloud_upload_outlined),
            tooltip: s('home.uploads'),
            onPressed: () {
              Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (BuildContext context) => const UploadsScreen(),
                ),
              );
            },
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async => _load(),
        child: FutureBuilder<List<LinkedParticipant>>(
          future: _children,
          builder: (BuildContext context, AsyncSnapshot<List<LinkedParticipant>> snapshot) {
            if (snapshot.connectionState == ConnectionState.waiting) {
              return const Center(child: CircularProgressIndicator());
            }
            if (snapshot.hasError) {
              return _Message(text: s('common.errorBody'));
            }
            final List<LinkedParticipant> children = snapshot.data ?? <LinkedParticipant>[];
            if (children.isEmpty) {
              return _Message(text: s('home.noChildren'));
            }

            return ListView(
              padding: const EdgeInsets.all(16),
              children: <Widget>[
                if (_user != null)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: Text(
                      s('home.greeting', <String, Object?>{'name': _user!.name}),
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                  ),
                Text(s('home.chooseChild')),
                const SizedBox(height: 12),
                ...children.map((LinkedParticipant child) => _ChildCard(child: child)),
              ],
            );
          },
        ),
      ),
    );
  }
}

class _ChildCard extends StatelessWidget {
  const _ChildCard({required this.child});

  final LinkedParticipant child;

  @override
  Widget build(BuildContext context) {
    final Strings s = Strings(Localizations.localeOf(context));
    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: <Widget>[
            // The participant code, never a name: the app has no reason to hold
            // one, and a guardian knows which child is theirs.
            Text(child.code, style: Theme.of(context).textTheme.titleLarge),
            if (child.rerecordRequested > 0) ...<Widget>[
              const SizedBox(height: 6),
              Text(
                s('home.rerecordNeeded', <String, Object?>{'count': child.rerecordRequested}),
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ],
            const SizedBox(height: 12),
            FilledButton(
              onPressed: () async {
                // Shown before the first session for a child: a parent about to
                // point a camera at their child should know where the recording
                // goes, even though consent itself was taken on paper.
                if (!child.hasOpenSession) {
                  final bool? acknowledged = await Navigator.of(context).push<bool>(
                    MaterialPageRoute<bool>(
                      builder: (BuildContext context) => const ConsentScreen(),
                    ),
                  );
                  if (!(acknowledged ?? false) || !context.mounted) {
                    return;
                  }
                }
                if (!context.mounted) {
                  return;
                }
                await Navigator.of(context).push(
                  MaterialPageRoute<void>(
                    builder: (BuildContext context) => SessionScreen(participantCode: child.code),
                  ),
                );
              },
              child: Text(
                child.hasOpenSession ? s('home.continueSession') : s('home.startSession'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Message extends StatelessWidget {
  const _Message({required this.text});

  final String text;

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(24),
      children: <Widget>[Text(text, textAlign: TextAlign.center)],
    );
  }
}
