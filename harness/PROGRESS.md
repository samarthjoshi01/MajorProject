# CQDP build log

Status: initial research context pack only. No implementation, environment checks or experiments have been completed by this pack.

## Entry template
- Date / phase:
- Goal and scope:
- Files changed:
- Commands executed and actual outcomes:
- Tests not run / why:
- Scientific decisions (approved vs proposed):
- Blockers / risks:
- Artifacts / run IDs / commit:
- Next step:

---

## 2026-12-10 · Phase 0 foundation

- **Date / phase:** 2026-12-10, Phase 0 only (authorized in the 2026-12-10 plan review).
- **Goal and scope:** package and lockfile, minimal CLI, typed configuration, canonical config hashing, stable IDs, deterministic seed derivation, privacy-safe environment report, Git hygiene, unit tests, GitHub Actions workflow, README, ADR and this entry. No data, model, experiment, heavy ML dependency, GPU or paid API.
- **Workspace (inspected before coding):** cloud sandbox, not the user's computer. Ubuntu 24.04.5 LTS, x86_64, 4 logical CPUs, about 16 GB RAM, no GPU; system Python 3.11.18; uv 0.11.32; git 2.43.0. Local-first development was not possible because no folder on the user's Windows computer was connected to the session. The GitHub remote `samarthjoshi01/MajorProject` was empty; it was cloned read-only and nothing was pushed.
- **Commits:** `main` 95dd2a9 imports the starter-kit text files unchanged. `phase-0-foundation` 2d69791 adds Phase 0; this entry is the next commit on that branch.

### Files changed

| Path | Change |
| --- | --- |
| `pyproject.toml`, `uv.lock`, `.python-version` | New: package metadata, Python 3.11 pin, Pydantic 2 and PyYAML, dev group (pytest, pytest-cov, Ruff, mypy, types-PyYAML); 22 locked packages |
| `src/cqdp/` | New: `__init__`, `__main__`, `cli`, `config`, `hashing`, `ids`, `seeding`, `envinfo` |
| `configs/base.yaml` | New: first validated configuration |
| `tests/` | New: `conftest.py` (session-wide network block) and 7 test modules, 120 tests, synthetic inputs only |
| `.github/workflows/ci.yml` | New: Ubuntu and Windows, Python 3.11, uv 0.11.32 |
| `.gitignore`, `.gitattributes` | New: ignore data, runs, secrets, weights and the source PDFs; LF line endings |
| `README.md` | Replaced with project setup instructions; the starter README moved unchanged to `docs/starter-kit/README.md` |
| `docs/decisions/README.md`, `docs/decisions/0001-phase0-foundation.md` | New: decision log (approved, provisional, open) and the Phase 0 ADR |
| `docs/source/README.md` | New: why the PDFs are untracked, with their SHA-256 checksums |
| `harness/PROGRESS.md` | This entry appended; template unchanged |

AGENTS.md, PLANS.md, FIRST_PROMPT.md, docs/research/ and the three PDFs are byte-identical to the starter kit (checked with `cmp` and `sha256sum`).

### Commands executed and actual outcomes

Run on a fresh `git clone` of the branch in an empty directory, with an empty uv cache (`UV_CACHE_DIR` pointed at a new directory) and `UV_PYTHON_DOWNLOADS=never`.

| Command | Outcome |
| --- | --- |
| `uv sync --locked` | Exit 0. Built `cqdp`, installed 21 packages from the lockfile. |
| `uv run cqdp --help` | Exit 0. Lists `version`, `env`, `config` only. |
| `uv run cqdp version` | Exit 0. `0.1.0` |
| `uv run cqdp env` | Exit 0. JSON report: Python 3.11.18, Linux x86_64, 4 CPUs, 16868720640 bytes RAM, all heavy packages `null`, GPU not probed. No hostname, user name or paths. |
| `uv run cqdp config validate configs/base.yaml` | Exit 0. `config_hash: c7e5ba3c47e142bc620ce3f9c835b64d372629f6ad568d75fa9537449976ce8f` |
| `uv run cqdp config hash configs/base.yaml` | Exit 0. Same hash. |
| `cqdp config hash` on a reordered copy with comments, `./data/` and an explicit default | Exit 0. Same hash. |
| `cqdp config validate` on a config with `seed: "13"`, an absolute data path and an unknown `api_key` | Exit 2. Three field errors listed; the key's value and the path were not echoed. |
| `cqdp config validate` on a config with a duplicate `seed` key | Exit 2. `duplicate key 'seed'` with line number. |
| `uv run ruff check .` | Exit 0. All checks passed. |
| `uv run ruff format --check .` | Exit 0. 27 files already formatted. |
| `uv run mypy` | Exit 0. Strict mode, no issues in 16 source files. |
| `uv run pytest` | Exit 0. 120 passed; branch coverage 99.35% (floor 80%). |
| `unshare -n .venv/bin/pytest -q -p no:cacheprovider` | Exit 0. 120 passed inside a network namespace with no network interface. |
| `importlib.util.find_spec` for torch, transformers, spacy, numpy, vllm | All `False`: none installed. |
| `ls ~/.cache/huggingface` | Does not exist: nothing was downloaded from Hugging Face. |

### Tests not run, and why

- **GitHub Actions CI has not run.** Nothing was pushed: the remote is described as public while decision A1 requires a private repository (open decision O1), and this session has no push access. The workflow file is untested until the first push.
- **Windows and macOS were not tested.** Only Linux ran. The Windows-only memory query (`GlobalMemoryStatusEx`) has never executed. Windows CI is the first planned check.
- **No GPU probe ran against real hardware.** `nvidia-smi` parsing is tested with mocked output only.

### Scientific decisions

None were implemented. The 2026-12-10 review outcomes are recorded in `docs/decisions/README.md`: approved rules for later phases (two action spaces, k-sample cost rule, variant ID with `item_id`, complete cache keys, no unintended policy features, separate intervention tracks, distinct outcome constructs, early literature audit), provisional items (hypotheses H1 to H4b, the 60/20/20 split and partition roles, outcome definitions, global seed) and open items O1 to O15.

### Blockers and risks

- **O1 repository visibility:** resolve before any push. The source PDFs stay untracked until the repository is private.
- **Push access:** this session cannot push; the user pushes, or connects GitHub with push access.
- **Sandbox storage is temporary:** files here are deleted within 30 days. A Git bundle of both branches was saved to the project's shared files.

### Next step

Independent review of Phase 0. Before Phase 1: finalise the split and partition roles (P2), start the parallel literature audit (R10), and resolve O1 so CI can run on Ubuntu and Windows.
