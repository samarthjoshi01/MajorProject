# CQDP: Controlled Query-Conditioned Decoding Policies

CQDP is a final-year research project on hallucination-resistant LLM generation. It studies whether controlled linguistic properties of a query change the hallucination, quality and compute trade-offs of decoding actions on a frozen LLM, and whether a lightweight constrained selector can exploit that on unseen queries.

**Status: Phase 0 (foundation) only.** No dataset, model, experiment or result exists in this repository yet. The research design is in [`docs/research/`](docs/research/), the milestone plan in [`PLANS.md`](PLANS.md), working rules in [`AGENTS.md`](AGENTS.md) and approved versus provisional decisions in [`docs/decisions/`](docs/decisions/README.md).

## Requirements

- Python 3.11 (pinned in `.python-version`)
- [uv](https://docs.astral.sh/uv/) 0.11.32 or newer
- No GPU. Phase 0 installs no PyTorch, Transformers or spaCy and downloads no model or dataset.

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

pytest measures coverage (minimum 80%) and blocks all network access during the test run. The same checks run in GitHub Actions on Ubuntu and Windows (`.github/workflows/ci.yml`).

## Repository layout

```text
src/cqdp/        package: cli, config, hashing, ids, seeding, envinfo
tests/           unit tests (synthetic inputs only)
configs/         validated YAML configurations
docs/research/   project specification and draft experiment protocol
docs/decisions/  decision log and architecture decision records
docs/source/     original proposal, synopsis and viva guide (local only, see its README)
docs/starter-kit/ original starter-kit README
harness/         PROGRESS.md build log
```

Later phases add one module per pipeline stage only when that stage is implemented. Data (`data/`) and run outputs (`runs/`) stay out of Git, except reviewed manifests under `data/manifests/`.
