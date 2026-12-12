# Phase 4.5 handoff: research demonstration dashboard (2026-12-12)

> **Update, 2026-12-12:** Phase 4.5 is implemented as the React and FastAPI
> [CQDP Research Studio](../docs/dashboard/README.md) on `phase-45-research-studio`
> (engineering approved and merged into `main` on 2026-12-12, merge `5cda3dd`; see
> [PHASE45_ACCEPTANCE.md](../docs/dashboard/PHASE45_ACCEPTANCE.md)). Streamlit was replaced by the owner's specification. The interfaces and
> display rules below are what the Studio follows. The next milestone is described in the
> [human-validation handoff](HUMAN_VALIDATION_HANDOFF.md).

Phase 4 is merged into `main` as `ca455a5` (pull request 6). Build the dashboard on
`main`; restore the data root from the backup below instead of regenerating. The
remaining pilot generations are deferred and must not be resumed without authorisation.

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

| Artifact | ID | Notes |
| --- | --- | --- |
| Smoke run (12 questions) | `run_ad14125cc708b04f` | **regenerated** 2026-12-12; texts not provably identical to the lost originals |
| Smoke evaluation | `eva_587e3048c70980f8` | 16/16 checks |
| Completed pilot set (17 questions) | `run_856e862e4fe29f3f` (`phase4-pilot-completed-qwen05-v1`) | finalised from the cache, no new inference |
| Completed-set evaluation | `eva_1c5681afa642f791` | 16/16 checks; use this as the dashboard's default benchmark view |
| Partial pilot states | `run_eca914e8a7535f67.partial` (30 questions, 789/1,380), `run_e941ecb3d8c50182.partial` (40-question attempt) | resumable; never show as results |
| Generation cache | `generations/cache` (789 entries) | lets the dashboard re-display without inference |

Text-free report bundles are committed under `data/manifests/phase4/`; results and
limitations are summarised in [docs/evaluation/pilot_results.md](../docs/evaluation/pilot_results.md).

## Restoring the artifacts without repeating inference

The data root is not in Git (it holds benchmark questions and generated answers). A
checksummed backup is stored in the project's files, outside the execution container:

```text
CQDP/phase4/cqdp_phase1-4_data_20261212.tar.gz          data root without model weights
CQDP/phase4/cqdp_phase1-4_data_20261212.tar.gz.sha256
CQDP/phase4/RESTORE.md                                  the steps below, with checksums
CQDP/phase4/majorproject-phase4.bundle                  Git bundle of the Phase 4 branch
```

Steps (Linux/macOS shell; the archive's top-level folder is `cqdp-data/`):

```bash
sha256sum -c cqdp_phase1-4_data_20261212.tar.gz.sha256
mkdir -p ~/cqdp && tar -xzf cqdp_phase1-4_data_20261212.tar.gz -C ~/cqdp
export CQDP_DATA_ROOT=~/cqdp/cqdp-data
git clone <repository> && cd majorproject && git checkout main   # Phase 4 merged as ca455a5
uv sync --locked --extra nlp --extra embeddings --extra inference
uv run cqdp resources fetch            # re-downloads spaCy model and MiniLM, verified by checksum
uv run cqdp models fetch               # re-downloads Qwen2.5-0.5B-Instruct (about 1 GB), verified
uv run cqdp data validate
uv run cqdp inference validate --experiment configs/experiments/phase3_smoke_qwen05_v1.yaml
uv run cqdp inference validate --experiment configs/experiments/phase4_pilot_completed_qwen05_v1.yaml
uv run cqdp evaluation validate --evaluation eva_587e3048c70980f8
uv run cqdp evaluation validate --evaluation eva_1c5681afa642f791
```

Model weights are excluded because they are re-fetchable at pinned revisions and verified
by the committed resource manifests (copies of the `resource_manifest.json` files are in
the archive). Evaluation, reports and the dashboard need only the MiniLM encoder; the
Qwen weights are needed only for live generation. Re-running
`cqdp inference run --experiment <config>` on a restored root reports every draw as a
cache hit and executes nothing.

## Not provided

No Streamlit code, no plotting code, no live judge, no human-label import.
