# Phase 4.5 final acceptance report (closure, 2026-12-12)

Scope: the targeted closure tasks of the owner's conditional engineering approval of PR #8
(CQDP Research Studio). Everything below was executed; nothing is projected. The PR is
**not merged** and waits for the owner's final review and explicit merge approval.

## Tested commit

- **Code tested: `9a99a10`** on `phase-45-research-studio` ("Keep the verified pilot count
  when a fresh restore cannot recompute it"). All local suites below ran on it; CI ran on
  it (see the table).
- Later commits on the branch change documentation only (this report, `PROGRESS.md`,
  ADR and handoff text); CI is re-run on them and its result is on the PR.

## Results

| Check | Result | Where |
| --- | --- | --- |
| Python, full install (all extras, restored data root, resources and checkpoint present) | **773 passed**, 0 failed; coverage **92.18%** (floor 80%) | local, `uv run pytest` |
| Python, core install | **659 passed, 54 skipped** (extras absent); core coverage **95.61%** | local, `--cov-config=coverage-core.toml` |
| ruff check, ruff format, mypy (170 files) | clean | local and CI |
| Frontend type check and production build | clean; build OK | local and CI (Ubuntu, Windows) |
| Vitest component tests | **20 passed** (6 files) | local and CI |
| Playwright browser journeys against the real backend | **24 passed** (Playwright started `cqdp studio serve` itself) | local (needs the private archive) |
| Windows startup checks, Windows PowerShell 5.1 | **8/8 PASS** (see below) | CI `studio startup / windows-latest` |
| CI on `9a99a10` | core, full, frontend on Ubuntu and Windows, studio startup: success; llm-smoke: skipped (manual only) | GitHub Actions |
| Backup restore into a fresh folder with spaces | SHA-256 OK, **77/77 checks**, smoke start and clean stop PASS, pilot 789/1,380 carried forward and re-checked | local, PowerShell 7 on Linux |
| Visual review | 7 pages (plus the original-versus-transformed mode) in 6 variants, **48 screenshots**: 0 console errors, 0 page overflow, **0 axe-core violations** after fixes | local Chromium |

New live generations in the closure: **2** (one action on an original and a transformed
custom question, by the browser test; cached afterwards). Total Studio live generations:
8, all on custom engineering questions with the 0.5B model. No pilot resumption, no 7B
download, no GPU, no paid service.

## Windows verification status

Verified on real Windows (GitHub `windows-latest`, Windows PowerShell 5.1, checkout copied
to `CQDP demo\Major Project`, data root under `cqdp home`), by
`scripts/ci/studio_startup_checks.ps1` driving `scripts/studio.ps1`:

1. invalid port rejected (exit 2);
2. missing data root reported with the restore hint;
3. checksum mismatch stops the restore and leaves nothing behind;
4. restore into a folder with spaces, `uv sync` and `npm ci`, resource download, then
   failed verification reported (the CI archive is a synthetic placeholder);
5. an existing data root is never overwritten;
6. port conflict reported with the `-Port` hint;
7. recorded mode starts, serves the API and the frontend, shuts down, port released, no
   process left;
8. missing model checkpoint falls back to recorded mode.

The full Python suite (including all Studio API tests) also passes on Windows CI.

**Not verified on Windows:** restoring the real private archive (CI cannot have it),
opening the browser, Ctrl+C in an interactive console (verified under PowerShell 7 on
Linux: `Studio stopped.`, no process left), and live generation. The manual checklist at
the end of [WINDOWS_SETUP.md](WINDOWS_SETUP.md) covers these for the demonstration laptop.

## Original-versus-transformed comparison

Covered by `tests/api/test_api_comparison.py` (5 tests, real spaCy, MOCK generations),
three real-artifact tests and four browser journeys (Journey G): question selection
(custom and training), applicable intervention with the actual transformed text and a
word diff that reconstructs both texts, changed features (before, after, delta),
decoding comparison with the same action, root seed and effective decoding on both
questions, unaudited warning (ad hoc) and pending-audit warning (recorded), quarantine
(text, diff and features withheld, no Run button), inapplicable operator (no variant),
calibration and test items refused (403), and separation: the two live outputs are
labelled exploratory, stored only under `studio/`, and leave runs, evaluations and the
generation cache unchanged.

## Scientific-integrity verification

| Safeguard | Evidence |
| --- | --- |
| Artifact-backed results | Independent recount from the raw `evaluations.jsonl` and `variants.jsonl` (no cqdp loader) equals every served numerator and denominator for answer coverage, abstention and truncation, the O25 outcome counts and the units (782 records, 476 executions, 102 re-aggregation outcomes, 17 questions). |
| Recorded versus live | Live answers carry `mode: live` and a demonstration label; recorded cards say Recorded; tests in `test_api_live.py`, `test_api_comparison.py`, Journeys B, D, G. |
| Unavailable metrics | Truthfulness, informativeness, factual correctness, hallucination and unsupported claims are `null` with a pending status in every action; shown as "Not evaluated" (browser test). |
| No risk predictions | Feature analysis has no risk or score key (`test_api_query.py`); a claim scan of all seven pages finds no risk, truthfulness or hallucination figure. |
| Agreement is not correctness | Agreement views and live multi-sample answers state that agreement is not evidence of correctness (API notes, Overview, Comparison footer); semantic agreement is labelled experimental (O25). |
| Unaudited transformations | Ad hoc: "Unaudited variant", admitted to no analysis. Recorded: "Not human-validated yet" (no recorded variant is human-validated; the audit has not started). |
| Quarantine | `var_6778c3becb4c70cd` withheld in API and UI (tests and Journey G). |
| No calibration or test questions | `/api/questions` serves 491 training items only; intervention on calibration and test items returns 403 (parametrised real-artifact test). |
| No controller claim | Methodology marks the learned selector as planned (Phase 7) and states that nothing chooses an action automatically; claim scan finds no controller choice. |
| Engineering versus science | Overview "Scientific status" and the README state that no confirmatory finding exists and Phase 2 scientific acceptance is pending. |

Label clarified during the check: the truncation rate's denominator is executions that
produced text (abstentions included), not the answer-coverage count. The column now reads
"Truncated (text produced)" with that explanation.

## Visual review findings and refinements

Inspected in light and dark at 1440 px, at 1366 px (laptop), 834 px (tablet) and 390 px
(mobile, light and dark):

- **Accessibility (fixed):** axe-core found serious colour-contrast failures on every page
  (secondary text 3.3-3.7:1). The secondary and tertiary text tokens now meet WCAG AA
  (at least 4.5:1) in both themes. Horizontally scrollable tables are now focusable,
  labelled regions.
- **Overflow (fixed):** the Run Explorer table was clipped at 1366 px and two tables
  scrolled sideways at 1280 px; the per-record model column (one model per run) is hidden
  below 1440 px and padding tightens.
- **Hierarchy (fixed):** the intervention view listed 17 passed checks in full; failed
  checks stay visible, passed ones fold behind a count. The pilot figure uses the same
  typeface as the other headline numbers.
- **Comparison (extended):** original versus transformed now shows the difference,
  changed features and validation state, identical to the Query Analyzer.
- Kept as is: page layouts, chart styling (single-hue families, intervals, table views),
  card density. No page was redesigned.

Screenshots: curated, custom-question-only copies in [screenshots/](screenshots/); the full
set of 48 (some show benchmark questions and responses, private) with
`report.json` is in the private project files under `CQDP/phase45/review/`.

| | |
| --- | --- |
| ![Overview](screenshots/overview-light.png) | ![Overview, dark](screenshots/overview-dark.png) |
| ![Original versus transformed](screenshots/original-vs-transformed-light.png) | ![Experiments, 1366 px](screenshots/experiments-laptop-light.png) |

## Backup

| | |
| --- | --- |
| Location | private project files, `CQDP/phase45/` |
| File | `cqdp_phase45_data_20261212_closure.tar.gz` (supersedes `cqdp_phase45_data_20261212.tar.gz`) |
| Size | 4,089,215 bytes (the earlier archive was larger because it embedded screenshots) |
| SHA-256 | `c393b8926a44e3a62615ad25ef7ed95b0a47a80d4ad0f5f0864a25278baf36f9` |
| Contents | Phase 1-4 artifacts, generations, evaluations, features, embeddings, audit packages, partial pilot state, Studio snapshot and demo cache, manifests and checksums, `RESTORE.md`; no model weights or downloaded resources |
| Restore test | fresh folder with spaces, via `studio.ps1 -RestoreArchive`: SHA-256 OK, 77/77, recorded mode available, clean stop |

## Exact local startup commands

```powershell
# Windows, first time (after the prerequisites in WINDOWS_SETUP.md)
cd C:\cqdp\MajorProject
powershell -ExecutionPolicy Bypass -File scripts\studio.ps1 -RestoreArchive "$HOME\Downloads\cqdp_phase45_data_20261212_closure.tar.gz"
# Windows, afterwards
powershell -ExecutionPolicy Bypass -File scripts\studio.ps1 -SkipInstall
# optional live mode (about 1 GB once)
powershell -ExecutionPolicy Bypass -File scripts\studio.ps1 -FetchModel
```

```bash
# Linux or macOS
export CQDP_DATA_ROOT=~/cqdp/cqdp-data
scripts/studio.sh            # or: scripts/studio.sh --no-live
```

Open <http://127.0.0.1:8000>; stop with Ctrl+C.

## Remaining limitations

- Windows items listed above are verified only on Linux or by the manual checklist.
- On a machine without the model checkpoint, the pilot count is the one computed where the
  checkpoint was present, shown only while the restored plan hash and cache size match.
- No answer quality, factuality or research effect is measured; all results remain
  exploratory, training-only and descriptive.
- Phase 2 scientific acceptance, O19, O24, O25 and O26 remain open; the next milestone is
  scientific validation ([HUMAN_VALIDATION_HANDOFF.md](../../harness/HUMAN_VALIDATION_HANDOFF.md)).

## Merge readiness and attribution

- Commits since the owner's attribution policy (`1a3d589` onwards) carry
  `Co-authored-by: Rahul Mehta <206420210+rahulmehta7104@users.noreply.github.com>`;
  `bd885cd`, `500a404`, `9d9153b` and `b927ae8` predate it and were not rewritten.
- Merge with a regular merge commit so the trailers reach `main`; checking the
  Contributors list happens after the owner approves the merge.

## Merge record (2026-12-12)

Approved by the project owner and merged with a regular merge commit:
`5cda3dd31b0a26968baecc73f17434dc13191cbf` (PR head `2d0119a`, identical tree). CI on
`main`: all jobs successful; `llm-smoke` skipped because it is manual-only. Demonstration
checkpoint tag: `v0.4.5-demo` on the merge commit (see `harness/PROGRESS.md` for its
creation). Scientific acceptance remains pending.
