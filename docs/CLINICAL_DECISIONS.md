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
`packages/shared/spec/` and surface in the UI and data dictionary as provisional.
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
`packages/shared/spec/wording.json` and are asserted by tests:

- `Decision support — not a replacement for clinical assessment.`
- `Suggested intervention priorities for SLP review`
- `Please record this activity again.`
- `Not physically demonstrable`

---

## 2. Clinical value sets

> Filled in by phase **P1**. Every enumeration the protocol names but does not
> enumerate — developmental level, motor status, upper-limb functional status,
> hearing status, vision status, current communication mode, AAC use/access — is
> listed here with its provisional values and the standard it was aligned to.

---

## 3. Open questions for the clinical team

> Filled in as they arise. Each question blocks nothing: the system runs on the
> provisional value, and the question is carried here until answered.
