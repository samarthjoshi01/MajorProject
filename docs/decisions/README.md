# Decision log

Decisions come from the 2026-12-10 review of the initial architecture and Phase 0 plan by Samarth joshi. Each entry has one status:

- **Approved**: confirmed in the review.
- **Provisional**: recorded from the review, but needs final research approval before the phase that uses it.
- **Open**: not decided yet; the plan's recommendation is noted only for reference.
- **Implemented, pending review**: built in a phase as instructed or as the implementer's documented choice, waiting for independent review of that phase.

Research rules for later phases are recorded here and implemented only in the phase named for them. Architecture decision records (ADRs) for implemented work are numbered files in this folder: [ADR 0001](0001-phase0-foundation.md) covers Phase 0 and [ADR 0002](0002-phase1-dataset-engineering.md) covers Phase 1.

## 1. Approved and implemented in Phase 0

| ID | Decision |
| --- | --- |
| A1 (plan D17) | Python 3.11; uv with `uv.lock`; `src/cqdp` layout; Pydantic 2 and PyYAML; argparse CLI; pytest and pytest-cov; Ruff; mypy; GitHub Actions on Ubuntu and Windows; private Git repository; local-first development where workspace access is available. |
| A2 | The overall architecture direction and the Phase 0 plan, subject to the corrections in this log. |
| A3 | Scope discipline: research first; no unnecessary abstractions, placeholder modules or unimplemented CLI commands. Measured outcomes are kept separate from synthetic fixtures and hypothetical illustrations. |
| A4 | Configuration and environment reports must not leak credentials or sensitive machine information. Portable logical configuration paths are kept separate from machine-specific runtime data directories. |
| A5 | Phase 0 installs only lightweight dependencies: no PyTorch, Transformers, spaCy or other heavy ML libraries, no dataset or model downloads, no paid APIs, no GPU. |

## 1b. Implemented in Phase 1, pending review

Phase 1 was authorised by the Phase 1 instructions of 2026-12-10. Items marked *instructed* follow those instructions directly; the others are implementation choices made within them and documented in [ADR 0002](0002-phase1-dataset-engineering.md) and `docs/data/`.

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
| R10 | **Literature and novelty audit** runs as an early parallel research task during Phases 0 and 1, not at Phase 8. It pays particular attention to Learning Adaptive LLM Decoding and other prompt-conditioned inference policies. No novelty is claimed before the audit and the experiments. | Now |

## 3. Provisional (needs final research approval)

### P1. Hypotheses (before any confirmatory experiment)

- **H1:** Query characteristics interact with decoding actions on factuality and answer quality.
- **H2a:** Query-conditioned response surfaces improve prediction over action-only models.
- **H2b:** CQDP reduces expected policy regret against strong query-agnostic baselines.
- **H3:** CQDP improves the factuality-quality trade-off at matched compute.
- **H4a:** Interpretable linguistic features provide incremental value beyond semantic embeddings.
- **H4b:** CQDP retains measurable benefits under cross-dataset and cross-model distribution shifts.

### P2. Partition roles and split (finalise before Phase 1 implementation)

Provisional split: 60/20/20 of deduplicated families into train, calibration and test.

| Partition | Role |
| --- | --- |
| Train (60%) | Fits surrogate models. Development (model selection and tuning) happens by grouped cross-validation inside train; there is no separate development partition. |
| Development | Not a separate partition: the held-out folds of grouped cross-validation within train. |
| Calibration (20%) | Fits risk calibration and selects thresholds only; never used to fit surrogates. |
| Test (20%) | Read once, after the protocol is frozen (gate G4). |

Families, not variants or generations, are the unit of splitting, and splits are fixed before any variant is generated.

Phase 1 implemented this split as the Phase 1 instructions specified, with the leakage group (whole families plus their near-duplicate candidates) as the unit, which is stricter than families alone (B7, [split protocol](../data/split_protocol.md)). Ratios and roles are unchanged. P2 stays provisional until the Phase 1 review confirms it.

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
| O1 | **Repository visibility.** A1 approves a private repository, but the remote provided (`samarthjoshi01/MajorProject`) was described as public. Nothing has been pushed. Until it is private, the source PDFs stay untracked. | Any push |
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
| O16 | **Human review of the 145 near-duplicate candidate pairs.** Until pairs are reviewed, every family is a single item. Recording decisions creates a new build and requires a new split, so review must finish before variants exist. | Phase 2 |
| O17 | **Candidate-item balance of the fixed-seed split.** Items with a near-duplicate candidate are 23.6% of train, 19.4% of calibration and 11.8% of test. Accept as is, or adopt a new split protocol that also balances group size ([split protocol](../data/split_protocol.md)). | Phase 2 |
| O18 | **Privacy review before any public release.** The three Phase 0 commit messages contain a Claude session link, and this log names the reviewer. Removing the links needs a history rewrite, which has not been authorised. Phase 1 commits carry no session link. | O15, or any change of visibility |
