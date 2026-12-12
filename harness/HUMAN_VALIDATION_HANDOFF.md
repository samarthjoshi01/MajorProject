# Handoff: human annotation and scientific validation gate (after Phase 4.5)

Phase 4.5 (CQDP Research Studio) is implemented on `phase-45-research-studio` and awaits
independent review and the owner's merge decision. The next milestone is the **human
annotation and scientific validation gate** (decision G2): no confirmatory analysis, no
Phase 5 interaction analysis and no claim that uses a Phase 2 operator before it.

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
| Live Studio outputs | 6 generations on custom engineering questions, under `studio/` in the data root; not research artifacts |
| Open items | O19, O24 (this gate), O25, O26; Phase 2 scientific acceptance pending |
