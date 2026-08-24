# pipeline — LumaSense Detect

**Phase:** P6 · **Real mode executes on the workspace PC GPU only.**

Layout: `qc/ · gaze/ · pose/ · gesture/ · objects/ · audio/ · features/ ·
orchestrator.py`

Models: MediaPipe Pose/Hands/Face Mesh · SixDRepNet (head pose) · L2CS-Net
(gaze) · **YOLOX via MMDetection** for object detection (explicitly _not_
Ultralytics YOLOv8 — AGPL) · ByteTrack (child/parent/object tracking) · Whisper
(speech presence) · Silero VAD (vocalization count/duration) · pyannote open
models (child-vs-parent vocal turn-taking).

Default sampling: vision 12 fps at 720p, audio full rate (configurable).

Output: versioned behavioural-feature JSON per video — frequencies, durations,
latencies, consistency, sequences — **activity-aware**, each of A1–A5 extracting
its own Section 2.8 feature set.

Every heavy import (`torch`, `cv2`, `mediapipe`, `mmdet`, `whisper`) is **lazy**
and reachable only when `LUMASENSE_MODE=real`. The mock provider is deterministic
per video id, activity-aware and capability-flag aware, and imports nothing
heavy — so every pipeline module has a test that passes on the dev laptop.
