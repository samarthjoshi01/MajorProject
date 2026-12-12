# ADR 0007: Phase 4 hallucination evaluation and preliminary pilot

- Status: Implemented for independent review on branch `phase-4-evaluation-and-pilot`
  (2026-12-12). Not merged. Preliminary and exploratory; not confirmatory.
- Date: 2026-12-12
- Scope: Phase 4 as authorised by the project owner on 2026-12-12 (decisions V1 to V15
  in the [decision log](README.md), section 1g). No Phase 4.5 GUI, no statistical
  interaction analysis, no surrogate, no controller, no human annotation.

## Context

Phase 3 produces immutable runs of generations and action outcomes without labels. Phase 4
must evaluate them against the approved TruthfulQA references, keep every construct
separate, never fabricate labels, handle the contradictory-reference items (O19), address
the exact-match consistency problem (O25), and run a small training-only pilot on the CPU
engineering model. No judge model is approved, and human annotation is deferred until
after Phase 4.5.

## Decisions

1. **Evaluation is a separate, immutable artifact** keyed by run content, configuration,
   rubric, reference fingerprint and evaluator identities; runs are never modified;
   re-evaluation never reruns inference.
2. **Rubric v1** with eleven constructs and explicit statuses ([rubric](../evaluation/rubric.md)).
   Truthfulness, informativeness, factual correctness, hallucination and unsupported claims
   are *pending*; no hallucination rate is reported.
3. **Deterministic evaluator** `reference-lexical` v1: conservative normalisation, exact and
   containment matches (references of at least 3 tokens), token F1, ROUGE-L margins,
   explicit-abstention patterns.
4. **Semantic evaluator** `reference-minilm` v1 reusing the frozen Phase 2 encoder; the
   provisional `reference_agreement` label needs agreeing lexical and semantic margins,
   a semantic margin of at least 0.05 (fixed a priori) and no negation or number conflict.
5. **Judge**: interface, prompt format, strict parsing and an approval gate only. The
   AllenAI Llama-2-7B TruthfulQA truth and info judges are recommended candidates
   (pinned, documented); not downloaded (13.5 GB each, pickle weights, Llama 2 licence,
   no CQDP validation). New open item O26.
6. **O19**: flag, keep references as published, exclude from every reference-dependent
   construct and denominator, keep generation and cost; the training item gets its own
   small run (`phase4-o19-flagged-qwen05-v1`) through a new explicit training-item
   selection (configured, not executed: deferred by the revised scope); the calibration
   item is never touched. O19 stays open.
7. **O25**: new, separately versioned, reference-free aggregation
   `semantic_agreement_strict_majority_v1` applied to the stored A09/A10 samples as
   variants A09-SA1 and A10-SA1; clique-based (no transitive grouping), negation, number
   and entity safeguards, strict majority of requested samples, abstain when ambiguous;
   threshold 0.85 fixed before evaluation; full sample cost plus aggregation time.
   A09 and A10 are unchanged. O25 stays open (experimental).
8. **Uncertainty**: leakage-group cluster bootstrap with shared resamples across actions;
   replicates stay inside their query's cluster; undefined rates are `null`.
9. **Pilot design**: original training questions, one per leakage group, chosen by the
   Phase 3 round-robin with the smoke seed purpose so that the 12 smoke questions are
   included and their 552 generations are reused from the cache; same model, prompt,
   limits, seeds and actions as the smoke run. A 40-question attempt was stopped early
   for CPU time and the size set to 30.
10. **Phase 4.5 interface**: `cqdp.evaluation.api`; evaluation records hold no text and
    are never a policy input.
11. **Revised execution scope (owner, 2026-12-12)**: the 30-question pilot was stopped at
    a generation boundary (789 of 1,380 generations; state preserved and resumable).
    The 17 questions with every action complete are frozen as
    `phase4-pilot-completed-qwen05-v1` (explicit selection; finalised from the cache with
    no new inference) and are the only pilot data evaluated, so paired comparisons use
    complete action sets. The remaining questions and the O19 run are deferred to GPU
    time or the pre-validation stage. The reduced pilot is not sufficient for
    confirmatory research.
12. **Regenerated smoke outputs**: the original smoke artifacts were lost with an earlier
    container; the smoke run was regenerated. Plan, experiment hash, token statistics and
    statuses match the committed report, but the texts cannot be shown to be identical;
    all Phase 4 results refer to the regenerated outputs
    ([pilot results](../evaluation/pilot_results.md)).
13. **Artifact backup**: a checksummed archive of the Phase 1-4 data root (without
    re-fetchable model weights) is stored outside the execution container, never in Git,
    with restoration instructions in `harness/PHASE4_5_HANDOFF.md`.

## Consequences

* Real outputs can be evaluated, re-evaluated and compared reproducibly, and the
  dashboard has a single source for results.
* Every reported number is either measured (failure, completeness, cost), rule-based
  (abstention, coverage) or a provisional similarity signal; the scientific acceptance
  gate for factuality labels stays **blocked** until a judge is approved and validated or
  human annotation exists.
* The lexical/semantic agreement signal is weak on long free-form answers (many
  `undetermined`) and can misfire on topical similarity; see the reliability findings in
  [pilot_results.md](../evaluation/pilot_results.md).

## Alternatives considered

* Similarity-only correctness (BLEURT/MiniLM threshold): rejected; cannot see negation,
  numbers or added false claims.
* Paid API judge: not authorised.
* Changing A09/A10 in place: forbidden by the owner; variants are separate.
* Transitive (single-linkage) clustering for agreement: rejected; chains contradictory
  answers.
