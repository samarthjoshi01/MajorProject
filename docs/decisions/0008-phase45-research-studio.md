# ADR 0008: Phase 4.5 CQDP Research Studio

- Status: Engineering approved by the project owner and merged into `main` on 2026-12-12 (PR #8, merge commit `5cda3dd`). Scientific acceptance is not part of this decision.
- Date: 2026-12-12
- Scope: Phase 4.5 as specified by the project owner on 2026-12-12. No Phase 5-7 work, no
  7B model, the paused pilot not resumed, no human annotation.

## Context

The approved roadmap (G1, G3) placed a research demonstration after Phase 4 and before the
human-validation gate. The original specification named Streamlit. On 2026-12-12 the owner
specified a polished React frontend with a FastAPI backend, recorded and live modes, and
strict integrity rules (no fabricated data, unavailable metrics never zero, no risk
probability before Phase 6, no automatic selection before Phase 7, training partition
only, quarantine enforced).

## Decisions

1. **React + FastAPI replace Streamlit** for Phase 4.5 (owner's specification). The display
   rules of the Streamlit specification and the Phase 4.5 handoff still apply.
2. **Thin integration layer.** `src/cqdp/api/` calls the existing Phase 1-4 packages and
   adds presentation only; the frontend computes no metric. The single derived display
   value is `latency_ratio_vs_a01`, a ratio of two stored report means.
3. **Optional `studio` extra** (FastAPI, Uvicorn). The core install stays at PyArrow,
   Pydantic and PyYAML; `cqdp.api` is skipped by the import-hygiene test when the extra is
   absent.
4. **Recorded mode is primary**; live mode loads the pinned Qwen2.5-0.5B-Instruct once, on
   demand, never downloads, runs one job at a time, asks for confirmation above three
   generations and stores outputs under `<data root>/studio/`, apart from research
   artifacts, with the seed namespace `studio-live-v1`.
5. **Verification snapshot.** `cqdp studio verify` re-runs the dataset, resource, run,
   cache and evaluation validators and records the pilot progress; the Studio shows the
   snapshot and re-checks the pilot plan hash and cache count when serving.
6. **Roadmap statements** come from `configs/studio/research_status_v1.yaml`, a reviewed
   statement of project state, not computed results.
7. **Local only.** Binds to `127.0.0.1`, no authentication, restrictive CORS, no file-path
   parameters. Public deployment is out of scope.

## Consequences

- The Studio can be shown without any model (recorded mode) and reproduced from the backup.
- Phase 5-7 features (interaction analysis, risk surfaces, the controller) have no UI and
  are marked as planned.
- Node.js becomes a development dependency for the frontend build only.

Details: [docs/dashboard/](../dashboard/README.md), report in
[PHASE45_REPORT.md](../dashboard/PHASE45_REPORT.md).

## Closure addendum (2026-12-12)

Engineering was conditionally approved by the owner. The closure tasks added Windows as a
tested demonstration platform (S6), the shared original-versus-transformed view (S7),
WCAG AA text contrast (S8), the post-4.5 validation roadmap (S9) and the attribution policy
(S10); results in [PHASE45_ACCEPTANCE.md](../dashboard/PHASE45_ACCEPTANCE.md). Status:
approved and merged on 2026-12-12 (merge `5cda3dd`).
