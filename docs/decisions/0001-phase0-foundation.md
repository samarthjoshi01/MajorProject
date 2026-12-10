# ADR 0001: Phase 0 foundation

- Status: Accepted (implementation of approved decisions A1 to A5, see [README](README.md)); Phase 0 approved and completed on 2026-12-10, merged into `main`
- Date: 2026-12-10
- Scope: Phase 0 only

## Context

CQDP needs a reproducible base before any data, model or experiment code exists: a package that installs identically from a lockfile, validated configuration with a stable hash, identifiers and seeds that never depend on run order or machine, and an environment record that is safe to store. Phase 0 must not install heavy ML libraries, download data or models, or use a GPU or paid API.

## Decisions

1. **Flat modules for Phase 0.** `src/cqdp/` holds `cli`, `config`, `hashing`, `ids`, `seeding` and `envinfo`. The stage subpackages sketched in the plan (`data/`, `generation/` and so on) are created only when a phase implements that stage, so no empty or placeholder modules exist.
2. **Build and dependencies.** `uv_build` is the build backend. Runtime dependencies are Pydantic 2 and PyYAML only. Development tools (pytest, pytest-cov, Ruff, mypy, types-PyYAML) are a PEP 735 `dev` dependency group, which `uv sync` installs by default; this replaces the plan's `--extra dev`. Python is pinned to 3.11 (`requires-python = ">=3.11,<3.12"`, `.python-version`).
3. **Logical versus runtime paths.** Config files contain only project-relative, forward-slash logical paths. Absolute, home-relative, Windows-drive, backslash and `..` paths are rejected. Machine-specific locations come from `CQDP_DATA_ROOT` and `CQDP_RUNS_ROOT` at runtime through `resolve_runtime_paths`, and never enter a config file or its hash.
4. **Strict configuration.** Pydantic models use `extra="forbid"`, `frozen=True` and strict types, so `"13"` is not accepted as a seed and `True` is not accepted as schema version 1. YAML is parsed with a `SafeLoader` subclass that also rejects duplicate keys. Validation errors list field locations and messages but never echo input values, so a secret pasted into a config is not printed.
5. **Config hash (`cqdp-config-v1`).** SHA-256 of the canonical JSON (sorted keys, compact separators, UTF-8, no NaN or infinity) of `{"scheme": "cqdp-config-v1", "config": <validated values including defaults>}`. Comments, key order, whitespace, explicit defaults and equivalent path spellings (`./data/` and `data`) give the same hash.
6. **Stable IDs (`cqdp-id-v1`).** `stable_id(namespace, *parts)` hashes the scheme, namespace and parts with a type-tagged, length-prefixed encoding, so part boundaries and `"1"` versus `1` can never collide. Output is `<namespace>_<first 16 hex characters>` (64 bits) by default, configurable from 12 to 64.
7. **Seeds (`cqdp-seed-v1`).** `derive_seed(global_seed, *keys)` takes the first 32 bits of SHA-256 over the same encoding, giving a value in `[0, 2**32 - 1]` that NumPy and PyTorch both accept. At least one key naming the seed's purpose is required.
8. **Environment report (`cqdp-env-v1`).** Reports Python, OS name, release and architecture, logical CPU count, total RAM, core package versions and heavy-package versions read from installed metadata without importing them. It excludes hostname, user name, home and interpreter paths, environment variables, network addresses and GPU serials or UUIDs. GPU probing through `nvidia-smi` runs only with `--probe-gpu`.
9. **Test guards.** `tests/conftest.py` blocks socket connections and DNS lookups from before collection to the end of the session. A subprocess test confirms that importing every `cqdp` module loads no heavy library. A hygiene test rejects machine-specific absolute paths and CRLF line endings in code and config files. `.gitattributes` enforces LF so hashes match on Windows.
10. **CI.** GitHub Actions runs on `ubuntu-latest` and `windows-latest` with Python 3.11, uv 0.11.32 (`astral-sh/setup-uv@v10.4.2`) and `actions/checkout@v7`. Every step uses bash so a failing command fails the job. Steps: locked install, CLI smoke checks, Ruff lint and format, mypy and pytest with an 80% floor on total coverage (branch measurement enabled). Hugging Face offline flags are set.
11. **Source documents.** The three PDFs stay in `docs/source/` locally but are ignored by Git while the configured remote is public (open decision O1). Their SHA-256 checksums are recorded in `docs/source/README.md`.
12. **Starter kit preserved.** AGENTS.md, PLANS.md, FIRST_PROMPT.md, docs/research/ and harness/PROGRESS.md are unchanged except for new PROGRESS entries. The starter README moved unchanged to `docs/starter-kit/README.md` so the root README can document setup.

## Consequences

- Changing a scheme string (`cqdp-config-v1`, `cqdp-id-v1`, `cqdp-seed-v1`) or the encoding changes every stored hash, identifier or seed. Any such change needs a new scheme version and a new ADR.
- Known-answer tests pin the current values; they fail if an implementation change silently alters them.
- Later phases add dependencies to `pyproject.toml` only when first needed, re-lock, and record the change in PROGRESS.md.
