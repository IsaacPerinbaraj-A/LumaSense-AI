# ml — LumaSense Profile + LumaSense Predict

**Phase:** P7 · CPU-only (no GPU required).

scikit-learn · XGBoost · LightGBM · `mord` (ordinal) · SHAP · MAPIE (conformal
uncertainty) · pandas · MLflow tracking · DVC-ready layout.

**PROFILE** — behavioural features + clinical variables → six domain ratings
(ordinal 0–3, each with calibrated confidence) + overall communication level
(ordinal 1–5 with an uncertainty band). The overall level is **not** an average
of the domain scores: it is an ordinal classifier with a pluggable clinical
decision-rule alternative (spec Section 15, Options A/B).

**PREDICT** — baseline features + six SLP ratings + overall level + clinical
variables → P(improvement in overall level) and per-domain improvement
probabilities at m6 and m12, with uncertainty.

Includes a synthetic-data generator that honours capability-flag masking, pre-fit
demo artifacts so the dashboard shows meaningful output before real data exists,
`profile/train.py`, `predict/train.py`, an evaluation script (cross-validated
metrics + calibration plots) and model versioning.

**Capability masking is a hard rule (Section 2.6):** a behaviour whose capability
flag is false is _excluded_ from features and profiling — never scored zero.
