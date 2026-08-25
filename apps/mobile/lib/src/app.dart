/// The application shell.
///
/// Deliberately plain. This app is used by a parent on a phone, often on a low
/// end device, sometimes one-handed while a child is in front of the camera.
/// Large targets, high contrast, and no animation that delays an action.
library;

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

import 'l10n/strings.dart';
import 'screens/login_screen.dart';

/// The root widget.
class LumaSenseParentApp extends StatelessWidget {
  /// Creates the app.
  const LumaSenseParentApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      onGenerateTitle: (BuildContext context) => Strings(Localizations.localeOf(context))('app.title'),
      debugShowCheckedModeBanner: false,
      localizationsDelegates: const <LocalizationsDelegate<Object>>[
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      supportedLocales: appLocales.map(Locale.new).toList(),
      theme: _theme(Brightness.light),
      darkTheme: _theme(Brightness.dark),
      home: const LoginScreen(),
    );
  }

  ThemeData _theme(Brightness brightness) {
    return ThemeData(
      useMaterial3: true,
      colorScheme: ColorScheme.fromSeed(
        seedColor: const Color(0xFF1F6F8B),
        brightness: brightness,
      ),
      // Larger than Material's default. A parent reads instructions at arm's
      // length while holding a phone sideways.
      textTheme: const TextTheme(
        bodyLarge: TextStyle(fontSize: 17, height: 1.4),
        bodyMedium: TextStyle(fontSize: 15, height: 1.4),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          minimumSize: const Size.fromHeight(52),
          textStyle: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
        ),
      ),
    );
  }
}
