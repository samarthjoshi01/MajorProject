# Phase 4 evaluation: implementation and architecture

Status: Phase 4 engineering conditionally approved and merged (`ca455a5`, 2026-12-12). Preliminary,
exploratory, training-only; not confirmatory. See the [rubric](rubric.md), the
[evaluator specifications](evaluators.md), [O19 and O25](o19_o25.md),
[pilot results and reliability findings](pilot_results.md) and
[ADR 0007](../decisions/0007-phase4-evaluation.md).

## Data flow

```text
Phase 3 run (immutable)          Phase 1 build + split (verified)
  generations.jsonl                 training records only
  outcomes.jsonl          ──join by item_id──▶ ReferenceStore (O19 status per item)
        │                                         │
        ▼                                         ▼
  validate_run (12 checks) ──▶ evaluate_run ──▶ EvaluationRecord per outcome
                                   │            (+ O25 VariantOutcome re-aggregations)
                                   ▼
        <data root>/evaluations/<run_id>/<evaluation_id>/
            evaluations.jsonl   variants.jsonl   manifest.json
                                   │
                    summarize / compare / build_report
                                   ▼
        <data root>/manifests/phase4/<experiment>/<evaluation_id>/<report_id>/
            evaluation_report.json   evaluation_report.md   (text-free)
```

* The run is never modified; the generation path stays reference-free.
* The evaluation ID is a hash of the run content hash, the evaluation configuration and
  rubric hash, the reference fingerprint and the evaluator identities (including the
  encoder ID). A new evaluator version or threshold gives a new evaluation directory next
  to the old one, without rerunning inference.
* Evaluation records hold identifiers, labels, numeric signals and cost, and no question,
  answer or reference text. They are stored apart from Phase 2 features and are never a
  policy input (`cqdp.features.policy` forbids label, reference and hallucination names).
* Aggregation-variant timings (measured at evaluation time) are kept in the manifest's
  volatile section, so the content hash stays deterministic.

## Modules (`src/cqdp/evaluation/`)

| Module | Role |
| --- | --- |
| `config.py` | Strict, versioned rubric, evaluation and judge-candidate configs |
| `text.py` | Normalisation, tokens, numbers, negation, abstention patterns, F1, ROUGE-L |
| `references.py` | Training-only reference store; O19 status |
| `lexical.py` | `reference-lexical` v1 |
| `semantic.py` | `reference-minilm` v1 and the provisional agreement label |
| `agreement.py` | O25 `semantic_agreement_strict_majority_v1` |
| `judge.py` | Judge interface, prompt format, parsing, approval gate |
| `schemas.py` | `EvaluationRecord`, `VariantOutcome` |
| `pipeline.py` | `evaluate_run`, artifact writing and loading |
| `metrics.py` | Action-wise rates, cluster bootstrap, paired comparisons, cost, replicate variability |
| `validation.py` | 15 offline checks (plus the judge-configuration check in the CLI) |
| `reporting.py` | Text-free JSON and Markdown reports, O25 analysis |
| `api.py` | Public interface for Phase 4.5 |
| `commands.py` | `cqdp evaluation run | validate | report | compare` |

## Commands

```bash
uv sync --locked --extra nlp --extra embeddings --extra inference
uv run cqdp resources fetch                      # MiniLM encoder (if not present)
uv run cqdp inference run --experiment configs/experiments/phase4_pilot_completed_qwen05_v1.yaml  # cache only
uv run cqdp evaluation run --run <run_id>        # never reruns inference
uv run cqdp evaluation validate --evaluation <evaluation_id>
uv run cqdp evaluation report --evaluation <evaluation_id> [--baseline A01]
uv run cqdp evaluation compare --evaluation <evaluation_id> --baseline A01 [--actions A09 A09-SA1]
```

All evaluation commands run offline. Exit codes: 0 success, 1 failed check or missing
artifact, 2 invalid input or configuration.

## Validation checks (`cqdp evaluation validate`)

`evaluation_artifact_integrity`, `source_run_valid` (the 12 Phase 3 checks without the
cache scan), `source_run_unchanged`, `evaluation_id_recomputed`, `configuration_matches`,
`references_match`, `every_outcome_evaluated_once`, `variants_reuse_base_samples`,
`reference_join_by_item_id`, `training_partition_only`, `o19_conflicts_excluded`,
`no_unsupported_labels`, `records_text_free`, `synthetic_separation`,
`metric_denominators`, and in the CLI `judge_configuration`.

## Phase 4.5 interface

See [harness/PHASE4_5_HANDOFF.md](../../harness/PHASE4_5_HANDOFF.md). In short:
`EvaluationContext.from_configs()`, `list_runs`, `list_evaluations`, `action_summary`,
`outcome_views`, `rubric_table`, `user_question_evaluation_status`, `limitations`, plus
the Phase 3 `InferenceEngine` for live generation and `cqdp.phase2.usable` for features.

## Tests

`tests/test_evaluation_evaluators.py`, `test_evaluation_agreement.py`,
`test_evaluation_pipeline.py`, `test_evaluation_cli.py`, `test_evaluation_scope.py`.
All use SYNTHETIC references, a fake bag-of-words encoder and MOCK-backend runs; none of
their numbers is a research result. Real results come only from the CLI runs recorded in
`harness/PROGRESS.md`.
