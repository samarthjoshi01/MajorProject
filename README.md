# CQDP: Controlled Query-Conditioned Decoding Policies

CQDP is a final-year research project on hallucination-resistant LLM generation. It studies whether controlled linguistic properties of a query change the hallucination, quality and compute trade-offs of decoding actions on a frozen LLM, and whether a lightweight constrained selector can exploit that on unseen queries.

**Status: Phase 0 (foundation) and Phase 1 (dataset engineering) approved and completed, merged into `main` on 2026-12-10. Phase 2 (controlled query interventions and linguistic features) is implemented on branch `phase-2-interventions-and-features`; its engineering was conditionally approved in the independent review of 2026-12-10 and the closure tasks are done ([ADR 0005](docs/decisions/0005-phase2-closure.md)). Its human audit has not started, so no operator is scientifically accepted. Phase 3 has not started.** The TruthfulQA pipeline builds a versioned, deduplicated dataset with a leakage-safe train, calibration and test split. Phase 2 adds rule-based query variants for the training partition, 38 interpretable query features, frozen MiniLM sentence embeddings, automated semantic, manipulation and answer-leakage checks, and blind human-audit packages (a preliminary 62-row audit and the full 312-row plan). No model output, experiment or result exists yet. Publication novelty is not established ([R10 literature audit](docs/literature/README.md)). The research design is in [`docs/research/`](docs/research/), the milestone plan in [`PLANS.md`](PLANS.md), working rules in [`AGENTS.md`](AGENTS.md) and approved versus provisional decisions in [`docs/decisions/`](docs/decisions/README.md).

## Requirements

- Python 3.11 (pinned in `.python-version`)
- [uv](https://docs.astral.sh/uv/) 0.11.32 or newer
- No GPU. Core installs need no ML library. Phase 2 commands need the optional `nlp` extra (spaCy, wordfreq, NumPy); embeddings also need the `embeddings` extra (CPU-only PyTorch from the official PyTorch index, Transformers, Sentence Transformers; about 1 GB). See [Phase 2 resources](docs/research/phase2_resources.md).
- Network use is limited to two explicit commands: `cqdp data fetch` (one pinned TruthfulQA file, about 220 KB) and `cqdp resources fetch` (the pinned spaCy model, 12.8 MB, and the pinned MiniLM encoder files, 91.6 MB). Both verify sizes and SHA-256 checksums; everything else runs offline.

## Setup

```bash
uv sync --locked              # core: Phase 0 and Phase 1
uv sync --locked --extra nlp  # adds spaCy, wordfreq and NumPy for Phase 2
uv sync --locked --extra nlp --extra embeddings  # also CPU PyTorch and sentence-transformers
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

## Interventions and features (Phase 2, pending review)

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

pytest reports total coverage with branch measurement enabled (minimum 80%) and blocks all network access during the test run. Phase 2 tests replay real spaCy parses of synthetic sentences recorded in `tests/fixtures/`, so they need no model, so coverage is reported for two installs. Full install (`uv sync --locked --extra nlp --extra embeddings`): `uv run pytest`, whole-package coverage, floor 80%. Core install (`uv sync --locked`): `uv run pytest --cov-config=coverage-core.toml`, coverage of the core modules only, floor 80%. Measured over the whole package, a core-only run is about 74%, below the floor, because the Phase 2 modules need the extras; that number is reported, not hidden. Tests marked `resources` use the fetched spaCy model or encoder and are skipped when those are absent; CI runs a `core` and a `full` job on Ubuntu and Windows; the full job fetches both pinned resources so these tests run there. The same checks run in GitHub Actions on Ubuntu and Windows (`.github/workflows/ci.yml`).

## Repository layout

```text
src/cqdp/        package: cli, config, hashing, ids, seeding, envinfo
src/cqdp/data/   Phase 1 dataset pipeline (fetch, build, deduplication, split, validation, loading, report)
src/cqdp/resources/, nlp/, features/, interventions/, embeddings/, audit/, phase2/
                 Phase 2: pinned resources, spaCy analysis, feature registry, operators and checks,
                 frozen encoder, human-audit tooling, pipeline stages and CLI
tests/           unit tests (offline; synthetic fixtures only, labelled as such)
configs/         validated YAML configurations (data/, resources/, interventions/)
docs/data/       dataset source, schema, deduplication and split documentation
docs/features/, docs/interventions/
                 feature registry, operator specifications and annotation guide
docs/literature/ R10 literature audit and reference corrections
docs/research/   project specification, draft experiment protocol and Phase 2 resources
docs/decisions/  decision log and architecture decision records
docs/source/     original proposal, synopsis and viva guide (local only, see its README)
docs/starter-kit/ original starter-kit README
harness/         PROGRESS.md build log
```

Later phases add one module per pipeline stage only when that stage is implemented. Data (`data/`) and run outputs (`runs/`) stay out of Git, except the report bundles under `data/manifests/`, which hold counts, identifiers and checksums but no question or answer text. Embeddings, audit sheets and downloaded model resources are never committed.
