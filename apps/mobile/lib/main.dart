/// Entry point for the LumaSense parent app.
///
/// Build on the workspace PC:
///     flutter build apk --release \
///       --dart-define=LUMASENSE_API_BASE=https://... \
///       --dart-define=LUMASENSE_TUS_ENDPOINT=https://.../files/
library;

import 'package:flutter/material.dart';

import 'src/app.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const LumaSenseParentApp());
}
