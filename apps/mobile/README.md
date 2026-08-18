# apps/mobile — Talk Ahead parent app

**Phase:** P11 · **Code-complete only on the dev laptop — the APK builds on the workspace PC.**

Flutter (Dart). Guided five-activity recording flow with per-activity
instructions, countdown timers and progress; camera locked to landscape /
1080p / ~30 fps; on-device pre-upload checks (face visible, lighting,
orientation) via MediaPipe tasks; tus resumable upload with retry and offline
queue; `flutter_secure_storage` for tokens; FCM push for re-record requests and
reminders; consent display; EN/TA localization.

Parent accounts are **provisioned by staff — there is no self-signup.**
No analytics or tracking SDKs (children's data, DPDP Act).

Do **not** run the Android emulator or `flutter build apk` on the dev laptop.

`analysis_options.yaml` is already in place so `dart analyze` is wired into CI.
