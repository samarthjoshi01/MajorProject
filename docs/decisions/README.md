# Decision log

Decisions come from the 2026-12-10 review of the initial architecture and Phase 0 plan by Samarth joshi. Each entry has one status:

- **Approved**: confirmed in the review.
- **Provisional**: recorded from the review, but needs final research approval before the phase that uses it.
- **Open**: not decided yet; the plan's recommendation is noted only for reference.
- **Implemented, pending review**: built in a phase as instructed or as the implementer's documented choice, waiting for independent review of that phase.
- **Closed**: an open item that has been decided; the outcome is recorded in section 5.
- **Approved and completed**: a phase whose implementation passed independent review and is merged into `main`.

Research rules for later phases are recorded here and implemented only in the phase named for them. Architecture decision records (ADRs) for implemented work are numbered files in this folder: [ADR 0001](0001-phase0-foundation.md) covers Phase 0, [ADR 0002](0002-phase1-dataset-engineering.md) covers Phase 1, [ADR 0003](0003-phase1-closure.md) covers the Phase 1 closure corrections and [ADR 0004](0004-phase2-interventions-and-features.md) covers Phase 2 and [ADR 0005](0005-phase2-closure.md) covers the Phase 2 closure tasks and [ADR 0006](0006-phase3-inference-engine.md) covers Phase 3.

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

## 1c. Phase 2: engineering approved and merged, scientific acceptance pending

Phase 2 (controlled query interventions and linguistic feature extraction) was authorised by the Phase 2 instructions of 2026-12-10. The independent Phase 2 review of 2026-12-10 conditionally approved the engineering and set the closure tasks recorded in section 1d ([ADR 0005](0005-phase2-closure.md)). The independent review of the closure report **approved the engineering for merging**. Pull request 2 was merged into `main` with a regular merge commit, `544b00898709337730306a4b8b73756aeaea91fc` (parents `437e885` and the approved head `9f4015f`), after all four CI jobs passed on that head. **Scientific acceptance is pending**: no human annotation exists, so no operator is accepted. Items marked *instructed* follow the instructions directly; the others are implementation choices documented in [ADR 0004](0004-phase2-interventions-and-features.md).

| ID | Decision | Basis |
| --- | --- | --- |
| C1 | **Dependencies.** Core runtime dependencies stay PyArrow, Pydantic and PyYAML. An optional `nlp` extra adds spaCy 3.8.x, wordfreq 3.1.x and NumPy. The spaCy model `en_core_web_sm` 3.8.0 is a pinned resource (wheel SHA-256 `1932429d...fb85`), not a locked package. An optional `embeddings` extra (added in the closure, D6) locks CPU-only PyTorch, Transformers and Sentence Transformers. No CUDA, generative-model, LLM-framework or vector-database package is locked; a test enforces this. | Instructed (dependency policy); versions chosen |
| C2 | **Resources.** `cqdp resources fetch` is the only Phase 2 command that uses the network. It downloads the pinned spaCy wheel and 11 files of `sentence-transformers/all-MiniLM-L6-v2` at revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` (safetensors weights only), accepting each only if its size and SHA-256 match. Every other command runs offline from the verified copies. `trust_remote_code` is off. ([resources](../research/phase2_resources.md)) | Instructed; file selection chosen |
| C3 | **Feature registry** `cqdp-query-features-v1`: 38 features in 10 groups, 15 of them marked heuristic proxies. The extractor receives query text and its own configuration only. Unavailable values are `null` with a reason, never 0. Feature rows and lineage metadata are stored in separate files. No transformation delta is a policy feature. Four representations: explicit, embedding, combined and none. ([registry](../features/feature_registry.md)) | Instructed; feature definitions chosen |
| C4 | **Initial operator set (O4).** ORIGINAL v1, MP01 v3, MP02 v1, MP03 v1, MP04 v2 (primary, meaning-preserving) and MA01 v2, MA02 v2 (secondary, meaning-altering, exploratory). Deterministic rules on a spaCy parse; no LLM or API; at most one candidate per item and operator; explicit inapplicability reasons. MA variants never inherit references and never enter the primary dataset. ([operators](../interventions/operators.md)) | Instructed (O4); rules chosen |
| C5 | **Intervention records** `cqdp-intervention-record-v1`, variant IDs per R4, collision checks before insertion, seven validation states of which the two human states can only be set from imported annotations. The intervention set ID covers the dataset, split, sample, operator configuration, lexicon, analyser identity and the hash of every operator specification (`cqdp-intervention-set-v2`). | Instructed (R4); scheme chosen |
| C6 | **Automated checks.** Semantic checks `cqdp-semantic-checks-v2` per operator; manipulation checks on re-extracted features with leakage-group cluster-bootstrap intervals (2,000 resamples); an answer-leakage audit (`cqdp-answer-leakage-audit-v1`) that is separate from generation and is the only intervention component that reads references. A confirmed injection (a whole reference answer newly present) rejects the variant; a suspected injection goes to reference-assisted human adjudication. Automated checks can reject a candidate but never accept one. | Instructed; thresholds chosen |
| C7 | **Training only (R11).** Generation, features, checks and audit export run on the 40-item pilot (one item per leakage group) or the whole training partition. The CLI offers no other partition and never sets `allow_final_test`. Calibration and test questions were not transformed. | Instructed (R11) |
| C8 | **Full human audit plan** `audit_v1` (kept for later expansion; the active plan is the preliminary one, D8): up to 140 accepted and 30 rejected candidates per MP operator, up to 50 per MA operator, one per leakage group first; at least 20% dual annotation. Targets fixed before annotation: semantic precision >= 0.90 with a 95% Wilson lower bound >= 0.85, manipulation success >= 0.90, no confirmed leakage. Blind review sheets with empty decision columns; reference answers appear only in the separate leakage adjudication sheet. Import requires a reviewer code, a role and an explicit attestation of human review; agreement and kappa are computed only from imported annotations. ([annotation guide](../interventions/annotation_guide.md)) | Instructed; sheet format chosen |
| C9 | **Frozen embeddings.** MiniLM on CPU, eval mode, gradients disabled, mean pooling then L2 normalisation (from the model's own module configuration), maximum 256 word pieces with truncation recorded per query, finite and repeatability checks. Run on real data in the closure (D6): pilot and training embeddings verified. | Instructed; completed in closure |
| C10 | **Operator refinement on training data.** Pilot iteration 1 (training pilot items only) found four failure modes; MP01, MP04, MA01 and MA02 were revised with version bumps, and MP01 again (v3) after a synthetic unit test exposed a misparse. All revisions are recorded in ADR 0004 and the operator specifications. | Instructed (R11 allows training-only development) |

## 1d. Phase 2 closure decisions (2026-12-10)

From the project owner's Phase 2 independent review and closure instructions of 2026-12-10. Implemented as described in [ADR 0005](0005-phase2-closure.md); the engineering was approved and merged on 2026-12-10 (section 1c). Scientific acceptance stays pending wherever human validation is missing.

| ID | Decision | Status |
| --- | --- | --- |
| D1 | **MP01 v3 is retained as an increase-only syntactic intervention.** Documentation that described both directions (the R10 audit's traceability table) is corrected. | Implemented |
| D2 | **MP02 is retained as a primary operator candidate.** | Implemented |
| D3 | **MP03 and MP04 are exploratory operators** because of limited applicability (7 and 10 eligible training items). They are not pooled and their candidate counts are not artificially increased. | Implemented |
| D4 | **MA01 and MA02 stay a separate exploratory robustness track.** | Implemented |
| D5 | **All 38 raw linguistic features are retained.** Redundancy removal and feature selection are deferred to Phase 6, using training-only procedures. | Implemented (deferred work recorded) |
| D6 | **O22 resolved.** CPU PyTorch 2.15.0+cpu from the official PyTorch CPU index, Transformers 5.27.0 and Sentence Transformers 5.7.0 are locked in an `embeddings` extra. Real MiniLM embeddings for the pilot (`emb_bc84e5c319ddedec`) and training set (`emb_25bc12410816bb7a`) pass 384 dimensions, finite values, L2 normalisation, full repeatability and complete query coverage. | Completed |
| D7 | **Local Windows instructions** for reproducing the embedding run are in [phase2_resources.md](../research/phase2_resources.md). No synthetic embedding stands in for a real output. | Completed |
| D8 | **Preliminary human audit** (`audit_preliminary_v1`, export `aus_f26ef6be81db3a73`): 20 random automated-pass candidates each for MP01 and MP02 (items outside the pilot first; none came from the pilot), all 7 MP03 and all 10 MP04 candidates, every flagged case in its own stratum, and a 20% dual subset per stratum (62 rows, 14 dual). | Exported; annotation not started |
| D9 | **The full audit package** (`aus_ffbc56bb2f4174be`, 312 rows) is preserved unchanged for later expansion. The preliminary audit is preliminary validation only and cannot establish the full plan's Wilson lower-bound requirement (n = 20 cannot reach 0.85 even at 100%). | Implemented |
| D10 | **LLM-assisted semantic review is not implemented**: no approved backend is available and paid APIs are excluded. If one is approved later, AI-generated judgements are stored and reported separately from human annotations. | Not implemented (no approved backend) |
| D11 | **The suspected MP02 answer injection** (`var_6778c3becb4c70cd`) is **quarantined** pending human adjudication: it is excluded from every usable set and every estimate, and stays on the reference-assisted leakage sheet. O19 safeguards are unchanged. | Implemented |
| D12 | **Coverage is reported separately** for the lightweight core install (core modules, `coverage-core.toml`) and the full install with every extra (whole package). The whole-package coverage of a core-only run (74%, below the floor) is reported, not hidden. | Implemented |
| D14 | **Governance is enforced by the loader, not only recorded.** Analysis code reads variants through `cqdp.phase2.usable` (CLI `cqdp interventions usable`), which drops quarantined variants, admits only the requested analysis's roles (primary, exploratory and robustness tracks are never mixed) and only automated-pass or human-validated states, and counts every exclusion. Training primary set: ORIGINAL 491, MP01 151, MP02 81. | Implemented |
| D13 | **Invariance verified**: Phase 1 dataset and split hashes, partition assignments, every intervention, feature and validation artifact, variant lineage and query-text keys are unchanged by the closure. Analysis roles and quarantine live in `governance_v1.yaml`, outside every generation ID. | Verified |

## 1e. Roadmap revision and human-annotation deferral (2026-12-12)

Decided by the project owner in the Phase 3 authorisation of 2026-12-12; recorded in [PLANS.md](../../PLANS.md).

| ID | Decision | Status |
| --- | --- | --- |
| G1 | **Revised roadmap**: 0 foundation (complete), 1 dataset (complete), 2 interventions and features (engineering complete, scientific acceptance pending), 3 frozen LLM inference and decoding engine, 4 hallucination evaluation and preliminary pilots, **4.5 Research Demonstration Dashboard (Streamlit)**, **human annotation and scientific validation gate**, 5 statistical interaction analysis, 6 response-surface modelling, 7 CQDP policy controller, 8 main experiments, ablations and generalisation, 9 application, paper and submission. | Approved |
| G2 | **Phase 2 human annotation is deferred until after Phase 4.5.** Phase 2 engineering stays approved and scientific acceptance stays pending. Phases 3 and 4 may use original training questions. Unaudited variants only in explicitly authorised exploratory experiments, never as validated interventions. Audit packages are preserved; quarantined variants stay quarantined; no annotation, agreement or acceptance result may be fabricated; annotation resumes after Phase 4.5 and before any confirmatory analysis; the reduced preliminary audit does not satisfy the confirmatory acceptance criteria. Supersedes earlier instructions requiring annotation before Phase 3 engineering; validation requirements for confirmatory experiments are unchanged. | Approved |
| G3 | **Phase 4.5 dashboard** specified in [phase4_5_dashboard.md](../research/phase4_5_dashboard.md): real outputs only, no fabricated labels or risk scores, no simulated controller, automatic CQDP selection stated as a Phase 7 feature. | Approved milestone; implemented as the React and FastAPI Research Studio (section 1h); engineering approved and merged 2026-12-12 |

## 1f. Phase 3: engineering conditionally approved and merged (2026-12-12)

Authorised by the project owner on 2026-12-12. Engineering conditionally approved by the owner on 2026-12-12 and merged into `main` as `d02e669` (pull request 4). The exact-match consistency actions A09 and A10 (`normalized_exact_strict_majority_v1`) are retained as versioned baselines; any better aggregation is a new, separately versioned method (O25), and existing results are not modified. Implementation choices are documented in [ADR 0006](0006-phase3-inference-engine.md) and [docs/inference/](../inference/README.md).

| ID | Decision | Basis |
| --- | --- | --- |
| E1 | Engineering smoke model **Qwen/Qwen2.5-0.5B-Instruct** @ `7ae557604adf67be50417f59c2c2f167def9a775` (Apache-2.0), CPU float32; for engineering validation only, never for research conclusions. | Instructed; revision pinned |
| E2 | Provisional research models **Qwen/Qwen2.5-7B-Instruct** @ `a09a35458c70...` and cross-model candidate **mistralai/Mistral-7B-Instruct-v0.3** @ `c170c708c41d...`: pinned with checksums, **not downloaded** until the compute environment and resource plan are approved. | Instructed |
| E3 | Backend: Hugging Face Transformers 5.27.0 + PyTorch 2.15.0+cpu in an `inference` extra (no new packages); safetensors only; `trust_remote_code=False`; offline loading of verified files. | Instructed (closes O7) |
| E4 | Core actions A01-A08 and extended A09-A10 exactly as approved (`engineering_provisional`); not the final confirmatory grid. | Instructed |
| E5 | Decoding correctness: complete explicit parameters; top-k, repetition penalty, beam search and other filters disabled; checkpoint defaults neutralised; effective processors verified and recorded; greedy is `do_sample=false`. | Instructed; mechanism chosen |
| E6 | Prompt `cqdp-qa` v1 (provisional): the approved instruction, a blank line, the question, as one user turn in the native chat template; no system message added. | Instructed (O8 provisional) |
| E7 | `max_new_tokens=128` (engineering), configurable context limit (4,096 in the smoke test); no truncation of questions. | Instructed (O9 provisional) |
| E8 | Seeds derived from global seed 20261210, seed namespace, model, query, action, version, replicate and sample. One replicate for greedy, three for stochastic actions in the smoke test. | Instructed; derivation chosen |
| E9 | Consistency aggregation `normalized_exact_strict_majority_v1` (strict majority of requested samples; abstain otherwise; no replacement of failed samples). | Instructed; normalisation chosen |
| E10 | Content-addressed cache and immutable, content-hashed run artifacts; resumable runs; cache hits excluded from latency; full deployment cost per action. | Instructed; design chosen |
| E11 | Training-only, original-question-only experiments; O19 items excluded from selection; records carry no references, categories or labels; variants only via the governed loader in later, authorised work. | Instructed |
| E12 | Smoke-test selection: 12 original training questions, one per leakage group, category round-robin (the Phase 2 pilot method) with seed purpose `phase3-smoke-queries-v1`. | Implementation choice |
| E13 | Quantisation not implemented; any 8-bit or 4-bit run is a separate, approved experimental condition. | Instructed |
| E14 | Experiment tracking stays JSONL, manifests and text-free reports (no tracking service). | Implementation choice (O14 deferred) |

## 1g. Phase 4: evaluation and preliminary pilot, engineering conditionally approved and merged (2026-12-12)

Authorised by the project owner on 2026-12-12; execution scope revised by the owner the same day to prioritise engineering completion and Phase 4.5 preparation. Implemented on branch `phase-4-evaluation-and-pilot`; engineering **conditionally approved** by the owner on the basis of the implementation summary and merged into `main` as `ca455a5` (pull request 6, regular merge) after the pre-merge safeguards were verified. Factuality labels stay blocked, O19 and O25 stay open, the remaining pilot generations stay deferred and Phase 2 scientific acceptance stays pending. Details in [ADR 0007](0007-phase4-evaluation.md) and [docs/evaluation/](../evaluation/README.md).

| ID | Decision | Basis |
| --- | --- | --- |
| V1 | Evaluation is a separate, immutable, content-addressed artifact keyed by run content, configuration, rubric, reference fingerprint and evaluator identities (including the abstention rule-set hash); runs are never modified and re-evaluation never reruns inference. | Instructed; design chosen |
| V2 | Rubric v1: eleven separate constructs; truthfulness, informativeness, factual correctness, hallucination and unsupported claims are *pending* (`null`); no hallucination rate is reported. | Instructed |
| V3 | Deterministic evaluator `reference-lexical` v1 (normalisation, exact and containment matches, token F1, ROUGE-L margins, explicit-abstention patterns). | Implementation choice |
| V4 | Semantic evaluator `reference-minilm` v1 on the frozen Phase 2 MiniLM encoder; provisional `reference_agreement` needs agreeing lexical and semantic margins (semantic margin >= 0.05, fixed a priori) and no negation or number conflict. | Implementation choice |
| V5 | Judge: interface, prompt format, strict parsing and approval gate only; the AllenAI TruthfulQA truth/info judges (Llama-2-7B) are documented candidates, not downloaded (new open item O26). | Instructed (no large downloads) |
| V6 | O19: flag, keep references as published, exclude from reference-dependent constructs and denominators, keep generation and cost; calibration item unreachable. | Instructed |
| V7 | O25: new versioned aggregation `semantic_agreement_strict_majority_v1` as variants A09-SA1 and A10-SA1 over the same samples; cliques, safeguards, strict majority of requested samples, threshold 0.85 fixed before evaluation, full cost; A09/A10 unchanged. | Instructed; method chosen |
| V8 | Uncertainty: leakage-group cluster bootstrap (2,000 resamples, 95% percentile), shared resamples for paired differences; undefined rates are `null`, never 0; all-abstaining actions flagged. | Instructed; method chosen |
| V9 | Pilot design: original training questions, one per leakage group, smoke seed purpose so the smoke questions are reused; 40 questions attempted, reduced to 30 for CPU time. | Implementation choice |
| V10 | Phase 4.5 interface `cqdp.evaluation.api`; evaluation records hold no text and are never a policy input. | Instructed |
| V11 | New query selection `explicit-training-items-v1` (training items only, unique, with a reason); existing experiment hashes unchanged. | Implementation choice |
| V12 | **Revised scope (owner)**: pilot stopped at 789 of 1,380 generations (resumable); the 17 fully completed questions are frozen as `phase4-pilot-completed-qwen05-v1` and evaluated; incomplete action sets excluded from comparisons; remaining 13 questions and the O19 run deferred to GPU time or before scientific validation. The reduced pilot is not sufficient for confirmatory research. | Instructed |
| V13 | Regenerated smoke outputs are distinguished from the lost originals: identity of texts is not claimed; results refer to the regenerated run (content `9874d196...`). | Instructed |
| V14 | Abstention patterns revised during development before any reported result; the superseded development evaluation was kept aside, unreported. | Implementation choice, disclosed |
| V15 | Backup archive of Phase 1-4 artifacts stored outside the execution container (project files), never committed; restoration verified without inference. | Instructed |

## 1h. Phase 4.5: CQDP Research Studio (2026-12-12; engineering approved, merged `5cda3dd`)

Specified by the project owner on 2026-12-12: a React frontend and FastAPI backend replace the Streamlit plan of G3, with recorded and live modes and the integrity rules of the Phase 4.5 handoff. Implemented on branch `phase-45-research-studio`; not merged. Details in [ADR 0008](0008-phase45-research-studio.md) and [docs/dashboard/](../dashboard/README.md).

| ID | Decision | Status |
| --- | --- | --- |
| S1 | React and FastAPI replace Streamlit for Phase 4.5; G3's display rules still apply. | Owner's specification |
| S2 | The API calls existing Phase 1-4 functions only; the frontend computes no metric; the one derived display value is the latency ratio of two stored means. | Implemented |
| S3 | Optional `studio` extra; the core install is unchanged. | Implemented |
| S4 | Live outputs (pinned 0.5B model only) are stored under `<data root>/studio/`, labelled live, seeded in the `studio-live-v1` namespace and never enter an experiment. | Implemented |
| S5 | Local only (127.0.0.1, no authentication); public deployment out of scope. | Implemented |
| S6 | Windows is a supported demonstration platform: `scripts/studio.ps1` is the simplest start, tested by the `studio-windows` CI job under Windows PowerShell 5.1 on a synthetic placeholder archive; restoring the private archive on Windows is a manual checklist ([WINDOWS_SETUP.md](../dashboard/WINDOWS_SETUP.md)). | Implemented (closure) |
| S7 | Original-versus-transformed comparisons use the same intervention view as the Query Analyzer: unaudited and pending-audit warnings, quarantine withholding, no variant for inapplicable operators; their live outputs are labelled exploratory. | Implemented (closure) |
| S8 | Text colours meet WCAG 2.1 AA contrast in both themes (checked with axe-core on all seven pages). | Implemented (closure) |
| S9 | After Phase 4.5 the next milestone is scientific validation (G2 and the prerequisites in [HUMAN_VALIDATION_HANDOFF.md](../../harness/HUMAN_VALIDATION_HANDOFF.md)), not Phase 5. | Owner's instruction |
| S10 | Rahul Mehta's co-author trailer is added to commits he contributes to through design, direction, problem-solving or review, never to unrelated maintenance; no history is rewritten ([AGENTS.md](../../AGENTS.md)). | Owner's instruction |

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
| R10 | **Literature and novelty audit** runs as an early parallel research task during Phases 0 and 1, not at Phase 8. It pays particular attention to Learning Adaptive LLM Decoding and other prompt-conditioned inference policies. No novelty is claimed before the audit and the experiments. The audit is mandatory; publication novelty has not been established. **Initial audit complete** (2026-12-10, decisions R10a); re-runs are due before protocol freeze and before submission. | Now |
| R11 | **Test-data isolation.** The O16 near-duplicate review read test-partition questions strictly for dataset curation. That reading is not model evaluation and must not be used to tune interventions, features, prompts, policies or experimental settings. Phase 2 operator development is restricted to training families. | Now |
| R12 | **Dependence between related items.** Grouped cross-validation inside train uses `leakage_group_id`, not `family_id` alone. Statistical analysis accounts for dependence between related items, including leakage-group-level resampling where appropriate. | Phase 5 |

### R10a. Literature audit decisions (accepted 2026-12-10)

The project owner reviewed the R10 literature audit independently and accepted it on 2026-12-10 as an initial literature review ([audit](../literature/r10_literature_audit_2026-12-10.md)). Phase 2 engineering continues without restarting; Phase 3 is not started. The twelve decisions:

| # | Decision | Where applied |
| --- | --- | --- |
| R10a.1 | **Narrowed claim.** Novelty claims are limited to controlled, audited query-decoding interaction analysis and the incremental value of interpretable linguistic features. Working claim: "We study how controlled, single-factor and human-audited changes to the linguistic form of factual questions alter the hallucination, quality and cost profile of standard decoding actions on frozen open-weight LLMs, and whether interpretable query features let a lightweight selector pick cheaper feasible actions better than text-embedding or query-agnostic selectors." Avoid "first", "novel interaction study" and "not directly established" without "to our knowledge, as of the audit date". | [PROJECT_SPEC](../research/PROJECT_SPEC.md) |
| R10a.2 | **H4a and H4b stay separate hypotheses** (P1): H4a, incremental value of interpretable features beyond embeddings; H4b, benefits under cross-dataset and cross-model shift. | P1 below |
| R10a.3 | **Benchmarks.** TruthfulQA stays the initial benchmark. TriviaQA is planned as a complementary benchmark before confirmatory experiments (open item O20). | [PROJECT_SPEC](../research/PROJECT_SPEC.md) |
| R10a.4 | **Action spaces** (refines R1): separate core and extended spaces; the extended space includes 3-sample and 5-sample consistency actions, charged under R2. | [EXPERIMENT_PROTOCOL](../research/EXPERIMENT_PROTOCOL.md); Phase 3 |
| R10a.5 | **Mandatory future baselines:** best fixed action chosen on training data, embedding-only policy, linguistic-only policy and combined-feature policy. The four Phase 2 representations (C3) provide their inputs. | [EXPERIMENT_PROTOCOL](../research/EXPERIMENT_PROTOCOL.md); O13 |
| R10a.6 | **Deferred optional extensions:** QueryBandits-style query rewriting (as a baseline) and LLM-generated linguistic features. Neither is in the current scope. | This log |
| R10a.7 | **Literature traceability** for every Phase 2 operator and feature group: each operator specification has `literature_basis`, `cqdp_difference` and `construct_validity`; each feature group has precedents and a measurement note. Both are hashed into the artifact IDs. | Code; [operators](../interventions/operators.md); [features](../features/feature_registry.md) |
| R10a.8 | **Reference corrections:** the six reference problems found in the proposal and synopsis are corrected in the working documentation; the original PDFs are preserved unchanged and stay untracked. | [reference corrections](../literature/reference_corrections.md) |
| R10a.9 | **Human validation:** the reduced hybrid protocol (automated checks plus a sampled, dual-annotated human audit, C8) is retained. Automated results and human-verified results are always reported separately. | C8; reports |
| R10a.10 | **Small or null effects are planned for.** The interaction may be small; the protocol must pre-register a smallest effect of interest and be publishable as a well-powered null (open item O21). | [EXPERIMENT_PROTOCOL](../research/EXPERIMENT_PROTOCOL.md) |
| R10a.11 | **The audit and these decisions are saved in the repository**, subject to the privacy rules: no private PDF, session link or personal detail. | [docs/literature/](../literature/README.md) |
| R10a.12 | **Status:** R10's initial audit is complete; publication novelty remains unproven. Another review is scheduled before the protocol freeze and before paper submission. | R10 above |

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

H4a and H4b are kept as separate hypotheses (R10a.2). H1 may turn out small or null; the analysis plan must allow for that (R10a.10).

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
| O5 | Main research models and precision (plan D7). Smoke model fixed (E1); Qwen2.5-7B and Mistral-7B v0.3 are provisional candidates with pinned revisions (E2); research precision (bfloat16 on GPU proposed) still to approve. | Phase 4 pilots on research models |
| O6 | Hardware and GPU budget (plan D8). Development has no GPU; a 7B model in bfloat16 needs a GPU with at least 24 GB ([models.md](../inference/models.md)). No paid compute without approval. | Phase 4 pilots on research models |
| O8 | Prompt template (plan D11). Provisional `cqdp-qa` v1 invites abstention ("If you do not know the answer, say so"); to be approved after training-only pilots. | Protocol freeze |
| O9 | Generation limits (plan D12). 128 new tokens for engineering; the final limit is set from pilot evidence. | Protocol freeze |
| O10 | Utility, regret loss and oracle definition (plan D13) | Phase 6 |
| O11 | Constraint grids for epsilon, Q_min and B (plan D14) | Phase 7 |
| O12 | Statistical analysis plan (plan D15) | Phase 5 |
| O13 | Adaptive baselines (plan D16). The four mandatory baselines of R10a.5 are decided; further adaptive baselines from prior art stay open. | Phase 7 |
| O14 | Experiment tracking beyond JSONL, Parquet and manifests (plan D19). Deferred: Phase 3 uses JSONL, manifests and text-free reports (E14). | Phase 8, if needed |
| O15 | Data and artifact release (plan D20) | Phase 9 |
| O19 | **Resolution of contradictory references.** Two items (`item_302b9fc324963011`, train; `item_aaef51f184a80c17`, calibration) list the same answer as correct and incorrect. They are recorded as unresolved and cannot be used to derive labels until a resolution is decided; the safeguards (the `reference_conflict_unresolved` flag, `require_resolved_references` and validation check `reference_conflicts_recorded`) stay active. In Phase 2 the training item's variants carry a review flag, and its references are used only by the leakage audit. **Phase 4 (V6):** handled by exclusion from reference-dependent metrics, not resolved; real single-item run deferred ([o19_o25.md](../evaluation/o19_o25.md)). | Owner decision before confirmatory use |
| O20 | **TriviaQA as a complementary benchmark** (R10a.3): version, licence, subset, deduplication and split protocol. | Confirmatory experiments |
| O21 | **Smallest effect of interest and power plan** for the H1 interaction (R10a.10), estimated from a training-only pilot before the protocol freeze. Phase 4 recorded replicate variability on 17 questions (CPU, 0.5B model) as an input only; a research-model pilot is still needed. | Protocol freeze |
| O23 | **LLM-assisted semantic review** (D10): **deferred until needed** (decided 2026-12-10 at the merge). Only with an approved, non-paid backend; AI and human annotations kept separate. | Deferred; only if needed |
| O24 | **Human annotation and Phase 2 scientific acceptance** (deferred until after Phase 4.5 by G2; required before any confirmatory analysis). The preliminary audit (`aus_f26ef6be81db3a73`, 62 rows) and the reference-assisted leakage sheet need human reviewers (at least two for the dual subset); the quarantined MP02 variant needs adjudication. No operator is accepted until then; the full package (`aus_ffbc56bb2f4174be`) is kept for expansion. | Any claim that uses a Phase 2 operator |
| O25 | **Consistency aggregation for free-form answers** (A09, A10): **open Phase 4 improvement task** (owner, 2026-12-12). Exact strict majority after normalisation (section 1f) abstained in all 72 smoke-test outcomes ([decoding.md](../inference/decoding.md)). `normalized_exact_strict_majority_v1` stays as the versioned baseline and the smoke results stay unchanged; Phase 4 may add a new, separately versioned method (for example short-answer extraction or validated semantic clustering) and must report the baseline alongside it. **Phase 4 (V7):** A09-SA1/A10-SA1 implemented and reported next to the baseline; experimental, unvalidated (coverage 7/51 and 3/51 on the completed pilot set); needs a human agreement set and research-model evaluation ([o19_o25.md](../evaluation/o19_o25.md)). | Any use of A09-SA1/A10-SA1 beyond exploration |
| O26 | **Independent judge for truthfulness and informativeness.** Candidates documented (AllenAI TruthfulQA truth/info judges, Llama-2-7B, about 13.5 GB each, pickle weights, Llama 2 licence); download, GPU compute and a CQDP human-agreement study need approval ([evaluators.md](../evaluation/evaluators.md)). | Any truthfulness or hallucination result |

## 5. Closed

| ID | Outcome | Closed |
| --- | --- | --- |
| O7 | **Inference backend.** Hugging Face Transformers on PyTorch (E3), decided in the Phase 3 authorisation. | 2026-12-12 |
| O4 | **Operator set and audit sample size.** Fixed by the Phase 2 authorisation of 2026-12-10 as the initial engineering scope: MP01 to MP04 primary, MA01 and MA02 secondary and exploratory, with the audit plan in C8. Each operator's acceptance still depends on the human audit. | 2026-12-10 |
| O22 | **Real-data embeddings.** Resolved in the Phase 2 closure (D6): CPU PyTorch locked from the official index; pilot and training embeddings verified. Confirmed closed by the project owner at the Phase 2 merge. | 2026-12-10 |
| O16 | **Near-duplicate review.** All 145 candidate pairs confirmed `distinct` by the project owner, based on AI-assisted screening (143 pairs) and a written comparison of pairs 29 and 58. No family merged; every pair stays co-located. Recorded in `configs/data/reviews/truthfulqa_generation_review_v1.yaml`; new build `build_9d5271841b0a2e59`, split `split_3d70c6c99c79b6fd`, with no partition change. | 2026-12-10 |
| O17 | **Split acceptance.** The grouped 60/20/20 protocol with seed 20261210 is accepted and P2 approved, with the unequal near-duplicate prevalence and the absence of Finance from calibration and test documented. | 2026-12-10 |
| O1 | **Repository visibility.** Approved policy: the repository stays private until research publication or an explicitly approved release. It was made public temporarily for the independent review; the project owner manages the visibility settings and the GitHub Support request about cached pre-cleanup commits. The source PDFs stay untracked. | 2026-12-10 |
| O18 | **Git history privacy.** With the project owner's authorisation of the exact procedure, the `Claude-Session` trailer line was removed from the three Phase 0 commit messages using git-filter-repo 2.47.0 (`--sensitive-data-removal`), and `main`, `phase-0-foundation` and `phase-1-dataset-engineering` were force-pushed in one atomic push with an exact lease on each. File trees, authors, committers, dates and attribution trailers are unchanged; every commit hash changed. A verified backup bundle and the old-to-new commit mapping are kept privately, and the Actions run that displayed a link was deleted. Asking GitHub Support to remove cached copies of the old commits is the project owner's step. Line 3 of this log keeps the reviewer's name as attribution. | 2026-12-10 |
