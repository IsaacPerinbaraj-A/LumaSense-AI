"""Real-mode implementation - runs on the workspace PC GPU only.

Importing this package is safe and cheap; every heavy dependency (`torch`,
`cv2`, `mediapipe`, `mmdet`, `whisper`, `pyannote`) is imported inside the
function or context manager that needs it, never at module scope. Build spec 1.2
forbids running any of this on the dev laptop.
"""
