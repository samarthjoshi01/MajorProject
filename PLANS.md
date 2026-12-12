# Milestone plan — execute one phase at a time
Each phase must leave runnable commands, actual test results, decisions and blockers in `harness/PROGRESS.md`. Do not mark unverified work as complete.

| Phase | Work | Acceptance gate | Status |
|---|---|---|---|
| 0 | Software foundation: docs review, environment, Python package, CLI/config skeleton, gitignore, tests and CI plan | Clean CPU installation; pytest and CLI help actually pass; no model downloads | Complete (merged) |
| 1 | Dataset engineering: one factual dataset adapter, schemas, stable family IDs and group splits | Deterministic splits, duplicate checks, license/revision manifest, test fixtures | Complete (merged) |
| 2 | Controlled interventions and feature extraction | Audited sample, rejection reasons, feature tests and no answer leakage | Engineering complete (merged); scientific acceptance pending the human audit |
| 3 | Frozen LLM inference and decoding engine: inference runner, generation configs, logging, caching and resumption | Greedy/sampling config tests, real smoke run (CPU engineering model; GPU if available); resume/cache verified | Engineering conditionally approved; merged 2026-12-12 (`d02e669`) |
| 4 | Hallucination evaluation and preliminary pilot experiments: evaluator and a small training-only decoding sweep | Reviewed scoring rubric, actual pilot artifacts and cost estimate; no fabricated labels; O19 resolved before reference-dependent scoring | Engineering complete for independent review (pull request, not merged); reduced 17-question CPU pilot; factuality labels blocked (no approved judge, annotation deferred); O19 and O25 open |
| 4.5 | Research Demonstration Dashboard (Streamlit) over the Phase 3 engine and Phase 4 outputs | Shows only real outputs; no fabricated risk scores, labels or results; states that automatic CQDP selection arrives in Phase 7 | Not started |
| Gate | **Human annotation and scientific validation gate**: Phase 2 human audit (preliminary, then expansion from the full package as needed), leakage-sheet adjudication, quarantine decisions | Real human annotations with recorded agreement; no confirmatory analysis before this gate | Deferred until after Phase 4.5 (decision of 2026-12-12) |
| 5 | Statistical interaction analysis (query × decoding) | Paired/family-aware analysis, uncertainty and descriptive plots from real data; mentor review before main sweep | Not started |
| 6 | Response-surface modelling: risk/quality/cost surrogates and calibration | Held-out family predictions and calibration diagnostics; compare query-agnostic and feature ablations | Not started |
| 7 | CQDP policy controller: constrained selector and fallback | Unit tests for feasible/infeasible actions, tie-breaks and risk/cost boundaries; matched-budget comparisons against the R10a.5 baselines | Not started |
| 8 | Main experiments, ablations and generalisation (cross-model and cross-dataset transfer) | Approved protocol, frozen holdout, documented baselines, uncertainty and reproducible plots/tables | Not started |
| 9 | Professional application, research paper and final submission | End-to-end demo, explicit limitations, reproducible results, refreshed literature audit | Not started |

Roadmap revised on 2026-12-12 by the project owner: a functioning research demonstration (Phases 3, 4 and 4.5) comes before the Phase 2 human annotation, which is deferred to the validation gate after Phase 4.5. Until that gate, original training questions may be used freely for engineering and pilots; unaudited variants only in explicitly authorised exploratory experiments, never as validated interventions; quarantined variants stay quarantined; the reduced preliminary audit does not satisfy the confirmatory acceptance criteria. Validation requirements for confirmatory experiments are unchanged.

Before Phase 3 or any paid/heavy execution, approve model choice, hardware and download budget. Before Phase 8, freeze the main experimental protocol. Keep a private repo until university/mentor publication and data licensing constraints are clear.
