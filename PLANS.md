# Milestone plan — execute one phase at a time
Each phase must leave runnable commands, actual test results, decisions and blockers in `harness/PROGRESS.md`. Do not mark unverified work as complete.

| Phase | Work | Acceptance gate |
|---|---|---|
| 0 | Review docs, inspect environment, create Python package, CLI/config skeleton, gitignore, tests and CI plan | Clean CPU installation; pytest and CLI help actually pass; no model downloads |
| 1 | One factual dataset adapter, schemas, stable family IDs and group splits | Deterministic splits, duplicate checks, license/revision manifest, test fixtures |
| 2 | Controlled variants and feature extractor | Audited sample, rejection reasons, feature tests and no answer leakage |
| 3 | Frozen-model inference runner, generation configs and logging | Greedy/sampling config tests, real smoke run if GPU available; resume/cache verified |
| 4 | Evaluator and small decoding sweep | Reviewed scoring rubric, actual pilot artifacts and cost estimate; no fabricated labels |
| 5 | Query × decoding interaction analysis | Paired/family-aware analysis, uncertainty and descriptive plots from real data; mentor review before main sweep |
| 6 | Risk/quality/cost surrogates and calibration | Held-out family predictions and calibration diagnostics; compare query-agnostic and feature ablations |
| 7 | Constrained selector and fallback | Unit tests for feasible/infeasible actions, tie-breaks and risk/cost boundaries; matched-budget comparisons |
| 8 | Main experiments and cross-model/dataset transfer | Approved protocol, frozen holdout, documented baselines, uncertainty and reproducible plots/tables |
| 9 | Demo/API, documentation and paper artifacts | End-to-end demo, explicit limitations, reproducible results, refreshed literature audit |

Before Phase 3 or any paid/heavy execution, approve model choice, hardware and download budget. Before Phase 8, freeze the main experimental protocol. Keep a private repo until university/mentor publication and data licensing constraints are clear.
