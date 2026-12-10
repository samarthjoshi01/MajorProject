# CQDP: Controlled Query-Conditioned Decoding Policies

CQDP is a final-year research project on hallucination-resistant LLM generation. It studies whether controlled linguistic properties of a query change the hallucination, quality and compute trade-offs of decoding actions on a frozen LLM, and whether a lightweight constrained selector can exploit that on unseen queries.

**Status: Phase 1 (dataset engineering) conditionally approved, with closure corrections on branch `phase-1-dataset-engineering`; not merged into `main`.** The TruthfulQA pipeline builds a versioned, deduplicated dataset with a human-reviewed near-duplicate record and a leakage-safe train, calibration and test split. No query variant, model output, experiment or result exists yet. The research design is in [`docs/research/`](docs/research/), the milestone plan in [`PLANS.md`](PLANS.md), working rules in [`AGENTS.md`](AGENTS.md) and approved versus provisional decisions in [`docs/decisions/`](docs/decisions/README.md).

## Requirements

- Python 3.11 (pinned in `.python-version`)
- [uv](https://docs.astral.sh/uv/) 0.11.32 or newer
- No GPU. The project installs no PyTorch, Transformers or spaCy and downloads no model. `cqdp data fetch` downloads one pinned TruthfulQA file (about 220 KB) from Hugging Face; nothing else uses the network.

## Setup

```bash
uv sync --locked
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

pytest reports total coverage with branch measurement enabled (minimum 80%) and blocks all network access during the test run. The same checks run in GitHub Actions on Ubuntu and Windows (`.github/workflows/ci.yml`).

## Repository layout

```text
src/cqdp/        package: cli, config, hashing, ids, seeding, envinfo
src/cqdp/data/   Phase 1 dataset pipeline (fetch, build, deduplication, split, validation, loading, report)
tests/           unit tests (offline; synthetic fixtures only, labelled as such)
configs/         validated YAML configurations (configs/data/ for the dataset and split)
docs/data/       dataset source, schema, deduplication and split documentation
docs/research/   project specification and draft experiment protocol
docs/decisions/  decision log and architecture decision records
docs/source/     original proposal, synopsis and viva guide (local only, see its README)
docs/starter-kit/ original starter-kit README
harness/         PROGRESS.md build log
```

Later phases add one module per pipeline stage only when that stage is implemented. Data (`data/`) and run outputs (`runs/`) stay out of Git, except the report bundles under `data/manifests/`, which hold counts, identifiers and checksums but no question or answer text.
