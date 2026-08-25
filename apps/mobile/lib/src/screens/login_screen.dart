/// Sign in.
///
/// There is no sign-up, and the screen says so rather than leaving a parent
/// hunting for a link that does not exist. Guardian accounts are provisioned by
/// NIEPMD after consent is taken in person; an app that could create one would
/// be inviting an unconsented enrolment.
library;

import 'package:flutter/material.dart';

import '../api/client.dart';
import '../l10n/strings.dart';
import 'home_screen.dart';

/// The sign-in screen.
class LoginScreen extends StatefulWidget {
  /// Creates the screen.
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final TextEditingController _email = TextEditingController();
  final TextEditingController _password = TextEditingController();
  final ApiClient _api = ApiClient();

  bool _busy = false;
  String? _errorKey;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    _api.close();
    super.dispose();
  }

  Future<void> _submit() async {
    setState(() {
      _busy = true;
      _errorKey = null;
    });
    try {
      await _api.signIn(email: _email.text.trim(), password: _password.text);
      if (!mounted) {
        return;
      }
      await Navigator.of(context).pushReplacement(
        MaterialPageRoute<void>(builder: (BuildContext context) => const HomeScreen()),
      );
    } on ApiException {
      // One message for every credential failure. A parent does not need to
      // know which half was wrong, and neither does anyone guessing.
      setState(() => _errorKey = 'auth.invalid');
    } on Exception {
      setState(() => _errorKey = 'auth.offline');
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final Strings s = Strings(Localizations.localeOf(context));
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: <Widget>[
                  Text(s('app.title'), style: Theme.of(context).textTheme.headlineMedium),
                  Text(s('app.institution'), style: Theme.of(context).textTheme.bodyMedium),
                  const SizedBox(height: 32),
                  TextField(
                    controller: _email,
                    keyboardType: TextInputType.emailAddress,
                    autocorrect: false,
                    decoration: InputDecoration(
                      labelText: s('auth.email'),
                      border: const OutlineInputBorder(),
                    ),
                  ),
                  const SizedBox(height: 16),
                  TextField(
                    controller: _password,
                    obscureText: true,
                    decoration: InputDecoration(
                      labelText: s('auth.password'),
                      border: const OutlineInputBorder(),
                    ),
                  ),
                  if (_errorKey != null) ...<Widget>[
                    const SizedBox(height: 16),
                    Text(
                      s(_errorKey!),
                      style: TextStyle(color: Theme.of(context).colorScheme.error),
                    ),
                  ],
                  const SizedBox(height: 24),
                  FilledButton(
                    onPressed: _busy ? null : _submit,
                    child: Text(_busy ? s('auth.signingIn') : s('auth.signIn')),
                  ),
                  const SizedBox(height: 24),
                  Text(
                    s('auth.noSignUp'),
                    style: Theme.of(context).textTheme.bodyMedium,
                    textAlign: TextAlign.center,
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
