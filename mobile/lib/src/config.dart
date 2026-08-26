/// App configuration, supplied at build time.
///
/// Read through `--dart-define` rather than a checked-in file: the API address
/// differs between the workspace PC and a deployment, and a default pointing at
/// someone's laptop is the kind of thing that ships.
library;

/// Where the API lives. Set with:
///     flutter build apk --dart-define=LUMASENSE_API_BASE=https://...
const String apiBaseUrl = String.fromEnvironment(
  'LUMASENSE_API_BASE',
  defaultValue: 'http://10.0.2.2:8000/api/v1',
);

/// Where the tus sidecar accepts resumable uploads.
const String tusEndpoint = String.fromEnvironment(
  'LUMASENSE_TUS_ENDPOINT',
  defaultValue: 'http://10.0.2.2:1080/files/',
);

/// Whether this build talks to a real service.
///
/// False by default so a misconfigured build cannot silently send a real
/// family's recording somewhere unintended.
const bool isConfigured = bool.hasEnvironment('LUMASENSE_API_BASE');
