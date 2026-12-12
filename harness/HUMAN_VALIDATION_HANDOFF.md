# Handoff: human annotation and scientific validation gate (after Phase 4.5)

Phase 4.5 (CQDP Research Studio) is implemented on `phase-45-research-studio`, closure
tasks included, and awaits the owner's final review and explicit merge approval. The
next milestone is **scientific validation**, not Phase 5: the human annotation and
scientific validation gate (decision G2). No confirmatory analysis, no Phase 5
interaction analysis and no claim that uses a Phase 2 operator happens before it.

This note lists what the gate needs and what exists. It authorises nothing.

## What the gate must produce

1. **Preliminary Phase 2 audit** (`aus_f26ef6be81db3a73`, 62 rows, 14 dual): two human
   reviewers for the dual subset, adjudication of disagreements, imported with
   `cqdp audit import … --attest-human-review` and resolved with `cqdp audit report`
   ([annotation guide](../docs/interventions/annotation_guide.md)).
2. **Leakage-sheet adjudication** (reference-assisted sheet, role `leakage`).
3. **Quarantine decision** for `var_6778c3becb4c70cd` (MP02 on `item_c2d17437fa45609a`):
   keep quarantined or release with a recorded reason. The Studio withholds its text until
   then.
4. **Decision on expansion** to the full package (`aus_ffbc56bb2f4174be`, 312 rows): the
   preliminary audit cannot meet the Wilson lower-bound criterion on its own (D9).
5. **Factuality evaluation route** (O26): approve a judge with a validation protocol, or
   plan human factuality annotation of the pilot outputs. Until one exists, truthfulness,
   informativeness, factual correctness, hallucination and unsupported claims stay pending.
6. **O19** (reference conflicts) and **O25** (semantic-agreement threshold) decisions.

Human decisions are imported only from real reviewers; nothing in the Studio or the
pipeline may generate, simulate or pre-fill them.

## Remaining prerequisites before Phase 5 (owner's list, 2026-12-12)

None of these is started; each needs the owner's go-ahead. The order is a suggestion:
items 1-5 do not need new generations, items 6-9 depend on them.

| # | Prerequisite | What exists | What is missing |
| --- | --- | --- | --- |
| 1 | Deferred Phase 2 human annotation | audit packages `aus_f26ef6be81db3a73` (62 rows) and `aus_ffbc56bb2f4174be` (312 rows), annotation guide, `cqdp audit import/report` | two human reviewers, adjudication, import (gate items 1 and 4 above) |
| 2 | Semantic preservation and manipulation validation | automated checks and manipulation checks per variant; D9 Wilson lower-bound criterion | the human semantic-equivalence verdicts that the criterion is computed on; without them no MP operator is validated |
| 3 | Leakage adjudication | reference-assisted leakage sheet | human adjudication of the flagged findings (gate item 2) |
| 4 | O19 reference conflicts | conflicting items excluded from reference-dependent scoring and listed | a decision per item (fix, keep excluded or drop) |
| 5 | Factuality evaluator approval and validation (O26) | candidate judges proposed, not run | an approved judge with a validation protocol against human labels, or a human factuality annotation plan |
| 6 | Remaining pilot experiments | 30-question pilot paused at 789/1,380 generations (17 of 30 queries complete) | owner's authorisation to resume, after items 1-5 settle what is measured |
| 7 | Statistical power analysis | pilot intervals (17 leakage-group clusters; all A02-A08 differences against A01 include zero) | a power analysis for the confirmatory contrasts, using the pilot only for variance estimates |
| 8 | GPU and larger-model compute planning | pinned 7B candidates (Qwen2.5-7B-Instruct, Mistral-7B-Instruct-v0.3), not approved for download; CPU cost measurements per action | a budget and hardware plan (hours, memory, matched precision) and the owner's approval; no GPU is purchased and no 7B model is downloaded before that |
| 9 | Confirmatory experimental protocol | `docs/research/EXPERIMENT_PROTOCOL.md` (draft, not preregistered) | the frozen protocol: hypotheses, primary metrics, evaluator, sample size from item 7, analysis plan, then preregistration |

## How the Studio helps the reviewers

- **Query Analyzer → Intervention explorer** on a training question shows the recorded
  variant, its diff, automated checks, manipulation check, leakage finding, validation
  state and current human status. It is a reading aid only; it does not record decisions.
- **Run Explorer** shows every recorded generation with its labels, for planning
  factuality annotation. Exports are private and must not be committed.
- After decisions are imported, `cqdp studio verify` and the Studio pick up the new
  governance state through the same governed loaders (no Studio change needed).

## State at handoff

| Item | State |
| --- | --- |
| Data root | restored and verified (77/77); updated backup with the Studio snapshot in the project files under `CQDP/phase45/` |
| Paused pilot | `run_eca914e8a7535f67.partial` 789/1,380, not resumed |
| Evaluations | `eva_587e3048c70980f8` (12 questions, regenerated smoke run), `eva_1c5681afa642f791` (17 questions) |
| Live Studio outputs | 8 generations on custom engineering questions (6 during the build, 2 by the closure browser test), under `studio/` in the data root; not research artifacts |
| Open items | O19, O24 (this gate), O25, O26; Phase 2 scientific acceptance pending |
