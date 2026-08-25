# Data dictionary

What LumaSense AI stores, and what each thing means clinically. The schema is
defined in `services/api/lumasense_api/db/models/` and migrated by
`services/api/alembic/versions/`; this describes it for someone deciding whether
a field means what they think it means.

Twenty-two application tables, all in the `lumasense` schema — deliberately not
`public`, which a hosted provider may expose through an automatic REST API
(`docs/DATABASE_DECISION.md`).

---

## The one rule that shapes everything

**A behaviour a child cannot physically perform is masked, never scored zero.**

A zero is a measurement: the child could have done it and did not. A mask is the
absence of a measurement: the question could not be asked. They look similar in
a column and mean opposite things about a child, and every table below that
holds a rating carries the distinction explicitly rather than by convention.

Two different unrated reasons, because they call for different actions:

| `unrated_reason`        | Fixable? | What it means                                          |
| ----------------------- | -------- | ------------------------------------------------------ |
| `masked`                | No       | The child cannot physically demonstrate the behaviour. |
| `insufficient_evidence` | Yes      | Not enough usable recording. Record again.             |

---

## Identity and pseudonymity

| Table                   | Holds                                                                                                                        |
| ----------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| `participants`          | The pseudonymous record. `participant_code` (e.g. `MUL-0001`), group, status, `dob_month_year`, enrolment date. **No name.** |
| `identity_vault`        | The direct identifiers, encrypted. One row per participant.                                                                  |
| `participant_guardians` | Which parent account may act for which child.                                                                                |
| `consents`              | What was consented to, when, and by whom.                                                                                    |
| `users`                 | Accounts and roles. Passwords are Argon2id hashes.                                                                           |

`dob_month_year` is `YYYY-MM`, not a date. Age in months is what the model uses;
a full date of birth is a direct identifier and buys nothing.

Everything in `identity_vault` is Fernet ciphertext before it reaches the
database. The hosted database therefore holds no readable participant name, and
the key never leaves NIEPMD hardware — which also means **losing the key makes
every name permanently unreadable.** That is the trade, made deliberately.

---

## Clinical baseline

`clinical_baselines` — one row per participant, nine mandatory variables plus
six capability flags.

| Variable                       | Values                                                                                                  |
| ------------------------------ | ------------------------------------------------------------------------------------------------------- |
| `age_months`                   | integer                                                                                                 |
| `diagnosis_group`              | `g1` (ID+CP), `g2` (ID+ASD), `g3` (ID+SLDD)                                                             |
| `developmental_level`          | `mild`, `moderate`, `severe`, `profound`, `not_assessed`                                                |
| `motor_status`                 | `independent`, `minimal_support`, `moderate_support`, `dependent`, `not_assessed`                       |
| `upper_limb_functional_status` | `functional_both_hands`, `functional_one_hand`, `limited_function`, `no_functional_use`, `not_assessed` |
| `hearing_status`               | `adequate`, `impaired_aided`, `impaired_unaided`, `profound_loss`, `not_assessed`                       |
| `vision_status`                | `adequate`, `impaired_corrected`, `impaired_uncorrected`, `profound_loss`, `not_assessed`               |
| `current_communication_mode`   | multi-select; children commonly use several at once                                                     |
| `aac_use_access`               | `none`, `assessed_not_provided`, `provided_not_used`, `in_active_use`, `not_assessed`                   |

All nine are mandatory. An incomplete baseline cannot be submitted, because a
missing motor or sensory variable leaves the masking rule unable to protect the
child.

### The six capability flags

| Flag                    | Masks when | Note                                                     |
| ----------------------- | ---------- | -------------------------------------------------------- |
| `pointing_possible`     | **false**  |                                                          |
| `reaching_possible`     | **false**  |                                                          |
| `upper_limb_restricted` | **true**   | **Inverted polarity.** The one flag that masks when set. |
| `vision_adequate`       | **false**  |                                                          |
| `hearing_adequate`      | **false**  |                                                          |
| `uses_aac`              | never      | **Context only.** Informs interpretation; masks nothing. |

Masking is applied per behaviour, not per domain. A child who can neither reach
nor point still receives a rating for `requesting` if vocal evidence exists —
the withheld behaviours are recorded against the domain rather than the rating
being suppressed. See `docs/CLINICAL_DECISIONS.md` §2.19.

---

## The six domains

Fixed order, everywhere, in every language:

1. `requesting`
2. `sharing`
3. `rja` — responding to joint attention
4. `intentionality`
5. `imitation`
6. `social_engagement`

Rated 0–3:

| Rating | Label                               |
| ------ | ----------------------------------- |
| 0      | Not observed / not yet demonstrated |
| 1      | Emerging                            |
| 2      | Developing                          |
| 3      | Established                         |

### Overall communication level (1–5)

| Level | Label                              |
| ----- | ---------------------------------- |
| 1     | Pre-intentional                    |
| 2     | Intentional pre-symbolic           |
| 3     | Conventional gesture communication |
| 4     | Symbolic/AAC communication         |
| 5     | Emerging spoken communication      |

**Not an average of the six domain ratings.** It is a separate clinical
judgement, stored separately, and a client that derived it arithmetically would
be inventing a number.

| Table            | Holds                                                                                      |
| ---------------- | ------------------------------------------------------------------------------------------ |
| `domain_ratings` | One row per domain per timepoint. `rating` or `unrated_reason`, never both, never neither. |
| `overall_levels` | The 1–5 level per timepoint, with the rater's rationale.                                   |
| `follow_ups`     | Scheduled and completed follow-ups, anchored to the baseline session.                      |

Timepoints are `baseline`, `m6`, `m12`.

---

## Recordings

| Table                | Holds                                                                           |
| -------------------- | ------------------------------------------------------------------------------- |
| `recording_sessions` | One visit: participant, timepoint, date, how it was uploaded.                   |
| `videos`             | One activity recording. Several takes of the same activity are normal.          |
| `qc_results`         | The quality verdict. **Every** declared dimension, including those that passed. |
| `analysis_jobs`      | One row per stage per video: `qc`, `detect`, `profile`, `report_refresh`.       |
| `feature_vectors`    | Behavioural features, versioned by extractor.                                   |

`videos.object_key` is a storage key, never a URL. A URL outlives its signature,
gets copied into logs and browser history, and turns a database row into a link
to a child's face.

`qc_results.dimensions` stores every dimension deliberately. A missing dimension
reads as "not checked", which looks identical on screen to "checked and fine".

`feature_vectors.values` stores a masked feature as an **explicit null**, with
its key listed in `masked_feature_keys`. Present-and-null, not absent: absent
would be indistinguishable from a feature nobody tried to measure.

### Video status

| Status       | Meaning                                              |
| ------------ | ---------------------------------------------------- |
| `uploaded`   | Received, not yet checked.                           |
| `qc_pending` | Upload complete, queued for quality control.         |
| `qc_failed`  | Unusable. The family has been asked to record again. |
| `processing` | Passed quality control; features not yet extracted.  |
| `processed`  | Features extracted.                                  |
| `error`      | A stage failed technically. Not a clinical outcome.  |

`qc_failed` is a **clinical result, not an error**. The recording cannot support
a rating, so the parent is asked for another one.

---

## Model outputs

| Table                       | Holds                                                                |
| --------------------------- | -------------------------------------------------------------------- |
| `profile_results`           | One run of LumaSense Profile over a session.                         |
| `profile_domain_results`    | Six rows per run: rating or unrated reason, confidence, explanation. |
| `prediction_results`        | One prognosis per horizon (`m6`, `m12`).                             |
| `prediction_domain_results` | Six rows per prognosis. Carries `at_ceiling`.                        |
| `reports`                   | Generated PDFs: storage key, locale, content digest.                 |

Three fields are worth understanding before reading any of these.

**`profile_results.capability_flags`** is a _snapshot_, not a reference. A
baseline revised next month must not retroactively change what an earlier result
was computed against.

**`profile_results.disclaimer`** carries the verbatim disclaimer into the
database, so a report rendered from the row cannot omit it.

**`prediction_domain_results.at_ceiling`** marks a domain already at the top of
the scale. There is nowhere left to improve to, which is not the same as a poor
prognosis and must never render as a low probability.

`overall_level` on a profile may be `null` — too many domains were unavailable
to state one. That is a correct refusal, not a missing value.

---

## Operations

| Table            | Holds                                                      |
| ---------------- | ---------------------------------------------------------- |
| `audit_log`      | Who did what, to which entity, from where.                 |
| `notifications`  | In-app messages. The durable record; push is only a nudge. |
| `retention_jobs` | Purges after consent withdrawal.                           |

`audit_log.user_email` is denormalised on purpose: the log has to survive the
deletion of the account it names, or it stops being an audit log.

A failed sign-in is written **before** the 401 is raised, in its own commit.
Otherwise the rollback would discard the record of the attempt, leaving a
brute-force attempt with no trace.

---

## What is not stored

Recorded here because their absence is a decision, not an oversight.

- **No participant name outside the encrypted vault.**
- **No full date of birth.** Month and year only.
- **No device or advertising identifier**, anywhere. The parent app has no
  analytics and no crash reporter; `apps/mobile/test/no_tracking_test.dart`
  fails the build if one is added.
- **No playback URL on any row.**
- **No clinical wording written by application code.** Every clinical string
  comes from the reviewed catalogue generated from `packages/shared/spec/`.
