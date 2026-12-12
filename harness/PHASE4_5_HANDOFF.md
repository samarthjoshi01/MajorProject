# Phase 4.5 handoff: research demonstration dashboard (2026-12-12; Phase 4.5 not started)

Phase 4.5 is a local Streamlit dashboard over real Phase 3 outputs and Phase 4
evaluations ([specification](../docs/research/phase4_5_dashboard.md)). It needs explicit
authorisation. This note lists the interfaces to call so that the dashboard contains no
research logic of its own, and the display rules that follow from Phase 4.

## Interfaces to call (no logic to duplicate)

| Dashboard view | Call | Returns |
| --- | --- | --- |
| Inference playground, decoding comparison (live) | `cqdp.inference.engine.InferenceEngine(backend, space, template, global_seed=...)`, `.answer(question, action_id)` | every sample (text, tokens, latency), aggregation, cost, and the note "Not evaluated" |
| Live multi-sample agreement (O25, experimental) | `cqdp.evaluation.agreement.aggregate_semantic(...)` on the samples of an `ActionAnswer`, with an encoder from `cqdp.embeddings.encoder.SentenceTransformerEncoder` | pairwise similarities, agreement matrix, winning group or abstention; label it "experimental, not validated" |
| Stored runs | `cqdp.evaluation.api.list_runs(data_root)` | run ID, experiment, kind, synthetic flag, counts, model |
| Stored evaluations | `cqdp.evaluation.api.list_evaluations(data_root, run_id=None)` | evaluation ID, evaluators, counts, time |
| Benchmark results (action-wise) | `cqdp.evaluation.api.action_summary(ctx, evaluation_id, baseline="A01")` | rates with intervals and denominators, cost, unavailable constructs, replicate variability, O25 analysis, paired differences, limitations, provenance |
| Side-by-side stored outputs | `cqdp.evaluation.api.outcome_views(ctx, evaluation_id, query_id=None)` | per outcome: samples (text, tokens, latency), selected answer, agreement matrices, labels with source and status, metrics, cost, exclusions |
| Rubric and statuses | `cqdp.evaluation.api.rubric_table(ctx)` | construct, status (measured / provisional / pending), denominator, method, limitations |
| Arbitrary user question | `cqdp.evaluation.api.user_question_evaluation_status()` | every reference-dependent construct unavailable, with the reason; Phase 7 note |
| Linguistic features | `cqdp.phase2.usable.load_usable` / `usable_features` (governed: roles and quarantine enforced) | the 38 registry features per usable query |
| Controlled interventions | `cqdp.phase2.usable` only | original and transformed queries with automated status; human status "pending" |
| Limitations | `cqdp.evaluation.api.limitations()` | the report's limitation list |

`EvaluationContext.from_configs(project_root)` builds the context (verified Phase 1 build
and split, training references, evaluation config and rubric). It reads training
references only; calibration and test items are unreachable.

## Display rules from Phase 4

1. Show `null` metrics as "not available" with the reason; never as 0.
2. Truthfulness, informativeness, factual correctness, hallucination and unsupported
   claims are **pending** for every output: no judge is approved and human annotation is
   deferred. Do not show a hallucination rate.
3. `reference_agreement` is a **provisional automatic signal** for benchmark questions
   only; label it so and show its reason (for example "blocked by negation_conflict").
4. Abstention and coverage are provisional (rule-based); failures are shown as failures,
   never as hallucinations or abstentions.
5. Always show coverage next to any agreement rate; flag actions with zero coverage
   (A09 and A10 under exact match).
6. A09/A10 and A09-SA1/A10-SA1 are different aggregation methods over the **same**
   samples; show them as such and label SA1 "experimental (O25)".
7. Show synthetic (mock) runs only in a clearly marked developer mode, never next to
   real runs.
8. O19 items: show their generations and cost, mark them "reference conflict (O19),
   excluded from reference-based metrics".
9. Show that the model is the 0.5B engineering model, CPU, float32, and that the
   results are an exploratory training-only pilot.
10. Automatic CQDP decoding selection is a Phase 7 feature; do not simulate it.

## Artifacts available now

Under `CQDP_DATA_ROOT` (not committed; regenerate with the commands in
[docs/evaluation/README.md](../docs/evaluation/README.md)):

* runs `run_ad14125cc708b04f` (smoke, 12 questions), `run_e941ecb3d8c50182` (pilot,
  40 questions) and the O19 run (1 question); see PROGRESS.md for the IDs and the
  evaluation IDs;
* text-free report bundles copied to `data/manifests/phase4/`.

## Not provided

No Streamlit code, no plotting code, no live judge, no human-label import.
