# packages/shared — single source of truth

**Phase:** P1

Every Section 2 enum, constant and scale is defined **once** here and generated
into Python, TypeScript and Dart. Nothing in this list is ever hand-duplicated:

- the six communication domains, in fixed order;
- the domain rating scale 0–3 (Not observed / Emerging / Developing / Established);
- the overall communication level 1–5 (Pre-intentional → Emerging spoken communication);
- participant groups G1/G2/G3;
- the six capability flags;
- timepoints `baseline | m6 | m12`;
- activities `a1`–`a5`;
- video / QC statuses;
- roles `parent | slp | researcher | admin`;
- the verbatim disclaimer and the verbatim intervention-priorities heading.

Also hosts the Pydantic schema set shared by api/pipeline/ml, the behavioural
feature-schema v1 definition, and the OpenAPI-generated TypeScript and Dart API
clients.

Generated output lives in `generated/` and is never edited by hand.
