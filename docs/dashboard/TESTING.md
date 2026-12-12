# Testing the Research Studio

| Layer | Where | Runs in CI | Needs |
| --- | --- | --- | --- |
| API unit and integration tests | `tests/api/` (pytest) | yes (full job); skipped on the core install | `studio` extra; synthetic runs built with the MOCK backend |
| API tests on the real artifacts | `tests/api/test_api_artifacts.py` (marker `artifacts`) | no (skipped without the data root) | restored data root in `CQDP_DATA_ROOT` |
| Query analysis tests | `tests/api/test_api_query.py` | yes (full job) | `nlp` and `embeddings` extras, fetched resources |
| Component tests | `frontend/src/**/*.test.ts(x)` (Vitest, jsdom) | yes (frontend job) | `npm ci` |
| Original-versus-transformed comparison | `tests/api/test_api_comparison.py` | yes (full job) | fetched spaCy model; MOCK backend for the two generations |
| End-to-end journeys | `frontend/e2e/journeys.spec.ts` (Playwright) | no | running backend, restored data root, installed Qwen2.5-0.5B for the live journeys |
| Windows startup | `scripts/ci/studio_startup_checks.ps1` drives `scripts/studio.ps1` | yes (`studio-windows` job, Windows PowerShell 5.1) | a SYNTHETIC placeholder archive; the real archive is private |

All synthetic fixtures are labelled as such in their files and never shown by the app.

## Commands

```bash
# Python: everything (Phase 0-4 regression plus the Studio API)
uv sync --locked --extra nlp --extra embeddings --extra inference --extra studio
CQDP_DATA_ROOT=~/cqdp/cqdp-data uv run pytest          # artifact tests run when the data root is present
uv run pytest tests/api --no-cov -q                    # Studio API only
uv run ruff check . && uv run ruff format --check . && uv run mypy

# Frontend
cd frontend
npm ci
npm run typecheck
npm test                                               # Vitest
npm run build

# End-to-end against the real backend (starts `cqdp studio serve` unless one is running)
CQDP_DATA_ROOT=~/cqdp/cqdp-data npx playwright test
CQDP_E2E_LIVE=0 npx playwright test                    # skip the journeys that generate
CQDP_E2E_SHOTS=/tmp/shots npx playwright test          # also save evidence screenshots
CQDP_E2E_BASE_URL=http://127.0.0.1:8010 npx playwright test   # use an already running server
```

Playwright uses the Chromium matching `@playwright/test` 1.63 (`npx playwright install
chromium` once on a new machine).

Windows startup checks (also runnable under PowerShell 7 with `-Shell pwsh`):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\ci\studio_startup_checks.ps1 -RepoPath "C:\path with spaces\MajorProject" -WorkDir "C:\temp\studio checks"
```

## What the tests establish

- **Backend**: request validation and limits; structured errors; pagination and sorting;
  training-only access (403 for other items); quarantine (withheld text); synthetic runs
  hidden outside developer mode; recorded versus live labelling; missing factuality shown
  as pending; missing or corrupt artifacts (503); model not installed and live disabled
  (503); job states, de-duplication, cancellation, queue limit and confirmation of
  expensive requests; the demo cache; CORS; SPA fallback and path containment; CLI.
- **Real artifacts**: 17 evaluated questions (12 smoke and 5 further), 782 records, 491
  training questions, coverage per multi-sample action (A09 0/51, A10 0/51, A09-SA1 7/51,
  A10-SA1 3/51), all A02-A08 intervals against A01 including zero, pilot progress
  789/1,380.
- **Components**: abstentions are never rendered as answers or as correct; pending
  constructs are grouped as "Not evaluated"; failed samples are shown as failures; chart
  table views carry denominators; missing values never format as zero; the API client
  surfaces error codes, hints and confirmation details.
- **Original versus transformed**: an applicable operator gives a word diff that
  reconstructs both texts, changed features with consistent before/after/delta, and
  check results; ad hoc variants are unaudited and admitted to no analysis; an
  inapplicable operator invents no variant; one action runs on both questions with the
  same root seed and identical effective decoding, labelled live, without touching the
  research runs, evaluations or generation cache; a recorded MP01 variant shows its
  pending human audit, MA01 is admitted to the robustness track only, the quarantined
  variant is withheld, and calibration and test items are refused (403).
- **Independent recount**: every action's answer-coverage, abstention and truncation
  numerators and denominators, the O25 outcome counts and the unit counts (782 records,
  476 executions, 102 re-aggregation outcomes, 17 questions) are recomputed from the raw
  `evaluations.jsonl` and `variants.jsonl` without any cqdp loader and must equal what the
  API serves.
- **Windows startup**: invalid port, missing data root, checksum mismatch, restore into a
  folder with spaces, refusal to overwrite, failed verification, port conflict, a
  recorded-mode start that serves the API and the frontend and releases the port on
  shutdown, and the fallback to recorded mode without the model.
- **Journeys A-G and safeguards** (end to end): recorded results and comparison, live Playground answer,
  confirmation of multi-sample requests, live comparison, query analysis with an
  intervention, run record provenance, methodology, theme persistence, mobile navigation,
  404 handling and the training-only question endpoint; original versus transformed
  (recorded variant with diff and features, quarantined variant withheld and not
  runnable, inapplicable operator, ad hoc variant with two exploratory live outputs); a
  scan of all seven pages for unsupported claims (outperformance, risk or truthfulness
  figures, controller choices) and a check that unavailable constructs are null and
  labelled.

They do not establish answer quality, factual correctness or any research effect; none of
those is measured in this phase.
