# CQDP Research Studio (Phase 4.5, version 0.45.0)

A local research demonstration of the CQDP pipeline: recorded Phase 3 generations and
Phase 4 evaluations, live generation with the lightweight demonstration model (frozen), the 38 Phase 2
query features and the governed intervention operators. It is a demonstration, not an
evaluation tool and not a product: it computes no research quantity of its own, shows
unavailable constructs as **Not evaluated** (never as zero), assigns no
hallucination-risk score and selects no decoding action automatically (Phase 7).

The owner replaced the Streamlit plan in [the original Phase 4.5 specification](../research/phase4_5_dashboard.md)
with a React frontend and a FastAPI backend on 2026-12-12. The display rules of that
specification and of the [Phase 4.5 handoff](../../harness/PHASE4_5_HANDOFF.md) still apply.

| Document | Contents |
| --- | --- |
| This file | Requirements, setup, starting the Studio, configuration, troubleshooting |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Components, data flow, recorded and live modes, jobs, security |
| [API.md](API.md) | Every endpoint, its parameters, limits and error format |
| [TESTING.md](TESTING.md) | Backend, component and end-to-end tests and how to run them |
| [DEMO_WALKTHROUGH.md](DEMO_WALKTHROUGH.md) | A ten-minute university demonstration script |
| [PHASE45_REPORT.md](PHASE45_REPORT.md) | Implementation and acceptance report with actual test results and screenshots |

![Overview, light theme](../screenshots/overview-light.png)

Current screenshots are in [`docs/screenshots/`](../screenshots/); the Phase 4.5 acceptance
screenshots in [`screenshots/`](screenshots/) are kept unchanged as the record of that review.

## Requirements

| Tool | Version | Notes |
| --- | --- | --- |
| Python | 3.11 (`.python-version`) | installed by uv |
| uv | 0.11.32 or newer | |
| Node.js | 20.19 or newer (22 LTS recommended; tested with 22.23.5) | for the frontend build only |
| npm | the one shipped with Node | `frontend/package-lock.json` pins every package |
| Browser | a current Chromium, Firefox or Safari | |

Disk: about 2.5 GB for the Python extras and models, 200 MB for `frontend/node_modules`.
No GPU. After setup the Studio works offline: fonts are bundled, there is no CDN, analytics
or external call.

### Data

The Studio reads the restored Phase 1-4 data root (`CQDP_DATA_ROOT`, default
`~/cqdp/cqdp-data`). It is **private**: restore it from the backup archive in the project
shared folder (`CQDP/phase45/` or, before this phase, `CQDP/phase4/`), never from Git:

```bash
mkdir -p ~/cqdp && cd ~/cqdp
sha256sum -c cqdp_phase45_data_<date>.tar.gz.sha256
tar -xzf cqdp_phase45_data_<date>.tar.gz          # creates ~/cqdp/cqdp-data
```

Model weights and resources are not in the archive. Fetch them once (size and SHA-256
verified; the 0.5B demonstration model only, never a 7B model):

```bash
uv sync --locked --extra nlp --extra embeddings --extra inference --extra studio
uv run cqdp resources fetch   # spaCy model and MiniLM encoder (about 105 MB)
uv run cqdp models fetch      # Qwen2.5-0.5B-Instruct (about 1 GB), needed for live mode only
```

## Starting the Studio

On Windows, start with the [beginner Windows setup guide](WINDOWS_SETUP.md): it covers the
prerequisites, the archive restore (`-RestoreArchive`), recorded and live modes,
troubleshooting and a local verification checklist.

One command checks the tools, installs the locked dependencies, verifies the restored
artifacts, builds the frontend, starts the API on `127.0.0.1:8000` (which also serves the
built frontend) and opens the browser:

```bash
scripts/studio.sh              # Linux and macOS
scripts/studio.sh --no-live    # recorded mode only; the model is never loaded
scripts/studio.sh --dev        # API on :8000 and the Vite dev server with hot reload on :5173
```

```powershell
powershell -ExecutionPolicy Bypass -File scripts\studio.ps1          # Windows
powershell -ExecutionPolicy Bypass -File scripts\studio.ps1 -NoLive
powershell -ExecutionPolicy Bypass -File scripts\studio.ps1 -Dev
```

The same steps by hand:

```bash
uv sync --locked --extra nlp --extra embeddings --extra inference --extra studio
uv run cqdp studio verify            # 77 integrity checks, writes studio/verification_snapshot.json
(cd frontend && npm ci && npm run build)
uv run cqdp studio serve             # http://127.0.0.1:8000, API docs at /api/docs
```

`cqdp studio verify` re-validates the dataset build and split, resources, both finalised
runs, the generation cache, both evaluations and the paused pilot's plan and progress. It
runs no inference. The Overview page shows its result and time.

### Recorded and live modes

- **Recorded mode** (the primary demonstration) reads finalised runs and evaluations. No
  model is loaded and nothing is generated. Works with `--no-live` and without the model.
- **Live mode** loads Qwen2.5-0.5B-Instruct once, on the first live request (about 2 s from
  a warm disk cache, more on a cold one), and reuses it. One job runs at a time, at most four
  are queued, and requests above three CPU generations need explicit confirmation. Live
  outputs are labelled "Live", cached under `<data root>/studio/live_cache` and recorded
  under `<data root>/studio/live_runs`, apart from the research artifacts; they never enter
  an experiment.

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `CQDP_DATA_ROOT` | `~/cqdp/cqdp-data` | restored data root (same as the CLI) |
| `CQDP_PROJECT_ROOT` | current directory | repository root (configs) |
| `CQDP_STUDIO_LIVE` | `1` | `0` disables live inference (same as `--no-live`) |
| `CQDP_STUDIO_ORIGINS` | `http://127.0.0.1:5173,http://localhost:5173` | CORS origins for the dev server |
| `CQDP_STUDIO_FRONTEND_DIST` | `frontend/dist` if built | directory of the built frontend |
| `CQDP_STUDIO_MAX_QUESTION_CHARS` | `500` | question length limit |
| `CQDP_STUDIO_MAX_NEW_TOKENS` | `256` | upper limit for `max_new_tokens` |
| `CQDP_STUDIO_CPU_THREADS` | PyTorch default | CPU threads for live generation |
| `CQDP_STUDIO_DEVELOPER_MODE` | `0` | `1` also lists synthetic (mock) runs, clearly marked |
| `CQDP_STUDIO_PORT` | `8000` | port used by `scripts/studio.sh` |
| `CQDP_API_URL` | `http://127.0.0.1:8000` | API target of the Vite dev-server proxy |
| `VITE_API_BASE` | empty (same origin) | API base URL baked into a frontend build |

Ports: 8000 (API and built frontend), 5173 (dev server only). The server binds to
`127.0.0.1`; `cqdp studio serve --host 0.0.0.0` warns, because the Studio has no
authentication and serves private research data. Do not expose it publicly.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| Top bar shows "Backend offline" | The API is not running or not on port 8000. Start `uv run cqdp studio serve`; in dev mode check `CQDP_API_URL`. |
| "Recorded artifacts are unavailable" | `CQDP_DATA_ROOT` does not point at the restored data root, or verification failed. Run `uv run cqdp studio verify` and read the failing group. |
| `the studio extra is not installed` | `uv sync --locked --extra studio` (plus the other extras for analysis and live mode). |
| Live mode says "not installed" | Run `uv run cqdp models fetch`. The Studio never downloads a model itself. |
| Query Analyzer error about resources | Run `uv run cqdp resources fetch` and `uv run cqdp resources validate`. |
| First analysis or generation is slow | spaCy, the encoder and the model load on first use (a few seconds); later requests reuse them. |
| `429` "inference jobs are already queued or running" | Four jobs are active; wait, or cancel one on its job panel. |
| Port 8000 in use | `uv run cqdp studio serve --port 8010` (and `CQDP_API_URL=http://127.0.0.1:8010` for the dev server). |
| Windows: script blocked | Use `powershell -ExecutionPolicy Bypass -File scripts\studio.ps1`. |
| Blank page after a frontend change | Rebuild with `npm run build` in `frontend/`; the server serves `frontend/dist`. |
