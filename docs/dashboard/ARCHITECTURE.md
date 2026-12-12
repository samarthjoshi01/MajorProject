# Research Studio architecture

```text
 Browser (React SPA)                     FastAPI process (127.0.0.1:8000)                  Existing CQDP packages
 ───────────────────                     ────────────────────────────────                  ───────────────────────
 pages/ ── services/queries.ts ──HTTP──▶ routes/    system, research, query,   ──calls──▶ cqdp.evaluation.api
 (TanStack Query cache,                             inference, runs, experiments           (EvaluationContext, action_summary,
  no metric computation)                 services/  recorded  (RecordedStore)                outcome_views, rubric, limitations)
                                                    status    (snapshot, roadmap)          cqdp.inference (engine, runner,
                                                    analysis  (features, operators)          TransformersBackend, cache)
                                                    live      (ModelManager, cache) ──────▶ cqdp.phase2 (context, usable,
                                                    jobs      (one worker thread)            governance), cqdp.interventions,
                                                    verify    (77 integrity checks)          cqdp.features, cqdp.embeddings
                                         static     frontend/dist (SPA fallback)           cqdp.data (build/split checks)
```

## Principles

1. **No duplicated research logic.** Every number comes from an existing Phase 1-4
   function or artifact. The API adds presentation only: grouping, pagination, labels and
   one ratio of two stored means (`latency_ratio_vs_a01`), documented as such. The
   frontend formats values and never computes a metric.
2. **Recorded first.** Recorded mode needs no model and generates nothing. Live mode is
   opt-in per request and clearly labelled.
3. **Unavailable is not zero.** Pending constructs are returned as `null` with status
   and reason and shown as "Not evaluated".
4. **Training partition only.** Questions come from `EvaluationContext` references, which
   hold training items only. Calibration and test items are unreachable; asking for a
   non-training item returns `403 forbidden_scope`.
5. **Governance enforced.** Recorded interventions go through `cqdp.phase2.usable`:
   quarantined variants are withheld, unaudited variants are labelled, inapplicable
   operators return their reasons and no variant.

## Backend (`src/cqdp/api/`)

| Module | Role |
| --- | --- |
| `main.py` | `create_app()`: routers, restrictive CORS (GET and POST, configured origins), structured error handlers, unknown `/api/*` → 404, SPA mount with path containment |
| `settings.py` | `StudioSettings.from_env()`: limits, origins, live flag, frontend directory |
| `dependencies.py` | `Studio` container, built lazily: recorded store, analysis service, model manager, job manager |
| `errors.py` | `StudioError` hierarchy → `{"error": {code, message, hint, detail}}` |
| `schemas/requests.py` | Pydantic request bodies with `extra="forbid"`, patterns for IDs, bounds for every number |
| `services/recorded.py` | Runs, records, evaluations, outcomes and exports over `cqdp.evaluation.api`; hides synthetic runs unless developer mode |
| `services/status.py` | Verification snapshot, pilot progress (re-checked against plan hash and cache count), dataset summary, model inventory, decoding actions, roadmap statements (`configs/studio/research_status_v1.yaml`) |
| `services/analysis.py` | 38 features grouped into 10 categories with plain-language explanations, token cues, embedding information, recorded and ad hoc interventions |
| `services/live.py` | `ModelManager` (verified local files, lazy single load, CPU float32), `LiveInference` (engine call, Studio cache, progress and cancellation hooks), experimental semantic agreement for multi-sample actions |
| `services/jobs.py` | In-process queue: one worker thread, states queued/running/completed/failed/cancelled, de-duplication of identical active requests, cancellation at generation boundaries, history of 50 |
| `services/verify.py` | `cqdp studio verify`: dataset, resources, runs, cache, evaluations, pilot snapshot |
| `commands.py` | `cqdp studio verify` and `cqdp studio serve` |

### Live inference path

`POST /api/inference/generate` validates the body, checks limits and the generation budget
(more than three generations need `confirm_expensive: true`), and queues a job. The worker
calls `InferenceEngine.answer()` with the approved action (or a custom configuration
validated by the same action schema). An instrumented backend reports each finished
generation (progress), checks for cancellation between generations and serves identical
requests from the Studio cache keyed by model identity, prompt hash, parameters and seed.
Seeds are derived in the namespace `studio-live-v1`, so live outputs never collide with
research seeds. The result is written to `studio/live_runs/<job>.json`.

There is no token streaming: progress is the real count of finished generations.

### Recorded comparison path

`GET /api/experiments/{evaluation}/outcomes?query_id=…&actions=…&replicate=…` returns
`outcome_views` for the selected actions, including every constituent sample, agreement
matrices and labels with source and status. Nothing is generated.

## Frontend (`frontend/`)

| Path | Role |
| --- | --- |
| `src/app/` | Router (lazy pages), query client, navigation model |
| `src/layouts/AppShell.tsx` | Sidebar (collapsible, rail below 1024 px, drawer below 768 px), top bar with breadcrumb, version, backend status and theme toggle, skip link |
| `src/pages/` | Overview, Playground, QueryAnalyzer, Comparison, Experiments, RunExplorer, Methodology, NotFound |
| `src/features/` | Answer cards and sample views, job panel, question input |
| `src/components/` | UI primitives, drawer (Radix Dialog), chart component (Recharts) with table view, CSV export and text summary, brand |
| `src/services/` | Typed API client, TanStack Query hooks, display formatting |
| `src/styles/index.css` | Design tokens for the light and dark palettes, chart series colours, reduced motion |

Stack (pinned in `package-lock.json`): React 19, React Router 8, TanStack Query 5,
Recharts 3, Motion 15, Radix Dialog and Tooltip, Lucide icons, Tailwind CSS 4, Vite 8,
TypeScript 5.9, Vitest 5 and Playwright 1.63. Geist and Geist Mono are bundled locally.

### Visual system

- Palettes: light `#F7F8FA` background, `#FFFFFF` surface, `#182522` text, `#245C4A`
  accent; dark `#111614` background, `#191F1C` surface, `#E7ECE9` text, `#79B59B` accent.
  Dark mode is a separately selected palette, not an inversion. The theme persists in
  `localStorage` and is applied before first paint.
- Chart colours encode the method family only (single sample, multi-sample exact match,
  experimental semantic agreement), are identical on every page and passed an
  all-pairs colour-vision-deficiency check in both themes. Status colours are reserved for
  states and always paired with an icon and text.
- 4/8 px spacing, 6-10 px radii, monospace for IDs, seeds, configurations and numbers.

## Security and privacy

- Binds to `127.0.0.1`; no authentication, so it must not be exposed. A warning is printed
  for any other host.
- CORS allows only the configured dev-server origins, GET and POST.
- No endpoint takes a file path; static files are served only from the frontend build
  directory with path containment.
- Inputs are length-limited and schema-validated; unknown fields are rejected.
- Exports of recorded records carry a private-use notice and are not written anywhere by
  the server.
