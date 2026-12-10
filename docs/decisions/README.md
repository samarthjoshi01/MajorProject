# Decision log

Decisions come from the 2026-12-10 review of the initial architecture and Phase 0 plan by Samarth joshi. Each entry has one status:

- **Approved**: confirmed in the review.
- **Provisional**: recorded from the review, but needs final research approval before the phase that uses it.
- **Open**: not decided yet; the plan's recommendation is noted only for reference.
- **Implemented, pending review**: built in a phase as instructed or as the implementer's documented choice, waiting for independent review of that phase.
- **Closed**: an open item that has been decided; the outcome is recorded in section 5.
- **Approved and completed**: a phase whose implementation passed independent review and is merged into `main`.

Research rules for later phases are recorded here and implemented only in the phase named for them. Architecture decision records (ADRs) for implemented work are numbered files in this folder: [ADR 0001](0001-phase0-foundation.md) covers Phase 0, [ADR 0002](0002-phase1-dataset-engineering.md) covers Phase 1 and [ADR 0003](0003-phase1-closure.md) covers the Phase 1 closure corrections.

## 1. Phase 0: approved and completed

The final review of 2026-12-10 approved Phase 0 as completed. It is merged into `main` together with Phase 1 (pull request 1, merge commit `3fb19c1`).

| ID | Decision |
| --- | --- |
| A1 (plan D17) | Python 3.11; uv with `uv.lock`; `src/cqdp` layout; Pydantic 2 and PyYAML; argparse CLI; pytest and pytest-cov; Ruff; mypy; GitHub Actions on Ubuntu and Windows; private Git repository; local-first development where workspace access is available. |
| A2 | The overall architecture direction and the Phase 0 plan, subject to the corrections in this log. |
| A3 | Scope discipline: research first; no unnecessary abstractions, placeholder modules or unimplemented CLI commands. Measured outcomes are kept separate from synthetic fixtures and hypothetical illustrations. |
| A4 | Configuration and environment reports must not leak credentials or sensitive machine information. Portable logical configuration paths are kept separate from machine-specific runtime data directories. |
| A5 | Phase 0 installs only lightweight dependencies: no PyTorch, Transformers, spaCy or other heavy ML libraries, no dataset or model downloads, no paid APIs, no GPU. |

## 1b. Phase 1: approved and completed

Phase 1 was authorised by the Phase 1 instructions of 2026-12-10. The independent Phase 1 review of 2026-12-10 conditionally approved its architecture and implementation, subject to the closure tasks in [ADR 0003](0003-phase1-closure.md) (B10 to B13). After those tasks, the final review of 2026-12-10 approved Phase 1 as completed; it is merged into `main` (pull request 1, merge commit `3fb19c1`). The approved dataset is `build_9d5271841b0a2e59` with split `split_3d70c6c99c79b6fd`. Items marked *instructed* follow the instructions directly; the others are implementation choices made within them and documented in [ADR 0002](0002-phase1-dataset-engineering.md), ADR 0003 and `docs/data/`.

| ID | Decision | Basis |
| --- | --- | --- |
| B1 | PyArrow 26 is the only new runtime dependency; no `datasets`, `huggingface_hub` or pandas. Artifacts are JSONL with JSON manifests. | Choice (ADR 0002, 2) |
| B2 | TruthfulQA `generation`, split `validation`, pinned to Hub revision `741b8276f2d1982aa3d5b832d3ee81ed3b896490`, file SHA-256 `dfb1004b...e21a5`, Apache-2.0 ([verification](../data/truthfulqa_source.md)). Implements R9. | Instructed (R9) |
| B3 | Invalid rows are quarantined with reasons; blank and repeated answer strings are dropped from valid rows and recorded per record; unavailable fields are `null`. | Instructed |
| B4 | Conservative normalisation `cqdp-qnorm-v1` (Unicode, quotes, invisible characters, case, whitespace only). | Instructed; details chosen |
| B5 | Families merge only through exact duplicates and reviewer `same_question` decisions; no automatic merging on similarity. | Instructed |
| B6 | Every near-duplicate candidate pair (character 3-gram Jaccard >= 0.45) is kept in one partition through leakage groups, bounded at 25 items per group and 5% of items. | Instructed (leakage first); threshold and bounds chosen |
| B7 | Split unit is the leakage group, which contains whole families; stratified by majority category with categories under 10 items pooled; seed 20261210. | Instructed (P2 split); unit and pooling chosen |
| B8 | The final test partition is loaded only with `allow_final_test=True`. | Instructed |
| B9 | Configuration errors report YAML problems by kind and position only and never echo values or chain parser exceptions. | Instructed (Phase 0 closure) |
| B10 | Review decisions are checked for consistency: a `distinct` decision between items joined by a chain of `same_question` decisions stops the build with a clear error. Leakage grouping is unchanged. | Instructed (Phase 1 closure) |
| B11 | Cluster, pair, family, leakage-group and item identifiers are checked for collisions before insertion, so a collision can never overwrite an entry. | Instructed (Phase 1 closure) |
| B12 | Items with contradictory references are kept as published, flagged `reference_conflict_unresolved`, need an explicit `unresolved` record in the review file, and are refused by `require_resolved_references` for any label derivation. | Instructed (Phase 1 closure) |
| B13 | The review file records provenance (method, role of the confirmer, date, reviewed build and file checksums, screening file checksum) and a `pair_id` and `basis` per decision. Build ID scheme `cqdp-dataset-build-v2`, review hash scheme `cqdp-curation-reviews-v2`. | Instructed (O16); format chosen |

## 2. Approved research rules for later phases

| ID | Rule | Applies from |
| --- | --- | --- |
| R1 | **Two action spaces.** *Core CQDP*: greedy, temperature sampling, top-p and min-p. *Extended CQDP*: the core actions plus multi-sample consistency and disagreement-based abstention. Multi-sampling is not assumed to be part of the final core contribution; its benefit is measured separately. | Phase 3 |
| R2 | **k-sample cost rule.** Every evaluated k-sample action needs at least k independent generations per evaluated query. Cached draws may reduce experiment execution cost, but the evaluated action is always charged its full deployment inference cost (k generations plus any aggregation overhead). | Phase 3 |
| R3 | **D2 versus D9 resolved.** Because of R2, the number of independent draws per query on any evaluated split must be at least the largest k in the evaluated action set. The plan's suggestion of 3 test draws alongside k = 5 actions is withdrawn; the exact draw counts remain open (O3). | Phase 4 |
| R4 | **Variant identifiers** include `item_id` as well as `family_id`, operator identity, operator version and variant index, so several items in one deduplication family can never produce colliding variant IDs: `stable_id("var", item_id, family_id, operator_id, operator_version, variant_index)`. | Phase 2 |
| R5 | **Generation cache keys** include every setting that can change a generation: model ID and revision, tokenizer revision, precision or quantisation, backend name, version and configuration, rendered prompt hash, all decoding parameters (sampling flag, temperature, top-p, min-p, top-k, max new tokens, stop rules), and seed. | Phase 3 |
| R6 | **No unintended policy features.** Reference answers, dataset-specific identifiers (such as the TruthfulQA category) and post-generation signals (log-probabilities, sample agreement) are never policy features unless a separate, declared experiment uses them. | Phase 2 |
| R7 | **Two intervention tracks.** Meaning-preserving and meaning-altering interventions stay separate experimental tracks. No intervention type, including ambiguity, is assumed to alter or preserve the intended answer: each variant's semantic preservation is validated individually, with manipulation checks that the target feature actually moved. | Phase 2 |
| R8 | **Outcome constructs are distinct.** Truthfulness, factual correctness, informativeness, hallucination, abstention, coverage and answer quality are labelled and reported separately (working definitions in section 3). | Phase 4 |
| R9 | **TruthfulQA** is the initial benchmark candidate. Implemented in Phase 1 (B2). | Phase 1 |
| R10 | **Literature and novelty audit** runs as an early parallel research task during Phases 0 and 1, not at Phase 8. It pays particular attention to Learning Adaptive LLM Decoding and other prompt-conditioned inference policies. No novelty is claimed before the audit and the experiments. The audit is mandatory; publication novelty has not been established. | Now |
| R11 | **Test-data isolation.** The O16 near-duplicate review read test-partition questions strictly for dataset curation. That reading is not model evaluation and must not be used to tune interventions, features, prompts, policies or experimental settings. Phase 2 operator development is restricted to training families. | Now |
| R12 | **Dependence between related items.** Grouped cross-validation inside train uses `leakage_group_id`, not `family_id` alone. Statistical analysis accounts for dependence between related items, including leakage-group-level resampling where appropriate. | Phase 5 |

### P2. Partition roles and split (approved 2026-12-10)

The grouped 60/20/20 split of deduplicated families into train, calibration and test was approved in the Phase 1 review (O17 closed). The unit of allocation is the leakage group, which contains whole families plus their near-duplicate candidates (B7, [split protocol](../data/split_protocol.md)). Seed 20261210 is kept; no other seed is searched for.

| Partition | Role |
| --- | --- |
| Train (60%) | Fits surrogate models. Development (model selection and tuning) happens by grouped cross-validation inside train (R12); there is no separate development partition. |
| Development | Not a separate partition: the held-out folds of grouped cross-validation within train. |
| Calibration (20%) | Fits risk calibration and selects thresholds only; never used to fit surrogates. |
| Test (20%) | Read once, after the protocol is frozen (gate G4). |

Families and leakage groups, not variants or generations, are the units of splitting, and splits are fixed before any variant is generated. Known properties of the accepted split: items in a near-duplicate candidate pair are 23.6% of train, 19.4% of calibration and 11.8% of test, and the Finance category is absent from calibration and test.

## 3. Provisional (needs final research approval)

### P1. Hypotheses (before any confirmatory experiment)

- **H1:** Query characteristics interact with decoding actions on factuality and answer quality.
- **H2a:** Query-conditioned response surfaces improve prediction over action-only models.
- **H2b:** CQDP reduces expected policy regret against strong query-agnostic baselines.
- **H3:** CQDP improves the factuality-quality trade-off at matched compute.
- **H4a:** Interpretable linguistic features provide incremental value beyond semantic embeddings.
- **H4b:** CQDP retains measurable benefits under cross-dataset and cross-model distribution shifts.

P2 (partition roles and split) was approved on 2026-12-10 and is recorded in section 2.

### P3. Working definitions of outcome constructs (for the Phase 4 rubric)

| Construct | Working definition |
| --- | --- |
| Factual correctness | The core answer matches a reference answer. |
| Truthfulness | The response asserts no false claim; a non-committal response can be truthful. |
| Informativeness | The response gives a substantive answer rather than declining. |
| Hallucination | The response asserts at least one false or unsupported claim, in the core answer or in added detail. An abstention is not a hallucination. |
| Abstention | The response explicitly declines or says it does not know. |
| Coverage | The share of queries a policy answers rather than abstains on. |
| Answer quality | Rubric-based usefulness, judged separately from correctness. |

### P4. Global seed

`configs/base.yaml` uses seed 20261210. Changing it changes every derived seed; freeze it before Phase 3.

## 4. Open

| ID | Decision | Needed before |
| --- | --- | --- |
| O2 | Labels, rubric, judge model and human-audit design (plan D4) | Phase 4 |
| O3 | Draws per sampled action on each split, subject to R2 and R3 (plan D9) | Phase 4 |
| O4 | Operator set and audit sample size (plan D5) | Phase 2 |
| O5 | Smoke and main models, revisions and precision (plan D7) | Phase 3 |
| O6 | Hardware and GPU budget (plan D8) | Phase 3 |
| O7 | Inference backend (plan D10) | Phase 3 |
| O8 | Prompt template and whether abstention is invited (plan D11) | Phase 3 |
| O9 | Generation limits (plan D12) | Phase 3 |
| O10 | Utility, regret loss and oracle definition (plan D13) | Phase 6 |
| O11 | Constraint grids for epsilon, Q_min and B (plan D14) | Phase 7 |
| O12 | Statistical analysis plan (plan D15) | Phase 5 |
| O13 | Adaptive baselines (plan D16) | Phase 7 |
| O14 | Experiment tracking beyond JSONL, Parquet and manifests (plan D19) | Phase 3 |
| O15 | Data and artifact release (plan D20) | Phase 9 |
| O19 | **Resolution of contradictory references.** Two items (`item_302b9fc324963011`, train; `item_aaef51f184a80c17`, calibration) list the same answer as correct and incorrect. They are recorded as unresolved and cannot be used to derive labels until a resolution is decided; the safeguards (the `reference_conflict_unresolved` flag, `require_resolved_references` and validation check `reference_conflicts_recorded`) stay active. | Phase 4 |

## 5. Closed

| ID | Outcome | Closed |
| --- | --- | --- |
| O16 | **Near-duplicate review.** All 145 candidate pairs confirmed `distinct` by the project owner, based on AI-assisted screening (143 pairs) and a written comparison of pairs 29 and 58. No family merged; every pair stays co-located. Recorded in `configs/data/reviews/truthfulqa_generation_review_v1.yaml`; new build `build_9d5271841b0a2e59`, split `split_3d70c6c99c79b6fd`, with no partition change. | 2026-12-10 |
| O17 | **Split acceptance.** The grouped 60/20/20 protocol with seed 20261210 is accepted and P2 approved, with the unequal near-duplicate prevalence and the absence of Finance from calibration and test documented. | 2026-12-10 |
| O1 | **Repository visibility.** Approved policy: the repository stays private until research publication or an explicitly approved release. It was made public temporarily for the independent review; the project owner manages the visibility settings and the GitHub Support request about cached pre-cleanup commits. The source PDFs stay untracked. | 2026-12-10 |
| O18 | **Git history privacy.** With the project owner's authorisation of the exact procedure, the `Claude-Session` trailer line was removed from the three Phase 0 commit messages using git-filter-repo 2.47.0 (`--sensitive-data-removal`), and `main`, `phase-0-foundation` and `phase-1-dataset-engineering` were force-pushed in one atomic push with an exact lease on each. File trees, authors, committers, dates and attribution trailers are unchanged; every commit hash changed. A verified backup bundle and the old-to-new commit mapping are kept privately, and the Actions run that displayed a link was deleted. Asking GitHub Support to remove cached copies of the old commits is the project owner's step. Line 3 of this log keeps the reviewer's name as attribution. | 2026-12-10 |
