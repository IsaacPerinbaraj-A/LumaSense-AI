# ml — LumaSense Profile + LumaSense Predict

**Phase:** P7 · CPU-only, no GPU anywhere in this layer.

```
features + clinical variables ──▶ PROFILE ──▶ six domain ratings (0–3 + confidence)
                                          └─▶ overall level (1–5 + uncertainty band)

baseline features + SLP ratings ──▶ PREDICT ──▶ P(improvement) at m6 and m12
+ overall level + clinical vars                 overall and per domain
```

## Try it now, on this laptop

```bash
make ml-evaluate
```

No scikit-learn required. The shipped demo models are **plain JSON scored in pure
Python**, so the workspace has meaningful output before any real data exists.

## Why the demo models are JSON, not pickles

Three reasons, all of them load-bearing:

- A pickle is arbitrary code execution on load, and these artifacts ship in the
  repository.
- A JSON artifact is reviewable and diffable, so a change in clinical behaviour
  shows up in a pull request rather than as a changed binary blob.
- Scoring needs no scikit-learn, so profiling runs wherever the rest of mock mode
  runs — including CI and an 8 GB laptop.

The maths is the real thing, not a simplification: a proportional-odds ordinal
model, `P(y ≤ k) = sigmoid(θₖ − w·x)`. That is exactly what `mord.LogisticAT`
fits. `--real` training writes **the same artifact format** with mord-fitted
weights, so the serving path never changes — only the numbers do.

## Ordinal, not categorical

The clinical targets are ordered. Predicting Established when the truth is Not
observed is a worse error than predicting Emerging, and a plain multiclass
classifier throws that away. So:

- domain ratings and the overall level use proportional-odds ordinal models;
- the uncertainty band is a **contiguous** class interval — "somewhere between
  level 2 and level 3" — because that is the clinically meaningful statement;
- evaluation reports quadratic-weighted kappa and within-one agreement alongside
  exact agreement.

## The overall level is not an average

Build spec 2.3 is explicit, and the research protocol leaves the mechanism open
(section 15, Options A and B). Both are implemented behind one interface:

|                                         |                                                                     |
| --------------------------------------- | ------------------------------------------------------------------- |
| **Option A** `ClinicalDecisionRule`     | A transparent rule reading the _pattern_. **Default.**              |
| **Option B** `OrdinalOverallLevelModel` | A learned ordinal classifier, falling back to the rule when masked. |

The rule is the default deliberately: an SLP can read it, argue with it, and
correct it, which is the safer starting point for the number that headlines the
report. Switch with `load_profile_bundle(prefer_ordinal_overall=True)`.

`mean_of_domains()` exists **only** so a test can assert neither strategy returns
it — the prohibition is testable rather than aspirational.

## Capability masking reaches all the way in

A masked feature is **dropped from the dot product, never imputed**. Dropping
alone would shrink every score toward the intercept, pushing every child with a
motor or sensory limitation toward the middle of the scale — the exact artefact
build spec 2.6 exists to prevent. So the score is renormalised by the weight mass
that was actually available.

That correction says: _score this child on the evidence they can produce, on the
same scale as everyone else._ Imputing a population mean would instead say:
_assume this child is average at everything they cannot physically do._

Below 25% available weight mass the model **declines to predict** rather than
guessing, and the domain is reported as unrated with a reason.

### Two reasons a domain can be unrated — and they are different

| Reason                  | Meaning                                        | Permanent?                           |
| ----------------------- | ---------------------------------------------- | ------------------------------------ |
| `masked`                | The child cannot physically demonstrate it     | Yes — and it is **not** a deficiency |
| `insufficient_evidence` | Too few scoreable features reached this domain | No — usually a QC failure            |

Collapsing them into one empty state would invite a re-record request for
something a re-recording cannot fix. The schema refuses to represent an unrated
domain that does not say which it is.

## Measured quality

On a 250-participant held-out synthetic cohort:

| Target                         | Exact | Within 1 | Weighted κ | Confidence gap |
| ------------------------------ | ----- | -------- | ---------- | -------------- |
| Requesting                     | 73.1% | 99.6%    | 0.87       | +0.014         |
| Declarative communication      | 78.8% | 100%     | 0.91       | −0.039         |
| Joint attention                | 81.2% | 100%     | 0.92       | −0.052         |
| Intentionality                 | 71.2% | 99.2%    | 0.87       | +0.026         |
| Imitation/symbolic foundations | 74.1% | 99.6%    | 0.88       | −0.006         |
| Social engagement              | 78.0% | 100%     | 0.91       | −0.042         |
| **Overall level**              | 73.2% | 94.0%    | 0.83       | −0.011         |

The confidence gap is mean reported confidence minus actual accuracy. Keeping it
near zero is not cosmetic: **overconfidence is the failure mode a clinician cannot
detect from the screen.** `TARGET_SCORE_SD` is tuned against exactly this
criterion — see `ml/tune_calibration.py` — and a test fails if any gap exceeds
0.15.

**Prognosis is weak, and says so.** Both horizons beat the base rate by about 1%
and are well calibrated (predicted-vs-observed within 0.02 in the populated bins).
That is the honest result: there is no real follow-up data, and the synthetic
outcome process is deliberately noisy. Tuning further would be fitting noise.
`--real` prognostic training deliberately raises `NotImplementedError` rather
than guessing an estimator before there is data to choose one against.

> All of this is measured on a **synthetic** cohort. It says the pipeline is
> internally consistent, not that the models are clinically valid. Validation
> against real NIEPMD data is a separate exercise.

## Explanations

For a linear model the exact Shapley value of a feature _is_ `wᵢ · zᵢ` — no
approximation, and no `shap` dependency for the models that ship. `shap` is used
in real mode for the tree-based alternatives, where no closed form exists.

Attributions are rendered from the feature's own clinical label in the shared
spec, so the wording stays in step with the clinical model and inherits its Tamil
translation. The phrasing is always about **what the model weighed**, never about
what caused the child's communication — a masked feature never appears, because
the model cannot have weighed a behaviour it never observed.

## Commands

```bash
python -m lumasense_ml.evaluate --cohort 250      # agreement + calibration report
python -m lumasense_ml.profile.train --demo       # refit the shipped Profile bundle
python -m lumasense_ml.predict.train --demo       # refit the shipped Predict bundles
python ml/tune_calibration.py                     # re-tune TARGET_SCORE_SD
```

Workspace PC, with real labelled data:

```bash
pip install -r ml/requirements.txt
python -m lumasense_ml.profile.train --real --data cohort.jsonl
```

## Layout

```
lumasense_ml/
  contracts.py     requests, feature vectors, training examples
  ordinal.py       proportional-odds and logistic models, JSON serialisation
  engineering.py   features + clinical variables → one vector, masking carried through
  fitting.py       the pure-Python estimator, score-scale and Platt calibration
  explain.py       attributions → plain clinical language
  synthetic.py     synthetic cohort, sharing the pipeline's latent-ability model
  registry.py      bundle loading and provenance
  evaluate.py      agreement, kappa, Brier, reliability tables
  profile/         model.py · overall.py (rule + ordinal) · train.py
  predict/         model.py · train.py
artifacts/demo/    the shipped JSON bundles (committed)
artifacts/trained/ real bundles (gitignored)
```

## Why the synthetic cohort shares the pipeline's latent model

`synthetic.py` imports `ChildProfile` from `lumasense_pipeline.mock` rather than
reimplementing it. If the synthetic SLP ratings were drawn independently of the
synthetic behavioural features, the demo models would learn a relationship that
does not exist — and the seeded workspace would show an AI profile contradicting
the SLP ratings sitting next to it. Sharing the latent makes the demo internally
consistent: the AI agrees with the SLP about as often as a decent model should,
and disagrees where a real one would.

Capability flags are honoured throughout, and motor limitations are concentrated
in group G1, so the demo models are **fitted on masked data** and the masking
correction is exercised rather than merely asserted.
