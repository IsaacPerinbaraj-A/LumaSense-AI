# Clinical and naming decisions requiring NIEPMD confirmation

This document is the **single register of every judgement call** made while
implementing the research protocol. Nothing here is invented silently: each entry
records what the protocol specifies, what the code currently does, and whether the
clinical team still needs to confirm it.

Two kinds of entry appear:

| Marker          | Meaning                                                                |
| --------------- | ---------------------------------------------------------------------- |
| **DECIDED**     | Resolved. Recorded here so the reasoning is auditable.                 |
| **PROVISIONAL** | Implemented so the system runs end-to-end, but **needs SLP sign-off**. |

`PROVISIONAL` value sets are marked `"provisional": true` in
`shared/spec/` and surface in the UI and data dictionary as provisional.
Changing one is a single edit to the source-of-truth JSON plus a codegen run — no
call site changes.

---

## 1. Naming

### 1.1 Product name — **DECIDED**

The product name is **LumaSense AI**.

The NIEPMD research protocol document (`Talk Ahead`) names the system **MULCOM-AI**
and its three AI layers **MULCOM DETECT**, **MULCOM PROFILE** and **MULCOM PREDICT**.
Those map one-to-one onto the names used in this repository:

| Research protocol | This repository   | Code namespace       |
| ----------------- | ----------------- | -------------------- |
| MULCOM-AI         | LumaSense AI      | `lumasense-ai`       |
| MULCOM DETECT     | LumaSense Detect  | `lumasense_pipeline` |
| MULCOM PROFILE    | LumaSense Profile | `lumasense_ml`       |
| MULCOM PREDICT    | LumaSense Predict | `lumasense_ml`       |

The report title rendered on screen and in the PDF is
**"LumaSense AI Communication Report"**.

### 1.2 Literal protocol tokens — **DECIDED**

Where the protocol fixes a literal string, that string is preserved so protocol
documents and this codebase stay interoperable:

| Token                       | Decision                                                                                  |
| --------------------------- | ----------------------------------------------------------------------------------------- |
| `MULCOM_MODE=mock\|real`    | The canonical variable is `LUMASENSE_MODE`; `MULCOM_MODE` is accepted as a legacy alias.  |
| Participant code `MUL-0001` | The `MUL-` prefix is **kept as the default**, configurable via `PARTICIPANT_CODE_PREFIX`. |

### 1.3 Verbatim clinical strings — **DECIDED, DO NOT EDIT**

Reproduced character-for-character everywhere AI output is shown. They live in
`shared/spec/wording.json`, are asserted by the spec loader, and are
asserted again by tests:

- `Decision support — not a replacement for clinical assessment.`
- `Suggested intervention priorities for SLP review`
- `Please record this activity again.`
- `Not physically demonstrable`

---

## 2. Clinical value sets — **PROVISIONAL**

The research protocol names each baseline variable (section 12A) but does not
enumerate its permitted values. The value sets below were chosen so the system
runs end-to-end, are marked `"provisional": true` in
`shared/spec/clinical_variables.json`, and **need SLP sign-off**.

Changing any of them is one edit to that file plus
`python shared/codegen/generate.py` — no call site changes.

### 2.1 Age (variable 1)

Stored in completed months. Bounded 0–216 (0–18 years) as a **safety bound, not a
clinical inclusion criterion**.

> **Question:** what is the study's actual age range?

### 2.2 Developmental level (variable 3)

`mild` · `moderate` · `severe` · `profound` · `not formally assessed`

Aligned to the conventional four-band severity classification of intellectual
disability (DSM-5 / ICD-11).

> **Question:** is a severity band correct here, or should this instead record a
> developmental age band in months?

### 2.3 Motor status (variable 4)

`independent mobility` · `mobile with minimal support` ·
`mobile with moderate support or assistive device` · `dependent for mobility` ·
`not formally assessed`

Functional descriptors rather than GMFCS levels, because GMFCS is validated for
cerebral palsy (G1) and would not apply to G2 or G3.

> **Question:** confirm, or request a G1-only GMFCS field alongside this one.

### 2.4 Upper-limb functional status (variable 5)

`functional use of both hands` · `functional use of one hand` ·
`limited functional use` · `no functional use` · `not formally assessed`

Aligned to the concept of the Manual Ability Classification System (MACS).

> **Question:** confirm the wording.

### 2.5 Hearing status (variable 6)

`adequate for assessment` · `impaired, adequately aided` · `impaired, not aided` ·
`profound hearing loss` · `not formally assessed`

Framed by **adequacy for the assessment** rather than by audiometric threshold,
because the capability flag it informs asks whether the child can hear their name
being called (activity A1).

> **Question:** confirm, or supply audiometric bands.

### 2.6 Vision status (variable 7)

`adequate for assessment` · `impaired, adequately corrected` ·
`impaired, not corrected` · `blindness or profound visual impairment` ·
`not formally assessed`

Framed by adequacy for the assessment rather than by acuity, for the same reason.

> **Question:** confirm, or supply acuity bands.

### 2.7 Current communication mode (variable 8) — multi-select

`pre-intentional behaviour` · `eye gaze` · `body movement` · `reaching` ·
`pointing` · `gestures` · `vocalization` · `showing / giving / object exchange` ·
`sign` · `low-tech AAC` · `high-tech AAC` · `single words` · `word combinations`

Taken from the modalities listed in section 1 of the research protocol.
Multi-select, because children commonly use several modes at once.

> **Question:** confirm the list and the multi-select decision.

### 2.8 AAC use / access (variable 9)

`no AAC access` · `assessed for AAC, not yet provided` ·
`AAC provided, not in regular use` · `AAC in active use` · `not formally assessed`

Distinguishes **access** from **active use**, because a device that has been
provided but is not in use has different prognostic meaning.

> **Question:** confirm.

### 2.9 Prompt level — **PROVISIONAL**

`no prompt (spontaneous)` · `standardized minimal verbal prompt` ·
`demonstration / model` · `physical assistance`

The protocol names "prompt level" as an AI feature for activities A3 and A4
without enumerating it. This follows the conventional least-to-most prompting
sequence.

### 2.10 Confidence bands — **PROVISIONAL**

`low` below 0.50 · `moderate` 0.50 to 0.75 · `high` 0.75 and above

Thresholds will be re-cut against the calibration curve once real data exists. A
`low` band triggers an explicit low-confidence warning in the UI.

### 2.11 Overall communication level labels — **PROVISIONAL (by the protocol)**

The five level labels are marked provisional in the research protocol itself
(section 12C): _"These levels should be finalized through validation rather than
assumed beforehand."_ They are implemented as specified and flagged provisional.

### 2.12 Activity duration windows — **PROVISIONAL**

The protocol gives approximate durations ("~1 min", "~1–1.5 min", "~2–3 min").
The mobile app needs hard bounds, so each activity carries a `min ≤ target ≤ max`
window. The five targets total 480 s, inside the protocol's stated 6–8 minutes.

| Activity | Protocol   | min | target | max |
| -------- | ---------- | --- | ------ | --- |
| A1       | ~1 min     | 40  | 60     | 120 |
| A2       | ~1–1.5 min | 60  | 90     | 180 |
| A3       | ~1–1.5 min | 60  | 90     | 180 |
| A4       | ~1–1.5 min | 60  | 90     | 180 |
| A5       | ~2–3 min   | 120 | 150    | 240 |

> **Question:** confirm the minimum durations in particular — a recording below
> the minimum is rejected on device, so a bound set too high would reject usable
> data from a child who disengages quickly.

### 2.13 QC severity assignment — **PROVISIONAL**

Ten QC dimensions block analysis and six are advisory warnings. Two decisions
worth confirming:

- **Resolution** is advisory, not blocking, so a usable 720p recording is analysed
  rather than discarded.
- **Hands visible** is downgraded from blocking to advisory when
  `upper_limb_restricted` is true, so a child who cannot use their hands is never
  failed for not showing them.

### 2.14 Feature schema v1 — **PROVISIONAL**

114 features across the five activities, plus six session-level fields. Every
feature traces to a phrase in build spec 2.8 through its `protocol_feature` field.

The capability requirements attached to each feature are the clinical judgement
most worth reviewing, because they decide what gets masked for which child:

- All A1 response-to-name features require `hearing_adequate` — a child who cannot
  hear their name cannot be scored on responding to it.
- All gaze features require `vision_adequate`; head-orientation features do not, so
  RJA remains scoreable for a child with visual impairment.
- Showing, sharing and giving require `reaching_possible`, since they involve
  object transfer.

---

## 3. Open questions for the clinical team

Nothing here blocks development: the system runs on the provisional value and the
question is carried until answered.

| #   | Question                                                                                               | Affects    |
| --- | ------------------------------------------------------------------------------------------------------ | ---------- |
| 1   | What is the study's age range?                                                                         | §2.1       |
| 2   | Is "developmental level" a severity band or a developmental-age band?                                  | §2.2       |
| 3   | Should G1 carry a GMFCS field in addition to functional motor status?                                  | §2.3       |
| 4   | Are hearing and vision correctly framed by assessment adequacy rather than by threshold?               | §2.5, §2.6 |
| 5   | Are the per-activity minimum durations safe for children who disengage quickly?                        | §2.12      |
| 6   | Should sub-1080p recordings be rejected outright rather than analysed with a warning?                  | §2.13      |
| 7   | Are the capability requirements attached to each behavioural feature clinically correct?               | §2.14      |
| 8   | Who reviews the Tamil clinical terminology?                                                            | §4         |
| 9   | Should the `MUL-` participant-code prefix change now the product is named LumaSense AI?                | §1.2       |
| 10  | What evidence threshold justifies an automatic domain rating?                                          | §2.15      |
| 11  | How late may a follow-up run before it is overdue, and is the baseline session the anchor?             | §2.16      |
| 12  | Which ratings make a domain a strength, an area requiring support, or neither?                         | §2.17      |
| 13  | What are the report's strengths and areas-requiring-support headings, in English and Tamil?            | §2.18      |
| 14  | Should a domain whose primary modality is masked be reported as masked, not rated?                     | §2.19      |
| 15  | Does changing the object detector and gaze face detector require re-validating the feature thresholds? | §2.20      |
| 16  | Is browser recording acceptable when the face check cannot run before upload?                          | §2.21      |
| 17  | Should a guardian's upload be written to the audit log?                                                | §2.21      |
| 18  | Should a recording session be closed explicitly, and should a finished one still accept footage?       | §2.21      |
| 19  | Is speaker attribution by median pitch the intended method, or is diarisation unfinished?              | §2.22      |
| 20  | Should a too-short recording be discarded, or admitted with the shortfall recorded for a clinician?    | §2.23      |

### 2.15 Evidence threshold for an automatic rating — **PROVISIONAL**

**Constant:** `MIN_EVIDENCE_FRACTION = 1/3` in
`backend/lumasense_api/services/masking.py`

Building P4 surfaced something the specification does not address.

**No combination of the six capability flags fully masks any domain.** Even the
worst case — a child who cannot point, cannot reach, has restricted upper-limb
function, and has neither adequate vision nor adequate hearing — leaves features
in every domain:

| Domain            | Features masked, worst case |
| ----------------- | --------------------------- |
| requesting        | 14 / 23                     |
| sharing           | 17 / 20                     |
| rja               | 10 / 11                     |
| intentionality    | 11 / 37                     |
| imitation         | 6 / 14                      |
| social_engagement | 22 / 37                     |

So the rule "a masked behaviour is never scored" is correct and implemented at
the **feature** level, but it never fires at the **domain** level. RJA at one
surviving feature out of eleven is not masked — yet a rating computed from that
one feature, presented with a confidence, would be precise about very little.

The system therefore needs a threshold below which it declines to rate a domain
automatically, and reports `insufficient_evidence` instead of `masked`. The two
are deliberately different:

| Reason                  | Meaning                                                      | Can it be fixed? |
| ----------------------- | ------------------------------------------------------------ | ---------------- |
| `masked`                | Not physically demonstrable for this child                   | No               |
| `insufficient_evidence` | Demonstrable, but the recording did not capture enough of it | Yes — re-record  |

Calling thin evidence "masked" would tell a family their child cannot do
something when the truth is that the camera did not see it.

**One third is a placeholder, not a clinical finding.** The reasoning is only
that a domain reduced below a third is dominated by whichever few features happen
to remain. It binds the **AI path alone** — an SLP's own judgement is never
overridden by it, and a clinician may rate any domain that is not fully masked.

**Questions for the SLP team:**

1. Is a fraction the right shape at all, or should it be a minimum count of
   surviving features — and should that count differ per domain?
2. Should the threshold vary by activity, given some domains are evidenced
   almost entirely by one activity?
3. When a domain falls below the threshold, should the system request a
   re-record automatically, or leave that to the clinician?

### 2.16 Follow-up tolerance window — **PROVISIONAL**

**Constants:** `FOLLOWUP_WINDOW_DAYS = 30`, `UPCOMING_HORIZON_DAYS = 30` in
`backend/lumasense_api/services/followups.py`

The protocol names timepoints at 6 and 12 months. It does not say how late a
visit may be before it counts as overdue, and marking one late on the day would
fill the dashboard with warnings staff learn to ignore.

Implemented as: due within 30 days of the target date, overdue only once more
than 30 days past it. Counted from the **baseline recording session**, not from
enrolment — a family whose first recording slipped by three weeks should be seen
six months after the recording that anchors their measurement.

**Questions for the SLP team:** is ±30 days the right tolerance, and is the
baseline session the right anchor, or does the protocol intend enrolment?

---

### 2.17 Report strengths and intervention priorities — **PROVISIONAL**

**Constants:** `STRENGTH_MIN_RATING = 3`, `SUPPORT_MAX_RATING = 1` in
`backend/lumasense_worker/report/snapshot.py`

The build spec names three lists on the Communication Report — strengths, areas
requiring support, and intervention priorities under the verbatim heading
"Suggested intervention priorities for SLP review" (2.11). It does not say which
ratings put a domain into which list.

Implemented as: a domain rated 3 is a strength; a domain rated 0 or 1 requires
support; a domain rated 2 appears in neither. Intervention priorities are the
same domains as the areas requiring support, in canonical domain order — not a
separate, cleverer ranking, because the heading says these are for SLP review
and a bespoke ordering would read as more prescriptive than the AI is entitled
to be.

One rule here is **not** provisional and must not be relaxed: a domain with no
rating appears in none of the three lists, whatever the reason it was unrated.
Listing a behaviour a child could not physically demonstrate as an area
requiring support would convert the masking safeguard into a deficit, on a
document the family keeps (2.6).

**Questions for the SLP team:** is 3 the right floor for a strength, and 1 the
right ceiling for an area requiring support? Should a rating of 2 really appear
in neither list?

---

### 2.18 Report section headings — **MISSING WORDING**

Two headings the report needs do not exist in the specification and so do not
exist in either catalogue: one above the strengths list and one above the areas
requiring support.

They have deliberately **not** been invented. Writing "Strengths" in
`render.py` would put unreviewed, untranslated clinical wording on a document a
family keeps, and it would be indistinguishable on the page from the wording
that was reviewed. Until NIEPMD supplies both headings in English and Tamil, the
rendered PDF shows the six-domain table, the overall level, the intervention
priorities under their verbatim heading, and the prognosis — and omits the two
sections that would need a heading.

The data is still assembled and stored in the report snapshot, so adding the
two blocks is a template change, not a rework.

**Needed from NIEPMD:** the two headings, in English and in Tamil.

---

### 2.19 Whole-domain masking is currently unreachable — **FOR REVIEW**

Capability masking operates per behaviour: a feature whose capability flag is
unsatisfied is withheld from the model (2.6). A whole _domain_ is reported as
`masked` only when it has no scoreable evidence left at all.

With the current feature set (`§2.14`) no combination of the six capability
flags empties a domain — every domain also draws on vocal, gaze or proximity
features that no flag gates. A child who can neither reach nor point still
receives a rating for `requesting`, computed from the evidence that remains,
with the withheld behaviours recorded against the domain in
`masked_feature_keys`.

This is defensible: a child who requests vocally _is_ requesting. But it means
the `masked` state that the workspace, the report and the database all handle is
reachable today only from an SLP's own rating, never from the model. The
clinical team should confirm that is intended.

**Question for the SLP team:** should a domain whose _primary_ modality is
masked be reported as not physically demonstrable, even when secondary evidence
exists — or is a rating from the remaining evidence the right output?

---

### 2.20 Blackwell migration: what the pipeline now runs — **DEVIATION, NEEDS SIGN-OFF**

The workspace PC has an RTX 5050. `torch==2.5.1` bundles CUDA 12.4, whose
kernels stop at `sm_90`; a Blackwell card is `sm_120`, and every CUDA call fails
with "no kernel image is available for execution on the device". No driver fixes
it — the kernels are not in the wheel.

`mmcv` made that a migration rather than a version bump: it ships compiled
operators built against one specific torch ABI, and `mmdet` depends on it. Three
things changed, and each alters what the pipeline was validated against.

**Object detection: MMDetection/YOLOX → Ultralytics YOLO.** Different weights,
different training, therefore slightly different boxes and slightly different
features. The COCO class names are identical, so the protocol-relevant object
mapping is unchanged.

**Tracking: YOLOX ByteTrack → Ultralytics ByteTrack.** The same algorithm, a
different implementation. Verified on the workspace PC that it returns
`[x1, y1, x2, y2, track_id, score, cls, idx]` — **xyxy**, where the previous
implementation returned `tlwh`. Carrying the old unpacking across would have
produced boxes of the wrong shape with no error at all.

**Gaze face detection: RetinaFace → MediaPipe.** `l2cs-net` is not on PyPI in
any form, so the network is vendored. Vendoring RetinaFace as well would mean a
second detector and a second set of weights, when MediaPipe is already a
dependency and already finds faces. A different detector gives slightly
different crops and therefore slightly different angles.

Unchanged, deliberately: MediaPipe pose, hands and face mesh at 0.10.18,
Whisper, Silero VAD, pyannote 3.3.2, OpenCV, and every clinical rule above
them. `pose.py` imports no torch at all, so nothing about the GPU upgrade
required moving it.

One shim rather than an upgrade: pyannote 3.3.2 imports
`torchaudio.AudioMetaData`, which torchaudio 2.11 removed. pyannote 4.x cannot
be used — it needs protobuf>=5 while mediapipe 0.10.18 needs protobuf<5, and pip
reports `ResolutionImpossible`. The symbol is restored in `audio.py`.

**What NIEPMD is being asked to accept:** the behavioural feature values this
pipeline produces are no longer identical to those the protocol was written
against. The features, their names and their masking are unchanged; the numbers
behind them will differ slightly.

**Question for the team:** does the detector change require re-validating the
feature thresholds, or is the feature set robust to it?

#### What has been verified, and what has not

Verified on the workspace PC (RTX 5050, `sm_120`) by `infra/probe/gpu_probe.py`:

- torch 2.11.0+cu128 carries kernels for the card, and a real convolution runs
  on it;
- Ultralytics loads and detects on the GPU;
- ByteTrack's constructor takes only `args`, and `update` returns `(N, 8)` rows
  of `[x1, y1, x2, y2, track_id, score, cls, idx]` — **xyxy**, which is what the
  rewritten tracker unpacks;
- the `torchaudio.AudioMetaData` shim applies and `pyannote.Model.from_pretrained`
  is present afterwards;
- the vendored L2CS network builds with 90 bins, accepts a `(1, 3, 448, 448)`
  input, emits two heads of exactly 90 values, and decodes inside ±180°.

That last one matters more than its size suggests. A vendored network with the
wrong depth or bin count would load the published weights _successfully_ and
return plausible gaze angles that are wrong — nothing would error, and a
clinical feature would be quietly incorrect.

**Not verified, and not verifiable without model weights:** that the pipeline
produces correct features from a real recording. No video has been processed by
this pipeline on any machine. The checks above establish that the interfaces
line up, not that the output is right.

---

### 2.21 The parent interface: recording from a browser — **PROVISIONAL**

**Files:** `shared/typescript/src/recording-rules.ts`,
`backend/lumasense_api/api/routers/parent.py`, and `upload_content` in
`backend/lumasense_api/api/routers/media.py`

A guardian records the same five activities whether they use the phone app or a
browser. Four decisions along that path are clinical rather than technical: the
first is a real degradation in the browser, and the other three hold wherever a
family records.

#### The browser does not check that the child's face is visible

The phone checks six things before an upload leaves the device
(`shared/dart/lib/src/recording_rules.dart`): orientation, duration, resolution,
face visibility, lighting, and whether audio was captured. The browser checks
five.

`faceVisibleRatio` is `number | null` in the TypeScript mirror, and in a browser
it is `null`: detecting a face there would mean shipping a detection model to
the client, which this project does not do. When it is `null` the face rule is
**skipped, and a skipped check is not a passed check.**
`WEB_UNMEASURED_QC_DIMENSIONS = ['face_visible']` names the dimension so the
review screen can say that this one is only checked after the recording reaches
NIEPMD. Nothing reports `face_visible` as satisfied on the strength of a
measurement that was never taken — the same distinction as `masked` versus
`insufficient_evidence` (§2.15), applied to a quality-control dimension.

`face_visible` is **blocking** in `shared/spec/qc.json`. So a recording the phone
would have rejected on the spot, while the child was still in front of the
camera, is instead uploaded from a browser, fails quality control, and comes back
to the family as a re-record request.

**The cost of that falls on the family.** On the phone a parent learns
immediately and records again in the same sitting. From a browser they learn
afterwards — after the upload, after a clinician triggers analysis, through a
notification — and must set the activity up again with a child who has multiple
disabilities and may not repeat it readily. The loop still closes; it closes
slower, and the difference is paid in a family's time and a child's tolerance.

The two thresholds the browser does apply — `MIN_FACE_VISIBLE_RATIO = 0.35`,
which is used only when a ratio is supplied at all, and
`MIN_LIGHTING_SCORE = 0.25` — are copied from the Dart file by hand and held
equal to it by `backend/tests/shared/test_recording_rules_parity.py`.

> **Question:** is browser recording acceptable on those terms, or should a
> family be asked to record on a phone wherever one is available?

#### A parent cannot open a recording session

`POST /participants/{code}/sessions` is guarded by `ClinicianDep` — SLP and
administrator. A guardian may add footage to a session the clinic has opened, and
may do nothing else with sessions.

That is deliberate, not an oversight in the guards. A session carries a timepoint
(`baseline`, `m6`, `m12`), which is a study-protocol fact rather than a household
one: it decides which follow-up window the recording anchors (§2.16) and which
point of the child's trajectory it becomes. A family cannot be expected to know
whether today is the six-month visit, and a session opened at the wrong timepoint
is worse than no session at all, because nothing about it looks wrong afterwards.

The consequence is that a parent who opens the app outside a scheduled window
sees their child, sees that nothing is owed, and can do nothing. That is the
intended state, and it is stated plainly rather than offered as a control that
would fail.

#### An upload is not written to the audit log

`upload_content` writes no audit entry. Playback, re-record requests, analysis
triggers and identity reads all do.

The reason is mechanical rather than clinical. The audit vocabulary is generated
from `shared/spec`; adding an action regenerates nine artefacts and moves
`SPEC_DIGEST`. Inventing one so that a route feels complete is exactly the kind
of unreviewed change this register exists to prevent, so the route was left
without one and the question was written down instead.

What is durable is the row: a completed upload sets `uploaded_at`, `size_bytes`
and `checksum_sha256`, so _that_ a recording arrived and _what_ it hashes to
survives. What is not recorded is who sent it, when they were authenticated, and
from where.

> **Question:** should a guardian's upload be audited? It is the one action in
> this system a family performs on their own child's record, and the audit log is
> the surface an ethics review reads.

#### "The open session" is inferred, not stored

`RecordingSession` has no closing timestamp, and no route writes one.
`GET /me/children` therefore derives the answer: the child's most recent session
by session date, tie-broken on creation time, counted as open while any activity
is still missing a recording or any recording has been asked for again.

The rule was not settled inside the route, because a read-only endpoint is the
wrong place to decide it. A session that stops accepting footage because the
fifth file arrived is a different clinical promise from one a clinician marks
finished: the first cannot be reopened for a sixth take, the second can be held
open deliberately while a family is still trying.

Inference has one visible consequence today. `rerecord_requested` is set on the
video row that failed and is never cleared — not by the replacement recording,
which is a new row, and not by anything else in the codebase. A child who has
ever been asked to record an activity again therefore keeps a non-zero count, and
so keeps an open session, after every activity has been recorded. A stored
closing decision would end that; a derived one cannot.

> **Question:** should a recording session be closed explicitly by a clinician,
> and should a session that is finished still accept footage?

---

### 2.22 Speaker attribution is a pitch split, not diarisation — **FOR REVIEW**

**File:** `_diarize` in `backend/lumasense_pipeline/real/audio.py`

`requirements-gpu.txt` pins `pyannote.audio`, `scripts/download_models.sh`
fetches `pyannote/segmentation-3.0` from behind a Hugging Face licence, and
`AudioAnalyzer.__enter__` loads it into `self._diarizer`.

**Nothing reads it.** `_diarize` attributes each voiced interval to the child or
the parent by comparing its dominant frequency against the midpoint of the
recording's own pitch range:

    threshold = (min(finite) + max(finite)) / 2.0
    return ["child" if pitch >= threshold else "parent" for pitch in pitches]

and returns `unknown` for every interval when that range is narrower than 60 Hz.
The model is loaded, held for the lifetime of the context, and released
unread.

The method's own docstring states the reasoning — a young child's fundamental
frequency sits far above an adult's, and the gap is wide enough to avoid an
enrolment step the protocol does not include. That is a defensible clinical
argument. It is not what the dependency, the download and the load imply is
happening, and the two cannot both be right.

**What it decides.** Which utterances count as the child's, and therefore
vocal requesting, vocal turn-taking, and the vocalisation counts behind
requesting, intentionality and social engagement. Two speakers within 60 Hz of
each other — an older child, a higher-pitched adult, a quiet recording where the
dominant frequency is estimated poorly — yield `unknown` for the whole session,
and every vocal feature derived from speaker identity goes with it.

Loading it is now conditional on the weights being present, because a
licence-gated download was a hard prerequisite for a stage that never used it.
That is a fix to the blocking, not to the question.

> **Question:** is the median-pitch split the intended method — in which case
> `pyannote.audio`, the gated download and the load should all go — or is
> `_diarize` unfinished and expected to call the segmentation model?

---

### 2.23 A short recording is discarded, not shortened — **FOR REVIEW**

**Files:** `shared/spec/activities.json`, `shared/spec/qc.json`, and
`checkRecording` in `shared/typescript/src/recording-rules.ts` and
`shared/dart/lib/src/recording_rules.dart`

The per-activity minimums are 40 s for A1, 60 s for A2 to A4, and 120 s for A5.
They are not round numbers chosen for convenience; each falls out of what its
own parent instructions ask for.

A1 asks a parent to call the child's name "2 to 3 times, leaving a clear pause
between each call" and to "wait after each call and let your child respond in
their own time". Three calls, three pauses, and response latency — which A1
lists among the things it measures — do not fit in less. A2 and A4 each have two
parts, so a minute covers both only barely. A5 is the sole activity contributing
to all six domains, and asks for spontaneous communication, which does not
reliably appear inside two minutes, let alone less.

Lowering them all to a single shorter floor was considered and rejected here: it
would not loosen a threshold, it would make A4 and A5 structurally unscoreable
while still appearing to work.

#### The question that is actually being asked

`duration` is a **blocking** dimension (`shared/spec/qc.json`). So a recording
of a child who oriented to their name at once and disengaged twenty-five seconds
later is refused before upload, and the family is asked to record it again —
with a child who may not tolerate a second attempt, and who has already given
the answer.

**That footage may contain exactly the evidence the activity exists to
capture.** Nothing in the system can say so, because it never reaches quality
control, and no feature is ever extracted from it.

So the open question is not "what is the right minimum". It is whether a
too-short recording is **unusable** or **partially usable** — a severity
question, `blocking` versus `warning`, and one with a real cost either way. A
warning admits recordings that genuinely cannot be scored and spends analysis on
them. Blocking discards recordings that could have been.

The child this most affects is the child this system exists for: one who
disengages quickly, whose tolerance for a repeated attempt is lowest, and whose
communication is hardest to capture. A rule that asks that family to try again
is not neutral.

> **Question (expands open question 5):** should `duration` remain blocking, or
> become a warning with the shortfall recorded, so a clinician decides whether a
> short recording is worth reviewing rather than the pipeline deciding for them?

#### The development override, and why it is not a change to any of this

`recording-review.tsx` can show the send button despite failing checks when
`NEXT_PUBLIC_RELAX_DURATION_CHECKS=1` **and** the build is not a production one.
Both conditions are required; in a production build the constant is literally
`false` and the branch is removed by the bundler, so no deployment can enable
it.

It exists so that testing the upload path does not require recording two minutes
of A5 to reach a button. It does **not** touch `checkRecording`, the
measurements, or the spec: the rules still run and still report what they found,
and the screen shows a red banner naming the override. Nothing here changes what
a recording is judged against — only whether a developer may send one anyway,
in full view of what they are overriding.

---

## 4. Tamil localization — **REVIEW REQUIRED**

`shared/spec/i18n/ta.json` carries a complete Tamil translation of all
264 translatable keys — domain names, rating scales, clinical variables, activity
instructions, QC hints, statuses and the verbatim clinical strings. Coverage is
enforced by the codegen: a spec string added without a Tamil translation fails the
build, and a stale translation left behind after a deletion fails it too.

The translations are machine-assisted and structurally validated, but **have not
been reviewed by a native Tamil-speaking speech-language pathologist**. Clinical
terminology in particular — the domain names, the rating-scale labels and the
overall-level labels — needs a clinician's eye before field use.

The parent-facing activity instructions matter most: they are what a parent reads
while recording, and a mistranslated instruction changes what the video captures.
