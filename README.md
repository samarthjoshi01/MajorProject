# CQDP: Controlled Query-Conditioned Decoding Policies

CQDP is a final-year research project on hallucination-resistant LLM generation. It studies whether controlled linguistic properties of a query change the hallucination, quality and compute trade-offs of decoding actions on a frozen LLM, and whether a lightweight constrained selector can exploit that on unseen queries.

**Status: Phase 0 (foundation) and Phase 1 (dataset engineering) approved and completed, merged into `main` on 2026-12-10. Phase 2 (controlled query interventions and linguistic features): engineering approved and merged into `main` on 2026-12-10 ([ADR 0005](docs/decisions/0005-phase2-closure.md)); scientific acceptance is pending because the human audit has not started, so no operator is accepted. Phase 3 (frozen LLM inference and decoding engine): engineering conditionally approved and merged into `main` on 2026-12-12 ([ADR 0006](docs/decisions/0006-phase3-inference-engine.md)); Phase 4 (hallucination evaluation and preliminary pilot): engineering conditionally approved and merged into `main` on 2026-12-12 ([ADR 0007](docs/decisions/0007-phase4-evaluation.md)); human annotation is deferred until after Phase 4.5 ([PLANS.md](PLANS.md)). Phase 4.5 (CQDP Research Studio, a local React and FastAPI research demonstration): implemented on `phase-45-research-studio` on 2026-12-12, engineering approved and merged into `main` on 2026-12-12 (merge `5cda3dd`), demonstration checkpoint `v0.4.5-demo`; scientific acceptance pending like every earlier phase ([ADR 0008](docs/decisions/0008-phase45-research-studio.md)).** The TruthfulQA pipeline builds a versioned, deduplicated dataset with a leakage-safe train, calibration and test split. Phase 2 adds rule-based query variants for the training partition, 38 interpretable query features, frozen MiniLM sentence embeddings, automated semantic, manipulation and answer-leakage checks, and blind human-audit packages (a preliminary 62-row audit and the full 312-row plan). Phase 3 adds a reproducible inference engine for frozen open-weight LLMs (Hugging Face Transformers on CPU PyTorch) with the approved decoding actions A01-A10, multi-sample consistency, content-addressed caching and resumable runs; its only real outputs so far are CPU generations from Qwen2.5-0.5B-Instruct on 17 training questions. Phase 4 adds an evaluation pipeline with provisional, reference-based automatic signals (abstention, coverage, agreement with TruthfulQA references) and an experimental semantic-agreement aggregation for A09/A10 (O25); truthfulness, informativeness and hallucination are not measured yet (no approved judge, human annotation deferred). No research result exists yet ([pilot results](docs/evaluation/pilot_results.md)). Publication novelty is not established ([R10 literature audit](docs/literature/README.md)). The research design is in [`docs/research/`](docs/research/), the milestone plan in [`PLANS.md`](PLANS.md), working rules in [`AGENTS.md`](AGENTS.md) and approved versus provisional decisions in [`docs/decisions/`](docs/decisions/README.md).

## Requirements

- Python 3.11 (pinned in `.python-version`)
- [uv](https://docs.astral.sh/uv/) 0.11.32 or newer
- No GPU. Core installs need no ML library. Phase 2 commands need the optional `nlp` extra (spaCy, wordfreq, NumPy); embeddings also need the `embeddings` extra (CPU-only PyTorch from the official PyTorch index, Transformers, Sentence Transformers; about 1 GB). Phase 3 generation needs the `inference` extra (CPU PyTorch, Transformers, safetensors; the same locked versions). See [Phase 2 resources](docs/research/phase2_resources.md) and [Phase 3 models](docs/inference/models.md).
- Phase 4.5 Research Studio: the optional `studio` extra (FastAPI, Uvicorn) and Node.js 20.19 or newer (22 LTS recommended) for the frontend build. See [docs/dashboard/](docs/dashboard/README.md).
- Network use is limited to three explicit commands: `cqdp data fetch` (one pinned TruthfulQA file, about 220 KB), `cqdp resources fetch` (the pinned spaCy model, 12.8 MB, and the pinned MiniLM encoder files, 91.6 MB) and `cqdp models fetch` (only models whose configuration approves the download; currently Qwen2.5-0.5B-Instruct, 1.0 GB). All verify sizes and SHA-256 checksums; everything else runs offline.

## Setup

```bash
uv sync --locked              # core: Phase 0 and Phase 1
uv sync --locked --extra nlp  # adds spaCy, wordfreq and NumPy for Phase 2
uv sync --locked --extra nlp --extra embeddings  # also CPU PyTorch and sentence-transformers
uv sync --locked --extra inference                # Phase 3: CPU PyTorch and Transformers
```

`--locked` installs exactly the versions in `uv.lock` and fails if the lockfile is out of date with `pyproject.toml`.

## Commands

```bash
uv run cqdp --help
uv run cqdp version
uv run cqdp env                  # privacy-safe environment report (JSON)
uv run cqdp env --probe-gpu      # also queries nvidia-smi, if present
uv run cqdp config validate configs/base.yaml
uv run cqdp config hash configs/base.yaml
```

`cqdp env` reports Python, OS, CPU count, total RAM and package versions. It never reports the hostname, user name, home or interpreter paths, environment variables or GPU serial numbers.

## Dataset pipeline (Phase 1)

```bash
uv run cqdp data fetch      # download the pinned TruthfulQA file and verify its SHA-256 (network)
uv run cqdp data build      # validate, normalise, identify, deduplicate (offline)
uv run cqdp data split      # grouped, stratified 60/20/20 train/calibration/test split (offline)
uv run cqdp data validate   # 19 checksum, lineage, reproducibility, reference and leakage checks (offline)
uv run cqdp data report     # descriptive report and manifest bundle under data/manifests/
```

Defaults: `configs/data/truthfulqa_generation.yaml` (source pinned to a Hub commit and file checksum, near-duplicate settings, and the curation review file `configs/data/reviews/truthfulqa_generation_review_v1.yaml`) and `configs/data/split_grouped_60_20_20.yaml` (split protocol). Outputs go under `CQDP_DATA_ROOT`. Every artifact is content-addressed and never overwritten: re-running a stage reports `unchanged`, and a different result for the same ID stops with a conflict error. Exit codes: 0 success, 1 failure (for example a failed check), 2 invalid input or configuration.

Later stages read data with `cqdp.data.loading.load_partition`, which verifies checksums, reruns the leakage checks and refuses the final test partition unless `allow_final_test=True`. Any stage that derives labels from reference answers must first call `cqdp.data.references.require_resolved_references`, because two items have contradictory references that are recorded as unresolved.

Documentation: [source verification](docs/data/truthfulqa_source.md), [schema](docs/data/dataset_schema.md), [deduplication](docs/data/deduplication.md), [split protocol](docs/data/split_protocol.md), [ADR 0002](docs/decisions/0002-phase1-dataset-engineering.md), [ADR 0003](docs/decisions/0003-phase1-closure.md).

## Interventions and features (Phase 2; engineering approved, scientific acceptance pending)

Every Phase 2 command works on the training partition only: `--sample pilot` (40 items, one per leakage group) or `--sample train` (491 items). No option selects calibration or test data.

```bash
uv run cqdp resources fetch               # download and verify the pinned spaCy model and MiniLM files (network)
uv run cqdp resources validate            # recheck resource checksums and installed packages
uv run cqdp interventions generate --sample train   # apply ORIGINAL, MP01-MP04 and MA01-MA02 once per item
uv run cqdp features extract --sample train         # 38 registry features for every original and variant query
uv run cqdp interventions validate --sample train   # manipulation checks and answer-leakage audit
uv run cqdp features validate --sample train        # 18 artifact, separation and recomputation checks
uv run cqdp interventions report --sample train     # text-free report bundle under data/manifests/phase2/
uv run cqdp embeddings encode --sample train        # frozen MiniLM embeddings (embeddings extra)
uv run cqdp embeddings validate --sample train      # shape, coverage, finite, normalised, full repeatability
uv run cqdp audit export                            # preliminary audit sheets (62 rows) and annotation guide
uv run cqdp audit export --audit-config configs/interventions/audit_v1.yaml   # the full 312-row plan
uv run cqdp audit import SHEET --reviewer-id R1 --role review --attest-human-review
uv run cqdp audit report
```

Operators are deterministic rules on a spaCy parse; no LLM or API is used. Analysis roles (MP01 and MP02 primary candidates; MP03 and MP04 exploratory; MA01 and MA02 an exploratory robustness track) and quarantined variants are set in `configs/interventions/governance_v1.yaml`, outside every generation ID. Meaning-preserving (MP) and meaning-altering (MA) variants are separate tracks, and MA variants never inherit reference answers. A candidate is accepted only by the human audit, whose targets are fixed in `configs/interventions/audit_v1.yaml`. Automated checks can reject but never accept. Analysis code must read variants through `cqdp.phase2.usable` (or check counts with `cqdp interventions usable --sample train`), which enforces the roles and the quarantine; the raw loaders return every record for reports and audits.

Documentation: [operators](docs/interventions/operators.md), [feature registry](docs/features/feature_registry.md), [annotation guide](docs/interventions/annotation_guide.md), [resources](docs/research/phase2_resources.md), [ADR 0004](docs/decisions/0004-phase2-interventions-and-features.md), [literature audit and reference corrections](docs/literature/README.md).

## Configuration

Configuration files hold logical, portable settings only, validated by Pydantic with unknown keys, duplicate YAML keys and loose type coercion rejected.

- **Logical paths** such as `paths.data_dir: data` are relative to the project root and use forward slashes. Absolute, home-relative, Windows-drive and `..` paths are rejected.
- **Runtime locations** that differ per machine are set with environment variables and never written into configs:
  - `CQDP_DATA_ROOT`: where data lives on this machine (defaults to `<project root>/data`)
  - `CQDP_RUNS_ROOT`: where run outputs go (defaults to `<project root>/runs`)
- **Config hash:** SHA-256 of the canonical JSON form of the validated config, including defaults. Comments, key order, whitespace and explicitly written defaults do not change it; runtime environment variables never enter it.

## Checks

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

pytest reports total coverage with branch measurement enabled (minimum 80%) and blocks all network access during the test run. Phase 2 tests replay real spaCy parses of synthetic sentences recorded in `tests/fixtures/`, so they need no model, so coverage is reported for two installs. Full install (`uv sync --locked --extra nlp --extra embeddings --extra inference`): `uv run pytest`, whole-package coverage, floor 80%. Core install (`uv sync --locked`): `uv run pytest --cov-config=coverage-core.toml`, coverage of the core modules only, floor 80%. Measured over the whole package, a core-only run is about 74%, below the floor, because the Phase 2 modules need the extras; that number is reported, not hidden. Phase 3 coverage: the inference modules except the Transformers backend count as core; the backend is tested with a tiny in-memory model in the full install (`--extra inference`), and tests marked `llm` use the fetched Qwen2.5-0.5B-Instruct checkpoint and are skipped when it is absent (CI runs them only in the manual `llm-smoke` job). Measured on 2026-12-12 (Phase 4): full install with all extras and both resources and the checkpoint fetched, 726 passed, 0 skipped, 93.77%; core install, 658 passed, 48 skipped, 95.64% of the core modules. Tests marked `resources` use the fetched spaCy model or encoder and are skipped when those are absent; CI runs a `core` and a `full` job on Ubuntu and Windows; the full job fetches both pinned resources so these tests run there. The same checks run in GitHub Actions on Ubuntu and Windows (`.github/workflows/ci.yml`).

## Inference engine (Phase 3; engineering approved and merged)

Generation runs use original questions from the approved training partition only. No command scores correctness. See [docs/inference/](docs/inference/README.md).

```bash
uv run cqdp models list                   # pinned models and whether their download is approved
uv run cqdp models fetch                  # download and verify Qwen2.5-0.5B-Instruct (1 GB, network)
uv run cqdp models validate --load        # offline checksums, load, frozen, chat template
uv run cqdp models estimate --model-spec configs/models/qwen2.5-7b-instruct.yaml   # theoretical memory
uv run cqdp decoding list                 # actions A01-A10 with their explicit parameters
uv run cqdp decoding validate --model-spec configs/models/qwen2.5-0.5b-instruct.yaml  # effective processors
uv run cqdp inference run                 # plan and run the smoke experiment (cached draws skipped)
uv run cqdp inference resume              # continue an interrupted run
uv run cqdp inference status | validate | report | reproduce
uv run cqdp inference generate --question "..." --action A09   # ad hoc, not stored, not evaluated
```

## Evaluation (Phase 4; engineering conditionally approved and merged)

Evaluates finalised runs against the approved training references only; never reruns inference and never labels truthfulness or hallucination without a validated evaluator. See [docs/evaluation/](docs/evaluation/README.md).

```bash
uv run cqdp evaluation run --run <run_id>                     # immutable, text-free evaluation records
uv run cqdp evaluation validate --evaluation <evaluation_id>  # 16 integrity, join, O19 and denominator checks
uv run cqdp evaluation report --evaluation <evaluation_id>    # action-wise rates with cluster-bootstrap intervals
uv run cqdp evaluation compare --evaluation <evaluation_id> --baseline A01
```

## Research Studio (Phase 4.5; engineering approved, demonstration checkpoint `v0.4.5-demo`)

**Windows laptop, first time:** follow the [beginner Windows setup guide](docs/dashboard/WINDOWS_SETUP.md). After setup the simplest start is `powershell -ExecutionPolicy Bypass -File scripts\studio.ps1`; recorded mode needs no language model, GPU or paid service.

A local demonstration over the recorded Phase 3 runs and Phase 4 evaluations, with live generation on the pinned 0.5B engineering model, query analysis and the governed interventions. It shows unavailable constructs as "Not evaluated", never as zero, and selects no decoding action automatically (Phase 7). See [docs/dashboard/](docs/dashboard/README.md) and the [demo walkthrough](docs/dashboard/DEMO_WALKTHROUGH.md).

```bash
scripts/studio.sh                       # Linux/macOS: verify artifacts, build, serve on http://127.0.0.1:8000
scripts/studio.sh --no-live             # recorded mode only
# Windows: powershell -ExecutionPolicy Bypass -File scripts\studio.ps1 [-RestoreArchive <archive>] [-NoLive] [-FetchModel]
uv run cqdp studio verify               # 77 integrity checks over the restored data root; no inference
uv run cqdp studio serve                # API (docs at /api/docs) and the built frontend
```

The data root is private and restored from the backup in the project files, never from Git. After Phase 4.5 the next milestone is scientific validation (human annotation, evaluator approval, power analysis and a confirmatory protocol), not Phase 5: see [the handoff](harness/HUMAN_VALIDATION_HANDOFF.md).

## Repository layout

```text
src/cqdp/        package: cli, config, hashing, ids, seeding, envinfo
src/cqdp/data/   Phase 1 dataset pipeline (fetch, build, deduplication, split, validation, loading, report)
src/cqdp/resources/, nlp/, features/, interventions/, embeddings/, audit/, phase2/
                 Phase 2: pinned resources, spaCy analysis, feature registry, operators and checks,
                 frozen encoder, human-audit tooling, pipeline stages and CLI
src/cqdp/evaluation/  Phase 4: rubric, evaluators, O25 aggregation, metrics, reports, Phase 4.5 API
src/cqdp/inference/
                 Phase 3: model resources, prompting, decoding, backends, consistency, cache, runner
src/cqdp/api/    Phase 4.5: Research Studio API (FastAPI; optional studio extra)
frontend/        Phase 4.5: Research Studio frontend (React, Vite, TypeScript; pinned package-lock.json)
scripts/         Research Studio startup scripts (Linux/macOS and Windows)
tests/           unit tests (offline; synthetic fixtures only, labelled as such)
configs/         validated YAML configurations (data/, resources/, interventions/, models/,
                 decoding/, prompts/, experiments/)
docs/data/       dataset source, schema, deduplication and split documentation
docs/features/, docs/interventions/
                 feature registry, operator specifications and annotation guide
docs/literature/ R10 literature audit and reference corrections
docs/inference/  Phase 3 architecture, model and resource report, decoding specification
docs/evaluation/ Phase 4 architecture, rubric, evaluators, O19/O25 status, pilot results
docs/dashboard/  Phase 4.5 Research Studio: setup, architecture, API, testing, demo, report, screenshots
docs/research/   project specification, draft experiment protocol, Phase 2 resources, Phase 4.5 spec
docs/decisions/  decision log and architecture decision records
docs/source/     original proposal, synopsis and viva guide (local only, see its README)
docs/starter-kit/ original starter-kit README
harness/         PROGRESS.md build log and phase handoffs
```

Later phases add one module per pipeline stage only when that stage is implemented. Data (`data/`) and run outputs (`runs/`) stay out of Git, except the report bundles under `data/manifests/`, which hold counts, identifiers and checksums but no question or answer text. Embeddings, audit sheets, downloaded model resources, model weights and generated responses are never committed.

## Team

| Member | Role and responsibilities |
| --- | --- |
| Rahul Mehta ([GitHub](https://github.com/rahulmehta7104)) | **Research & Technical Lead.** Research conceptualization and methodology; system architecture and technical decision-making; LLM decoding and hallucination mitigation research; AI-assisted implementation and development across project phases; experimental design and evaluation methodology; implementation reviews, quality assurance and scientific validation; end-to-end project planning and coordination. |

Other team members and their responsibilities will be added here once agreed by the team. Commit history records further contributions.
