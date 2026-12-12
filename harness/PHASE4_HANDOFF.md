# Phase 4 handoff (final, 2026-12-12; Phase 4 not started)

Phase 4 is **hallucination evaluation and preliminary pilot experiments**: an evaluator, and a small training-only decoding sweep scored by it. It needs explicit authorisation. Phase 3 engineering was conditionally approved by the project owner and merged into `main` on 2026-12-12 (merge commit `d02e669`, pull request 4). Phase 2 human annotation stays deferred until after Phase 4.5. This note lists what Phase 3 provides, the rules Phase 4 code must keep, and the decisions needed first.

## Starting point

- Phase 3 engine: `src/cqdp/inference/` ([docs/inference/README.md](../docs/inference/README.md)), ADR [0006](../docs/decisions/0006-phase3-inference-engine.md), decision log sections 1e and 1f.
- A Phase 3 run is a directory `CQDP_DATA_ROOT/runs/phase3/<experiment_id>/<run_id>/` with `generations.jsonl`, `outcomes.jsonl`, `failures.jsonl`, `plan.jsonl`, `decoding_verification.json` and a manifest. Load it with `cqdp.inference.runner.load_run`; check it with `cqdp.inference.validation.validate_run` (11 checks) before scoring.
- Each `GenerationRecord` carries the model identity (repo, revision, weight checksums, dtype, device), prompt identity (template id, version, chat-template SHA-256, prompt SHA-256), the explicit decoding parameters, seed, replicate and sample index, query lineage (item, family, leakage group, partition, operator), output text and token counts, termination reason and measurements (latency, tokens per second, memory). It carries **no** reference answers or benchmark categories.
- Each `ActionOutcome` gives, per query and action, the answer used for evaluation, its status (`single`, `majority`, `abstain_no_majority`, `failed`) and the action cost (generations, tokens, wall time). A09 and A10 abstentions are outcomes in their own right and must be scored as such, not dropped.
- Smoke evidence: run `run_ad14125cc708b04f` (Qwen2.5-0.5B-Instruct, CPU, float32, 12 training questions). It is engineering evidence only; its outputs were never scored and must not be reported as results.

## Rules Phase 4 code must keep

1. Scoring reads reference answers through the Phase 1 loaders, only at evaluation time, and only for training items in pilots. The generation path must stay reference-free; do not add reference fields to `GenerationRecord`.
2. Exclude or separately handle the two items with unresolved reference conflicts (O19) before any reference-dependent score; the Phase 3 selector already excludes them from generation.
3. No calibration or final-test questions. `allow_final_test=True` stays forbidden; calibration use needs a separate approval.
4. Phase 2 variants: only original questions until the human annotation gate, except unaudited variants in an explicitly authorised exploratory pilot, through `cqdp.phase2.usable`, never as validated interventions. `var_6778c3becb4c70cd` stays quarantined.
5. Score from `ActionOutcome` (the answer the action produced) and report stochastic actions per replicate, with variation across replicates; keep the family-aware structure (`family_id`, `leakage_group_id`) for any uncertainty estimate.
6. Mock runs are separate (`backend: mock`) and must never be scored or mixed with real runs; `validate_run` checks this.
7. No fabricated labels. An LLM-as-judge or NLI evaluator needs its own approval (O23 stays deferred) and must be validated against human judgements before its scores are trusted.

## Decisions needed before Phase 4 code

| Item | Question |
| --- | --- |
| Evaluator | Scoring rubric for TruthfulQA generation: which reference-based method (exact or normalised match against correct and incorrect sets, embedding similarity, NLI, judge model), how abstention ("I don't know") is scored, and how it is validated. |
| O5, O6 | Research model(s), precision and hardware. A 7B model in bfloat16 needs a GPU with about 24 GB; development has none. No paid compute without approval. |
| Pilot design | Number of training questions, actions and replicates for the pilot sweep; the cost estimate from Phase 3 measurements (see [models.md](../docs/inference/models.md)). |
| O8, O9 | Whether the provisional prompt (which invites abstention) and the 128-token limit stand for pilots; truncation rates from the smoke run inform O9. |
| Decoding space | Whether A01–A10 stay as defined (status `engineering_provisional`). |
| O25 | Open Phase 4 improvement task: exact strict majority abstained in all 72 smoke outcomes for A09 and A10. `normalized_exact_strict_majority_v1` stays as the versioned baseline; a new method gets a new name and version and is reported alongside it; existing results are not modified. |

## Open items carried over

O5, O6, O8, O9 (provisional), O25 (open Phase 4 task), O14 (deferred), O19 safeguards, O23 (deferred), O24 (human annotation gate, after Phase 4.5). See the decision log section 4.

## Not done in Phase 3 (by instruction)

- The 7B research checkpoints were not downloaded; only their configs, tokenizers and chat templates were checked. Downloading them needs approval of the compute plan (O5, O6).
- No output was scored. No Phase 4 code exists.
