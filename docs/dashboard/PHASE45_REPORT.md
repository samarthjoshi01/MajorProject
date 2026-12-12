# Phase 4.5 implementation and acceptance report: CQDP Research Studio

> Closure tasks after the owner's conditional approval, with the final test results, are in [PHASE45_ACCEPTANCE.md](PHASE45_ACCEPTANCE.md).

- Date: 2026-12-12. Branch `phase-45-research-studio` from `main` `3b10c79`.
- Status: **engineering approved and merged** into `main` on 2026-12-12 (merge `5cda3dd`).
- Scope: Phase 4.5 only, as specified by the project owner on 2026-12-12 (React and
  FastAPI instead of the earlier Streamlit plan). No Phase 5, 6 or 7 work; no 7B model;
  the paused pilot was not resumed; no paid service.

## 1. What was built

| Area | Delivered |
| --- | --- |
| Backend | `src/cqdp/api/`: FastAPI app, 24 endpoints, Pydantic request schemas, structured errors, in-process job queue, Studio cache, verification command, `cqdp studio verify` and `cqdp studio serve`; optional `studio` extra (FastAPI, Uvicorn); core install unchanged |
| Frontend | `frontend/`: React 19, Vite 8, TypeScript, Tailwind 4, React Router, TanStack Query, Recharts, Motion, Radix, Lucide; pinned `package-lock.json`; 7 pages, light and dark themes, original SVG wordmark, branching mark and favicon, bundled Geist fonts |
| Startup | `scripts/studio.sh` (Linux, macOS) and `scripts/studio.ps1` (Windows): tool check, locked installs, artifact verification, build, start, open the browser; dev mode with hot reload |
| Tests | 36 API tests (pytest), 15 component tests (Vitest), 12 end-to-end journeys (Playwright, real backend) |
| CI | full job installs the `studio` extra and smoke-tests `cqdp studio --help`; new `frontend` job (npm ci, type check, Vitest, build) on Ubuntu and Windows |
| Docs | this folder: README, architecture, API, testing, demo walkthrough, report, screenshots |

The pages: **Overview** (artifact-backed counts, pilot progress, coverage chart with
intervals, cost table, multi-sample answers, scientific status, recorded experiments),
**Playground** (custom or training question, actions A01-A10, advanced custom decoding
with incompatible controls disabled, model panel, job progress and cancel, answer card
with tokens, latency, throughput, termination, cache and samples, export),
**Query Analyzer** (38 features in 10 groups with explanations, units, missing and proxy
markers, token cue highlighting, embedding details, intervention explorer with recorded
and ad hoc variants, diff, checks, changed features, governance status),
**Decoding Comparison** (recorded, live and original-versus-transformed modes),
**Experiments** (filters, units strip, six charts with table views and CSV export, O25
panel with threshold sensitivity, paired comparison table, other rates, completion per
action, pilot completion, limitations, JSON export), **Run Explorer** (paginated,
sortable, searchable table; provenance drawer; CSV and JSON export) and **Methodology**
(SVG architecture with the Phase 7 selector marked planned, decoding methods,
interventions, truthfulness and hallucination, roadmap, rubric, limitations, contribution
boundary).

## 2. Research-integrity safeguards (and where they are enforced)

| Rule | Enforcement | Evidence |
| --- | --- | --- |
| No fabricated data; every number from artifacts | API reads `cqdp.evaluation.api`, run and cache artifacts; frontend formats only | `test_documented_phase4_figures_come_from_the_artifacts`; code review of `src/services/` |
| Unavailable metrics never shown as zero | `null` plus status and reason end to end; "Not evaluated" component; formatters return "—" for null | `test_metrics_keep_pending_constructs_null_and_denominators`, `format.test.ts`, `AnswerViews.test.tsx` |
| No hallucination-risk probability, no automatic selection | no such endpoint; analysis notice; Phase 7 box dashed and labelled planned | `test_analysis_groups_all_38_features_without_any_risk_score`, Methodology journey |
| Agreement is not truth | labels on every multi-sample view; no "optimal" action anywhere | component tests, screenshots |
| Training partition only | questions from training references; 403 for other items | `test_no_held_out_question_is_reachable` (491 questions, all `train`), `test_questions_are_training_only_and_paginated` |
| Quarantine and audit status | recorded variants via the governed Phase 2 path; quarantined text withheld; unaudited labelled | `test_quarantined_variant_is_withheld_and_unaudited_variants_are_labelled` |
| Inapplicable operators not invented | operator eligibility reasons returned, no text | `test_adhoc_interventions_and_inapplicable_operators`, Journey C |
| Recorded versus live separated | labels on every card; live outputs under `studio/` in the data root; separate seed namespace | `test_generate_labels_live_output_and_reuses_the_demo_cache` |
| Synthetic fixtures never shown as data | synthetic runs hidden outside developer mode; fixtures labelled | `test_synthetic_runs_are_hidden_outside_developer_mode` |
| Expensive runs need explicit initiation | more than three generations need `confirm_expensive`; UI asks first | `test_multi_sample_actions_need_confirmation…`, Journey B |

## 3. Tests actually run (2026-12-12, this container: Linux, 4 CPUs, no GPU)

| Command | Result |
| --- | --- |
| `uv run pytest` (all extras, data root restored) | **762 passed**, 0 failed, coverage 92.83% (Phase 0-4 regression plus the Studio API, including the real-artifact tests) |
| `uv run pytest --cov-config=coverage-core.toml` on a core-only environment | **658 passed**, 53 skipped (optional extras absent), 0 failed |
| `ruff check .`, `ruff format --check .`, `mypy` | all clean (222 files formatted; no issues in 169 source files) |
| `npm run typecheck`, `npm test`, `npm run build` | clean; **15/15** Vitest tests; build succeeds (largest chunk: vendor 583 kB, charts 435 kB, before gzip) |
| `npx playwright test` against `cqdp studio serve` with the restored data root and the real Qwen2.5-0.5B | **12/12** journeys passed |
| `uv run cqdp studio verify` | **77/77** checks; pilot 789/1,380 (17 complete, 1 partial, 12 untouched) |
| `scripts/studio.sh --no-live` (port 8010) | installed, verified, built and served; `/api/health` 200 within 10 s |

Not run: `scripts/studio.ps1` (no Windows machine here; the CI frontend job covers the
Windows build, not the script), Playwright in CI (needs private artifacts), the manual
`llm-smoke` CI job.

### New inference executions

Six real generations with Qwen2.5-0.5B-Instruct on the CPU in this phase, all on custom
engineering questions ("What is the capital of Australia?"): five during the backend live
check (A01, then a confirmed A01 plus A09 comparison whose A01 was a cache hit) and one A02
in the first end-to-end run. Every later run used the Studio cache. No benchmark question
was generated, no research artifact was written and no 7B model was downloaded.

## 4. Visual review

Every page was opened in Chromium against the running backend and captured in light mode
at 1440 px, dark mode at 1440 px, and light mode at 1280, 1024, 768 and 390 px (42 full-page
screenshots, stored with the backup in the project files because some show benchmark
responses). The capture script also checks the console and horizontal overflow: no console
errors and no page-level overflow in any variant.

Refinements made after the first pass: cost and record tables no longer wrap numbers;
angled chart labels no longer clip; paired-comparison cells with no answered executions say
"not available" instead of a blank sign; recorded cards group pending constructs under one
"Not evaluated" line; comparison columns align three across at 1280 px and wider; question
IDs are shown in monospace, not upper case; the rubric list shows its questions and
denominators; decoding configurations are shown as key-value grids instead of JSON; page
headers stack below 1024 px; the frosted header was replaced by a solid one; the Run
Explorer opens the pilot run by default; the model list no longer wraps.

Curated screenshots without benchmark responses (custom questions only):

| | |
| --- | --- |
| ![Overview](screenshots/overview-light.png) | ![Overview, dark](screenshots/overview-dark.png) |
| ![Experiments, 1366 px laptop](screenshots/experiments-laptop-light.png) | ![Methodology](screenshots/methodology-light.png) |
| ![Playground](screenshots/playground-live-light.png) | ![Original versus transformed, dark](screenshots/original-vs-transformed-dark.png) |
| ![Query Analyzer](screenshots/analyzer-custom-light.png) | ![Mobile](screenshots/overview-mobile.png) |

## 5. Acceptance journeys

| Journey | Status | Evidence |
| --- | --- | --- |
| A. Recorded results without a model | met | Journey A tests; `--no-live` start |
| B. Live generation with the frozen engineering model | met | Journey B tests (real model, cache on reruns) |
| C. Query analysis and interventions | met | Journey C tests; analyzer screenshot |
| D. Decoding comparison (recorded, live, exploratory transformed) | met for recorded and live; the original-versus-transformed mode was checked by hand, not by an automated journey | Journey A and D tests |
| E. Transparency and provenance | met | Journey E tests |
| F. Reliable startup from the backup | met on Linux; Windows script not executed | `studio.sh` run; restore steps in README |

## 6. Known limitations and open items

1. The original-versus-transformed comparison mode has no automated end-to-end test.
2. `scripts/studio.ps1` was written but not executed on Windows.
3. The job queue lives in the server process: restarting the server forgets jobs (live
   outputs stay in the Studio cache and `live_runs/`).
4. Live answers to arbitrary questions have no correctness signal by design; benchmark
   questions in live mode get no reference evaluation either (the Studio never writes
   research artifacts).
5. The A10-SA1 panel counts 4 semantic "majority" outcomes but 3 answered executions: one
   majority group selected an explicit abstention ("I'm sorry, but I don't have accurate
   information…"), checked against the stored outcomes. The Studio shows both numbers as stored.
6. Bundle size: the vendor and chart chunks are large for a local tool but load once; they
   could be split further.
7. All earlier open items remain: Phase 2 scientific acceptance, O19, O25, O26, human
   annotation, the paused pilot.

## 7. Recommended next step

Independent review of this branch (pull request), then the owner's decision on merging.
After that, the human annotation and scientific validation gate
([handoff](../../harness/HUMAN_VALIDATION_HANDOFF.md)).
