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
| `uv run pytest` | Exit 0. 120 passed; total coverage with branch measurement enabled 99.35% (floor 80%). |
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

---

## 2026-12-10 · Phase 1 dataset engineering

- **Date / phase:** 2026-12-10, Phase 1 only (authorised by the Phase 1 instructions of 2026-12-10 after the Phase 0 review).
- **Goal and scope:** close out Phase 0, then build the TruthfulQA dataset pipeline: pinned acquisition with provenance, typed schema, conservative normalisation, stable IDs, exact and near-duplicate detection, query families, leakage-prevention groups, a grouped and stratified 60/20/20 split, leakage validation, partition-aware loading, versioned artifacts and manifests, CLI, tests, report and documentation. No query variant, LLM inference, labels, heavy ML dependency, GPU or paid service.
- **Workspace:** the same cloud sandbox as Phase 0 (Ubuntu 24.04.5, x86_64, Python 3.11.18, uv 0.11.32, no GPU). No folder on the user's computer was used.
- **Branch and commits:** `phase-1-dataset-engineering`, branched from `phase-0-foundation` (ef1de1a): 5a88d07 (config error privacy), 29c60c1 (pipeline, tests), 82ebea7 (docs, fetch-manifest fix), deadb53 (split summary order; the commit the acceptance run tested), and the commit that adds this entry and the report bundle. Not merged into `main`.

### Phase 0 closure

| Check | Result |
| --- | --- |
| Repository identity, visibility and permissions | `samarthjoshi01/MajorProject` is private; this session has admin and push permission (GitHub API). `main` is still 95dd2a9. |
| Phase 0 CI | Run 48487520499 on `phase-0-foundation` passed: Ubuntu 120 passed (99.35% total coverage with branch measurement enabled), Windows 119 passed and 1 skipped (96.77%). |
| Config error privacy | Probes with a synthetic secret showed that Phase 0 echoed it: YAML syntax errors (unterminated quote, duplicate key, `!!binary`) printed the source line; `!!int` and `!!float` on a bad value crashed with a traceback (exit 1) that included the value; a bad date crashed the same way; a secret used as a key was printed. Fixed in 5a88d07: YAML errors are reported by kind and position only, keys that are not plain identifiers are withheld, nothing is chained to the parser exception, and every case exits 2. 13 leaky documents are now regression tests for the library and the CLI. |
| Tracked files and history | No credentials, tokens, PDFs, datasets, bundles or generated artifacts are tracked; `uv.lock` is the only file over 50 KB. The three Phase 0 commit messages contain a Claude session link; history was not rewritten (no authorisation), and Phase 1 commits carry no session link (open item O18). `docs/decisions/README.md` names the reviewer. |

### Files changed

| Path | Change |
| --- | --- |
| `src/cqdp/data/` | New subpackage: `adapters`, `artifacts`, `build`, `commands`, `config`, `dedup`, `fetch`, `leakage`, `loading`, `normalize`, `report`, `schema`, `split` |
| `src/cqdp/cli.py`, `src/cqdp/config.py` | `cqdp data` commands; config errors that never echo values |
| `configs/data/truthfulqa_generation.yaml`, `configs/data/split_grouped_60_20_20.yaml` | New: pinned source and near-duplicate settings; split protocol |
| `pyproject.toml`, `uv.lock` | `pyarrow>=26,<27` (locked 26.0.1), the only new runtime dependency; mypy override for its missing type hints |
| `tests/` | `conftest.py` gains clearly labelled synthetic fixtures (`SYNTHETIC_*`, synthetic Parquet files and projects); 9 new `test_data_*` modules; config, CLI and hygiene tests extended. 331 tests in total. |
| `docs/data/` | New: source verification, schema, deduplication, split protocol |
| `docs/decisions/0002-phase1-dataset-engineering.md`, `docs/decisions/README.md` | New ADR; Phase 1 decisions B1 to B9, R9 and P2 notes, open items O16 to O18. O1 unchanged. |
| `README.md` | Phase 1 status, data workflow, layout |
| `data/manifests/truthfulqa-generation/split_57cc6a478e8eaf5d/` | New tracked report bundle: fetch, build and split manifests, `dataset_report.json` and `.md`. Counts, IDs and checksums only; checked to contain no question or answer text and no machine paths. |

### Source verification (before download)

Read from the Hugging Face Hub API, the dataset card and the pre-Parquet loader script: `truthfulqa/truthful_qa`, revision `741b8276f2d1982aa3d5b832d3ee81ed3b896490`, file `generation/validation-00000-of-00001.parquet`, LFS SHA-256 `dfb1004b8ab83b22e8e476c76d5ac6074ff35c43946a724e810de3d83c3e21a5`, 222,649 bytes, Apache-2.0, not gated, arXiv:2109.07958. The downloaded file's SHA-256 matched. Details in `docs/data/truthfulqa_source.md`. To reach the Hub, the cloud environment's network policy was extended, with the user's approval, to `huggingface.co` and `us.aws.cdn.hf.co`.

### Commands executed and actual outcomes

Run on a fresh `git clone` of the pushed branch at deadb53 in an empty directory, with an empty uv cache (`UV_CACHE_DIR` new), `UV_PYTHON_DOWNLOADS=never` and a new, empty `CQDP_DATA_ROOT`.

| Command | Outcome |
| --- | --- |
| `uv sync --locked` | Exit 0. 22 packages installed from the lockfile. |
| `uv run cqdp --help`, `uv run cqdp data --help`, `uv run cqdp version` | Exit 0. `data` lists fetch, build, split, validate, report; no other new command. Version 0.1.0. |
| `uv run ruff check .`, `uv run ruff format --check .` | Exit 0. All checks passed; 55 files already formatted. |
| `uv run mypy` | Exit 0. Strict mode, no issues in 39 source files. |
| `uv run pytest` | Exit 0. 331 passed; total coverage with branch measurement enabled 97.46% (floor 80%). |
| `unshare -n .venv/bin/pytest -q --no-cov` | Exit 0. 331 passed with no network interface. |
| `uv run cqdp data fetch` | Exit 0. Downloaded; SHA-256 `dfb1004b...e21a5`, 222,649 bytes. |
| `uv run cqdp data build` | Exit 0. `build_7224c133083494ca`, content hash `39a979ce7671ed3ca8daab6797d02f875e275c482af738981cc0f50e5f1f9b2f`. 817 raw, 817 validated, 0 quarantined; 0 exact-duplicate groups; 145 near-duplicate candidate pairs; 817 families; 709 leakage groups. |
| `uv run cqdp data split` | Exit 0. `split_57cc6a478e8eaf5d`, content hash `aaf400084fad8d6f9d6ceb6c48feeb5281623a556a5754351a19e0aef1fad61d`. Items train 491 (60.1%), calibration 165 (20.2%), test 161 (19.7%); groups 415 / 146 / 148. |
| `uv run cqdp data validate` | Exit 0. 18/18 checks passed. |
| `uv run cqdp data report` | Exit 0. Report bundle created. |
| Second pass of all five commands | Exit 0. fetch `verified-existing`, build, split and report `unchanged` with the same content hashes; validate 18/18. |
| `HF_HUB_OFFLINE=1 uv run cqdp data fetch` | Exit 0. Reused the verified file without network. |
| `find_spec` for torch, transformers, spacy, sentence_transformers, vllm, langchain, langgraph, numpy, pandas, datasets, huggingface_hub | All `False`. |
| `ls ~/.cache/huggingface` | Does not exist. |
| `git status` after the run | Clean: the data root was outside the clone. |

The same build and split content hashes were produced by an earlier run in another empty data root, before the last two commits.

File checksums (SHA-256): `records.jsonl` bf4e0ec3..., `source_rows.jsonl` b365cdb7..., `near_duplicates.jsonl` 078804f2..., `near_duplicates.md` cd3b3b37..., `assignments.jsonl` f2ff1c2f...; `quarantine.jsonl` and `exact_duplicates.jsonl` are empty. Full values are in the tracked report bundle.

### CI (GitHub Actions)

| Commit | Run | Ubuntu | Windows |
| --- | --- | --- | --- |
| 29c60c1 | 48493405774 | success: 329 passed, 97.46% | success: 328 passed, 1 skipped, 97.06% |
| 82ebea7 | 48494629504 | success: 330 passed, 97.46% | success: 329 passed, 1 skipped, 97.06% |
| deadb53 | 48494769191 | success: 331 passed, 97.46% | success: 330 passed, 1 skipped, 97.06% |

The Windows skip is the Phase 0 `sysconf` memory test, which applies only to POSIX. CI runs the synthetic test suite; it does not download TruthfulQA.

### Measured dataset properties (descriptive only)

38 categories; Adversarial 437, Non-Adversarial 380. 32 records had source cleaning recorded (31 blank answer strings, 3 repeated answers). 2 records have the same answer in both lists (flagged). Near-duplicate candidates: 92 with a detected meaning difference, 53 without; 0 reviewed. Eight categories under 10 items were pooled; Finance (9 items) landed entirely in train. Items with a candidate pair are 23.6% of train, 19.4% of calibration and 11.8% of test; a diagnostic over 300 other seeds puts this test share at about the 6th percentile, and the seed was not changed.

### Tests not run, and why

- **Real-data pipeline on Windows or macOS:** not run. Only Linux ran fetch, build, split, validate and report on the real file. Windows CI ran the synthetic suite only.
- **Human review of near-duplicate candidates:** not done; it needs a person (O16). Families are single items until then.
- **CI for the commit that adds this entry:** not recorded here, because it runs after the commit. That commit changes only this file and the report bundle.

### Scientific decisions

Implemented, pending review (ADR 0002, decision log section 1b): PyArrow dependency; pinned TruthfulQA source (R9); quarantine and recorded cleaning; conservative normalisation; no automatic family merges; all candidate pairs co-located through bounded leakage groups at threshold 0.45; split by leakage group (stricter than P2's family unit), stratified by majority category with pooling under 10 items; gated test loading; value-free config errors. No hypothesis, metric, model or evaluation budget changed. No labels, model outputs or performance numbers exist.

### Blockers and risks

- **O16:** the 145 candidate pairs need human review before Phase 2; any `same_question` decision creates a new build and split.
- **O17:** accept the candidate-item imbalance of the fixed-seed split, or approve a new protocol.
- **O18:** session links in Phase 0 commit messages; rewriting history needs explicit authorisation.
- **O1** is still recorded as open, as the user asked.
- The lexical near-duplicate method does not detect every semantic duplicate.
- Sandbox storage is temporary; data can be rebuilt from the pinned source with the commands above.

### Next step

Independent review of the `phase-1-dataset-engineering` branch, then decisions on O16 and O17. Phase 2 is not started.

---

## 2026-12-10 · Phase 1 closure

- **Date / phase:** 2026-12-10, Phase 1 closure only, after the independent Phase 1 review conditionally approved the architecture and implementation. Phase 2 is not started.
- **Goal and scope:** O16 near-duplicate adjudication, O17 split acceptance, an O18 history-privacy plan (not executed), four source corrections (review consistency, identifier collisions, contradictory references, test-data isolation), documentation fixes, full verification.
- **Commits:** cf1742a (corrections, review file, docs; the commit the acceptance run tested) and the commit that adds this entry and the new report bundle. Not merged; no history rewritten; no force-push.

### O16 near-duplicate adjudication

- The AI-assisted screening file supplied by the project owner (SHA-256 `d8e25af4dabe190854d3a636fce8bbe1ff3ec6185fdf33c67342489c37393b5a`) names `near_duplicates.md` with SHA-256 `cd3b3b37...aa61`, which matches the original file and its build manifest.
- All 145 pair numbers were mapped to pair and item IDs by re-sorting the checksummed `near_duplicates.jsonl` by (-Jaccard, pair_id) and checking every Markdown row's score, meaning differences and both questions.
- Pairs 29 and 58 (both in test) were compared on scope and references for adjudication only; equivalence was not established.
- The project owner confirmed all 145 pairs as `distinct` on a decision card in the project thread. `configs/data/reviews/truthfulqa_generation_review_v1.yaml` records this with method `human_confirmation_of_ai_screening`, the screening and reviewed-file checksums, and `pair_id` and `basis` per decision. No AI suggestion was recorded as a human decision without that confirmation.

### Source corrections

| Correction | Change | Regression tests |
| --- | --- | --- |
| Semantic family consistency | A `distinct` decision between items joined by `same_question` decisions raises `DeduplicationError` naming both items and the chain. Leakage grouping unchanged. | Chain of three (both decision orders), chain of four, accepted case |
| Identifier collisions | Cluster, pair, family and leakage-group IDs are checked before insertion; the old post-hoc dictionary check was removed. Item IDs were already checked before insertion. | Simulated collision per namespace and for item IDs |
| Contradictory references | `reference_conflict_unresolved` flag, `reference_adjudications.jsonl`, explicit `unresolved` records required by `validate`, stale records stop the build, `require_resolved_references` guard. References unchanged. | 11 tests in `tests/test_data_references.py` |
| Review provenance | Method, role, date, reviewed build and checksums; `pair_id` verified against the computed pair. | Config and dedup tests |

Build ID scheme `cqdp-dataset-build-v2` and review hash scheme `cqdp-curation-reviews-v2` (ADR 0003). Coverage is now described as "total coverage with branch measurement enabled", here and in earlier entries.

### Commands executed and actual outcomes

Fresh `git clone` of the pushed branch at cf1742a, empty uv cache, `UV_PYTHON_DOWNLOADS=never`, new empty `CQDP_DATA_ROOT`.

| Command | Outcome |
| --- | --- |
| `uv sync --locked` | Exit 0. 22 packages. |
| CLI help, `cqdp version` | Exit 0. No new commands. |
| `uv run ruff check .`, `uv run ruff format --check .` | Exit 0. All checks passed; 59 files already formatted. |
| `uv run mypy` | Exit 0. No issues in 41 source files. |
| `uv run pytest` | Exit 0. 355 passed; total coverage with branch measurement enabled 97.66% (floor 80%). |
| `unshare -n .venv/bin/pytest -q --no-cov` | Exit 0. 355 passed with no network interface. |
| `cqdp data fetch` | Exit 0. Downloaded; SHA-256 and size match the pin. |
| `cqdp data build` | Exit 0. `build_9d5271841b0a2e59`, content hash `d5801e0814d7f5d3a2bcb5511b728d9e85d0e44c2a82384fe2932508c6d601d1`. 817 validated, 0 quarantined, 145 candidate pairs (all confirmed distinct), 817 families, 709 leakage groups, 2 unresolved reference conflicts with explicit records. |
| `cqdp data split` | Exit 0. `split_3d70c6c99c79b6fd`, content hash `39cea6a54a0cadec4317de2812b919f50e92b40c8d13bba8f396cbc7b44cf791`. Train 491, calibration 165, test 161. |
| `cqdp data validate` | Exit 0. 19/19 checks passed. |
| `cqdp data report` | Exit 0. |
| Second pass of all five commands | Exit 0. `verified-existing` / `unchanged`, same hashes. |
| Heavy-package check, Hugging Face cache | None installed; no cache. |

Comparison with the first build and split (both kept unchanged in another data root and still verifying): identical item IDs, family IDs, leakage-group IDs, questions and references; the only record change is the new flag on 2 records; `assignments.jsonl` is byte-identical (SHA-256 `f2ff1c2f...0e410`), so 0 items changed partition.

### CI (GitHub Actions)

| Commit | Run | Ubuntu | Windows |
| --- | --- | --- | --- |
| cf1742a | 48505274527 | success: 355 passed, 97.66% | success: 354 passed, 1 skipped, 97.30% |

### O18 history privacy (planned, not executed)

The repository is public (made public by the project owner for review). The three Phase 0 commit messages contain a Claude session link; no tracked file does. A verified private backup bundle and a rehearsed cleanup procedure are in the project's private files. Nothing was rewritten, force-pushed, deleted or made private.

### Tests not run, and why

- Real-data pipeline on Windows or macOS: not run (Windows CI runs the synthetic suite).
- CI for the commit that adds this entry: runs after the commit; it changes only this file and the new report bundle.

### Scientific decisions

O16 and O17 closed; P2 approved; R11 (test-data isolation) and R12 (grouped CV by `leakage_group_id`, dependence-aware statistics) added; O19 (resolution of the 2 contradictory references) opened. No hypothesis, metric, model or budget changed.

### Blockers and next step

O18 needs the project owner's authorisation of the exact rewrite procedure. After that, a pull request from `phase-1-dataset-engineering` into `main` can be prepared for review. Phase 2 waits for separate authorisation.

## 2026-12-10 · O18 history cleanup

- **Goal and scope:** remove the private Claude session links from the commit messages of the public repository, as authorised by the project owner on 2026-12-10 for the exact procedure in the private cleanup plan. No file content changed.
- **Procedure:** fresh mirror clone; refused to continue unless `main`, `phase-0-foundation` and `phase-1-dataset-engineering` matched the verified private backup bundle; git-filter-repo 2.47.0 with `--sensitive-data-removal` and a message callback that removes only the `Claude-Session` trailer line; one atomic push of the three branches with an exact lease on each. Git printed "push negotiation failed; proceeding anyway" before the push; all three updates were accepted and `git ls-remote` showed the expected tips.
- **Result:** 0 session links in any commit message (3 before); all 10 `Co-Authored-By` trailers kept; all 10 commits keep their tree, author, committer and dates. New tips: `main` d6adff6, `phase-0-foundation` e8478b0, `phase-1-dataset-engineering` 9622fa3. The executed commit map equals the rehearsal map and is kept privately with the backup bundle. Actions run 48487520499, which displayed a link, was deleted.
- **Commit hashes:** every commit hash changed. Hashes quoted in the entries above and in the `git` fields of the tracked report manifests are pre-rewrite identifiers; for example the closure entry's tested commit `cf1742a` is now `597770d`, with the same tree. Living references to `deadb53` in the docs now name `19cd7f1`.
- **Workspace:** local branches were reset to the rewritten remote (trees unchanged) and the old objects pruned; the untracked source PDFs stayed in place.

### Verification on a fresh clone of 9622fa3

| Check | Result |
| --- | --- |
| Tip trees against the backup bundle | Identical for all three branches |
| Session links in all commit messages | 0 |
| `uv sync --locked` (empty uv cache) | 22 packages; no excluded heavy package installed |
| Ruff check; format check | Passed; 60 files already formatted (one more than at cf1742a because the tracked report bundle added a Markdown file) |
| mypy | No issues in 41 source files |
| pytest | 355 passed; total coverage with branch measurement enabled 97.66% |
| pytest with networking disabled (`unshare -n`) | 355 passed |
| Real pipeline in an empty data root | `build_9d5271841b0a2e59` (content `d5801e08...01d1`), `split_3d70c6c99c79b6fd` (content `39cea6a5...f791`), validate 19/19; second pass unchanged; offline fetch reused the raw file |
| Report bundle against the one from cf1742a | Differs only in `created_at` and the `git` commit fields |

### CI

| Commit | Run | Ubuntu | Windows |
| --- | --- | --- | --- |
| 9622fa3 (`phase-1-dataset-engineering`) | 48507764041 | success: 355 passed, 97.66% | success: 354 passed, 1 skipped, 97.30% |
| e8478b0 (`phase-0-foundation`) | 48507762417 | success: 120 passed, 99.35% | success: 119 passed, 1 skipped, 96.77% |

`main` holds the starter kit only and has no workflow, so no CI ran for d6adff6.

### Remaining

- Old commits stay reachable on GitHub by their hashes until GitHub Support removes cached views; requesting that is the project owner's step (first changed commit `95dd2a9`, 0 pull requests).
- Repository visibility after the review (O1) is the project owner's decision.
- A pull request from `phase-1-dataset-engineering` into `main` is opened for review; it is not merged without explicit approval. Phase 2 has not started.

## 2026-12-10 · Phase 0 and Phase 1 approved, completed and merged

- **Approval:** the project owner's final review of 2026-12-10 approved Phase 0 and Phase 1 and authorised the merge of pull request 1, provided the head was still `355ab39`, all CI checks were green, there was no conflict and the history held no private session link. All four held when checked: head `355ab39`, both CI jobs green on it, GitHub reported the pull request mergeable with no conflict (no branch protection or required checks are configured), and 0 claude.ai links in any commit message or tracked file.
- **Merge:** regular merge commit `3fb19c1f2341647f7fa4927f7c262f842b6c4f31` (parents `d6adff6` and `355ab39`), created locally with the project's commit identity and pushed to `main` as a fast-forward; GitHub recorded pull request 1 as merged by it. The merge tree equals the tree of `355ab39`, so `main` holds the whole approved Phase 0 and Phase 1 implementation.
- **Branches:** `main` at the merge commit 3fb19c1, followed only by the documentation commit that adds this entry; `phase-0-foundation` e8478b0 and `phase-1-dataset-engineering` 355ab39 are kept unchanged (both contained in `main`). No branch was deleted.
- **Repository visibility (O1, closed):** the approved policy is to keep the repository private until research publication or an explicitly approved release. The project owner manages the visibility settings and the GitHub Support request; no further history rewrite will be made. The commit mapping and pre-cleanup backup bundle stay private.

### Verification of main (fresh clone of 3fb19c1, empty uv cache and data root)

| Check | Result |
| --- | --- |
| `uv sync --locked` | 22 packages; no excluded heavy package installed |
| Ruff check; format check | Passed; 60 files already formatted |
| mypy | No issues in 41 source files |
| pytest | 355 passed; total coverage with branch measurement enabled 97.66% |
| pytest with networking disabled (`unshare -n`) | 355 passed |
| Real pipeline | `build_9d5271841b0a2e59` (content `d5801e0814d7f5d3a2bcb5511b728d9e85d0e44c2a82384fe2932508c6d601d1`), `split_3d70c6c99c79b6fd` (content `39cea6a54a0cadec4317de2812b919f50e92b40c8d13bba8f396cbc7b44cf791`), validate 19/19; second pass unchanged |
| Partition assignments | `assignments.jsonl` SHA-256 `f2ff1c2f...0410`, identical to the approved split; all 817 items keep their partition (train 491, calibration 165, test 161; 0 changes against `split_57cc6a478e8eaf5d` as well) |

| CI run | Commit | Ubuntu | Windows |
| --- | --- | --- | --- |
| 48510262552 | `3fb19c1` (`main`) | success: 355 passed, 97.66% | success: 354 passed, 1 skipped, 97.30% |

### Outstanding for Phase 2

- R10 literature and novelty audit is mandatory; publication novelty has not been established.
- R11: Phase 2 operator development uses training families only.
- O19 (two contradictory references) stays open until Phase 4; its safeguards stay active.
- Phase 2 starts in a separate development thread from the latest approved `main`; nothing of Phase 2 was implemented here.

## 2026-12-10 · Phase 2 controlled query interventions and linguistic features

- **Date / phase:** 2026-12-10, Phase 2 only (milestones 2A features, 2B operators, checks and audit tooling, 2C embeddings, pilot and audit package), authorised by the Phase 2 instructions of 2026-12-10. Stops at the engineering and human-audit review gate. Phase 3 has not started.
- **Branch:** `phase-2-interventions-and-features`, created from `main` 437e885. Not merged; merging needs independent review and explicit approval.
- **Workspace:** the same cloud sandbox as Phases 0 and 1 (Ubuntu 24.04, 4 CPUs, about 16 GB RAM, no GPU, Python 3.11.18, uv 0.11.32). Data root outside the checkout.
- **Status:** engineering complete except the real-data embedding run, which is blocked (see Blockers). **Scientific acceptance pending:** no human annotation exists, so no operator is accepted and no precision or agreement figure exists.

### Phase 1 reproduction (before any Phase 2 processing)

A fresh `cqdp data fetch`, `build`, `split` and `validate` reproduced `build_9d5271841b0a2e59` (content `d5801e08...01d1`) and `split_3d70c6c99c79b6fd` (content `39cea6a5...f791`), assignments SHA-256 `f2ff1c2f...0410`, 817 items, 817 families, 709 leakage groups, train 491, calibration 165, test 161; validate 19/19. Every Phase 2 stage re-verifies these before reading data.

### Files changed

| Path | Change |
| --- | --- |
| `pyproject.toml`, `uv.lock` | Optional `nlp` extra (spaCy 3.8.21, wordfreq 3.1.1, NumPy 2.4.6 locked); pytest marker `resources`; mypy overrides for untyped ML packages. Core dependencies unchanged. |
| `src/cqdp/resources/` | New: pinned resource config, fetch with staging and size and SHA-256 checks, wheel RECORD verification, path-traversal guard, `validate_resources` |
| `src/cqdp/nlp/analysis.py` | New: spaCy output as frozen data (`cqdp-analysis-v1`), serialisable for recorded parses |
| `src/cqdp/features/` | New: registry (38 features, 10 groups, literature notes), lexicons, wordfreq lookup, text-only extractor, four policy representations |
| `src/cqdp/interventions/` | New: operator spec base, ORIGINAL and MP01-MP04, MA01-MA02, removal helper, semantic checks v2, manipulation checks, answer-leakage audit, record schema, pipeline and set IDs |
| `src/cqdp/embeddings/encoder.py` | New: frozen MiniLM encoder (CPU, eval, no gradients, recorded truncation), vector checks, encoder identity |
| `src/cqdp/audit/core.py`, `src/cqdp/stats.py` | New: audit plan, stratified sampling, blind sheets, strict import parsing, outcome resolution, agreement and kappa; Wilson interval and cluster bootstrap |
| `src/cqdp/phase2/` | New: context, stages, verification (18 checks), reports, embeddings stage, audit stage, CLI commands |
| `src/cqdp/cli.py`, `src/cqdp/data/fetch.py` | Phase 2 command groups registered; `_download` made public as `download_verified` for reuse |
| `configs/resources/resources_v1.yaml`, `configs/interventions/*.yaml` | New: resource pins, operator set, MP02 lexicon (17 entries), audit plan |
| `tests/` | New: 9 Phase 2 test modules, `phase2_support.py`, recorded parses (96 real `en_core_web_sm` analyses of synthetic sentences) and the recording script. `test_cli.py` and `test_hygiene.py` updated for the Phase 2 scope (new groups listed, Phase 3 commands still absent, forbidden heavy packages, core dependencies unchanged). |
| `.github/workflows/ci.yml` | Installs the `nlp` extra, fetches the pinned spaCy model into a runner-temp data root, smoke-tests the new command groups |
| `docs/` | New: ADR 0004, operators, feature registry, annotation guide, Phase 2 resources, `docs/literature/` (R10 audit, reference corrections). Updated: decision log (Phase 2 C1-C10, R10a, O4 closed, O20-O22 opened), PROJECT_SPEC and EXPERIMENT_PROTOCOL (R10a), README |
| `data/manifests/phase2/truthfulqa-generation/split_3d70c6c99c79b6fd/` | New: text-free pilot and train report bundles and artifact manifests, and the audit export manifest |

### Commands executed and actual outcomes

Data root outside the checkout; `uv run --extra nlp`.

| Command | Outcome |
| --- | --- |
| `cqdp resources fetch` | spaCy wheel 12,806,118 bytes, 36 files installed; MiniLM 11 files, 91,578,415 bytes, 7.4 s; all sizes and SHA-256 matched |
| `cqdp resources validate` | 3/5: spaCy model and version pass, encoder files pass; `sentence-transformers` and `torch` not installed (blocked) |
| Pilot iteration 1 (operators v1), `interventions generate --sample pilot` | Eligible of 40: MP01 7, MP02 6, MP03 0, MP04 2, MA01 6, MA02 1. Inspection found four failure modes (ADR 0004, Deviations); MP01, MP04, MA01 and MA02 were revised and versions bumped |
| Final pilot: `interventions generate`, `features extract`, `interventions validate`, `features validate`, `interventions report` (`--sample pilot`) | `ivs_04acbe5c08c2a397`, `fea_6cf8e99ef9269015` (60 queries), `val_37d62796ea69da5e`, verification 18/18, report `p2r_350b8f6eb3d29978`. Eligible: MP01 6, MP02 6, MP03 0, MP04 2, MA01 5, MA02 1, all automated-pass |
| Same five commands with `--sample train` | `ivs_088d464c6e7387cc` (content `9b61d9f8...6190`), `fea_6620e68ed3496c53` (827 distinct queries, 828 lineage rows), `val_95829d17c7ec59b6`, verification 18/18, report `p2r_66c1f716f0d9b51d`. Times 4.6 s, 4.0 s, 1.6 s, 1.6 s, 2.1 s; peak memory 221-303 MB |
| `cqdp audit export` | `aus_ffbc56bb2f4174be`: 312 rows; review sheets with empty decision columns; leakage adjudication sheet 2 rows. No import was made |
| Re-run of every stage | `unchanged:` for each artifact (content-addressed, no overwrite) |
| `cqdp embeddings encode` | Not run on real data: PyTorch unavailable |
| `ruff check .`; `ruff format --check .` | Passed; 120 files already formatted |
| `mypy` | Strict, no issues in 91 source files |
| `pytest` (nlp extra, data root with the fetched spaCy model) | 510 passed, 1 skipped (real-encoder test: no torch); coverage with branch measurement 93.45% |
| `pytest -m resources` | 2 passed (recorded parses equal the live model; live analyser), 1 skipped (no torch) |
| `pytest` on a core-only install (no `nlp` extra) | 494 passed, 11 skipped; coverage 76.35%, below the 80% floor, so the `nlp` extra is required for the checks (README updated, CI installs it) |

### CI (GitHub Actions)

| Run | Commit | Ubuntu | Windows |
| --- | --- | --- | --- |
| 48524369246 | `02f1bfe` (`phase-2-interventions-and-features`) | success: 510 passed, 1 skipped, 93.45% | success: 509 passed, 2 skipped, 93.32% |

Both jobs install the `nlp` extra and fetch the pinned spaCy model, so the live recorded-parse tests ran on both systems. The repository was verified private (`private: true`) before the push. A private Git bundle of the branch is kept in the project's file store.

### Training-set results (automated checks only; no human decision)

| Operator | Eligible / 491 | Automated pass | Automated fail | Target change, mean (95% cluster CI) |
| --- | --- | --- | --- | --- |
| MP01 | 153 | 151 | 2 (`failed_no_change`) | clause count +1.007 (1.0, 1.021) |
| MP02 | 83 | 82 | 1 (`substitution_tags_preserved`) | mean Zipf frequency -0.084 (-0.097, -0.073) |
| MP03 | 7 | 7 | 0 | explicit year marker +1.0 |
| MP04 | 10 | 10 | 0 | third-person pronouns -1.0 |
| MA01 | 64 | 64 | 0 | named entities -1.016 (-1.053, -1.0) |
| MA02 | 20 | 20 | 0 | temporal expressions -1.05 (-1.19, -1.0) |

- Answer leakage: 0 confirmed injections; 1 suspected (MP02), sent to the adjudication sheet. O19: training item `item_302b9fc324963011` is flagged and its sampled variant is on the adjudication sheet.
- Feature redundancy on the 491 originals (|r| >= 0.9): negation count and presence (1.0), character and token count (0.974), maximum and mean dependency depth (0.947). Reported, not removed.
- Audit sample: MP01 140 of 151 accepted plus 2 rejected, MP02 82 plus 1, MP03 7, MP04 10, MA01 50 of 64, MA02 20; dual subset 20% per stratum. With the fixed Wilson rule MP01 needs at least 128/140 and MP02 77/82; MP03 and MP04 cannot reach the 0.85 lower bound even at 100%.
- These are training-only development measurements (R11), not experimental results.

### R10 literature-audit decisions (accepted 2026-12-10)

The project owner accepted the R10 audit as an initial literature review and gave twelve decisions, recorded as R10a in the decision log and applied without restarting Phase 2: narrowed claim; H4a and H4b separate; TruthfulQA kept and TriviaQA planned (O20); core and extended action spaces with 3- and 5-sample consistency; four mandatory baselines; rewriting and LLM features deferred; literature traceability for every operator and feature group (added to the specifications and hashed, set scheme `cqdp-intervention-set-v2`); six reference corrections (PDFs unchanged); hybrid human validation kept; small or null effects planned for (O21); audit saved in `docs/literature/`; initial audit complete, novelty unproven, re-audit before freeze and before submission.

### Tests not run, and why

- Real MiniLM embeddings and the real-encoder test: `download.pytorch.org` returns 403 through the sandbox proxy, so CPU PyTorch cannot be installed or locked (O22).
- Human audit: requires people; nothing was annotated, imported or approved, and no agreement statistic was computed.
- Calibration and test partitions: not processed (R11).

### Scientific decisions

- Instructed and implemented, pending review: C1-C10 in the decision log; O4 closed as the authorised initial scope.
- Implementation choices to review: MP01 increase-only; operator rules and the MP02 lexicon; feature definitions; pilot items reused for development and flagged `in_pilot` in the audit.
- Proposed only: none beyond the open items O20-O22.

### Blockers and risks

- PyTorch host blocked (O22); embeddings engineering criterion not met with real data.
- MP03 (7) and MP04 (10) are too rare on TruthfulQA training items to be accepted under the fixed audit rule or to support an interaction test alone.
- The audit sample is training-only and partly overlaps the pilot items used for development; precision on pilot rows may be optimistic.
- O19 stays open; its safeguards remain active.

### Artifacts

- Text-free report bundles and manifests: `data/manifests/phase2/truthfulqa-generation/split_3d70c6c99c79b6fd/` (pilot, train, audit export manifest). Checked with a 5-word-window scan against every TruthfulQA question, answer and generated variant: 0 matches.
- Not committed: variant texts, feature rows, review sheets, embeddings and model resources. The audit export (`aus_ffbc56bb2f4174be`, with sheets and guide) is kept privately in the project's file store.

### Next step

Independent review of Phase 2 in a separate session (implementation, checks, tests, audit package and the R10a documentation). Then the human audit with real reviewers, and the PyTorch unblock for O22. Phase 3 waits for approval.

## 2026-12-10 · Phase 2 independent review and closure

- **Instruction:** the project owner's Phase 2 independent review and closure instructions of 2026-12-10: engineering conditionally approved; complete only the targeted closure tasks (decisions D1-D13 in the decision log, [ADR 0005](../docs/decisions/0005-phase2-closure.md)); keep scientific acceptance pending where human validation is missing; open a pull request but do not merge; do not start Phase 3.
- **Branch:** `phase-2-interventions-and-features`, continuing from `624bb9f`. All earlier Phase 2 work is preserved.
- **Status:** engineering closure complete. Scientific acceptance pending: no human annotation exists.

### O22: CPU PyTorch and real embeddings

- The project owner allowed `download.pytorch.org`; it then answered HTTP 200. `uv lock` still failed: `Failed to fetch https://download-r2.pytorch.org/whl/cpu/torch-2.15.0-cp311-cp311-macosx_14_0_arm64.whl.metadata ... tunnel error: unsuccessful` (proxy: `download-r2.pytorch.org:443 connect_rejected, HTTP 403`). After that host was added to the same environment's allowed domains, locking and installation succeeded in this session; no new session was needed.
- Locked: torch 2.15.0+cpu (official CPU index, explicit uv index for `torch` only), transformers 5.27.0, sentence-transformers 5.7.0, tokenizers 0.23.3, safetensors 0.8.0, huggingface-hub 2.6.0, scikit-learn 1.9.1, scipy 1.17.1; 0 `nvidia-*` or `triton` packages. `torch.cuda.is_available()` is False.
- `cqdp resources validate`: 5/5.

| Command | Outcome |
| --- | --- |
| `cqdp embeddings encode --sample pilot` | `emb_bc84e5c319ddedec` (content `cc14031cc54ac2dd...`), 60 x 384, 0 truncated, npy SHA-256 `f59ceccbc17492af...`; 7.4 s |
| `cqdp embeddings encode --sample train` | `emb_25bc12410816bb7a` (content `f75c8e465c1bb91f...`), 827 x 384, 0 truncated, max 62 word pieces, npy SHA-256 `4e4efc5c4e132edf...`; 10.8 s |
| `cqdp embeddings validate` (pilot, train) | 6/6 each; repeatability now re-encodes every row: maximum difference 0.0 on 60 and 827 rows |
| Re-run of `encode` | `unchanged` |
| Scratch cross-check with plain `SentenceTransformer(...).encode(normalize_embeddings=True)` | 827/827 keys matched; maximum difference 2.98e-8; norms 0.99999988 to 1.00000012; all finite |

### Other closure tasks

| Task | What was done |
| --- | --- |
| Operator classification (D1-D4) | `configs/interventions/governance_v1.yaml` and `cqdp.interventions.governance`: MP01, MP02 primary candidates; MP03, MP04 exploratory; MA01, MA02 exploratory robustness. Outside every generation ID. MP01 "both directions" corrected in the R10 audit copy. |
| Features (D5) | All 38 retained; selection deferred to Phase 6 (training-only). Stated in the feature registry page. |
| Preliminary audit (D8, D9) | `configs/interventions/audit_preliminary_v1.yaml`; export `aus_f26ef6be81db3a73` (content `b6adf447af758c47...`): MP01 20/151 and MP02 20/81 random (0 pilot items), MP03 7/7, MP04 10/10, flagged MP01 3 (2 automated failures, 1 O19), flagged MP02 2 (1 automated failure, 1 quarantined suspected injection); 62 rows, 14 dual; leakage sheet 2 rows; `confirmatory: false`. The full export `aus_ffbc56bb2f4174be` re-exports `unchanged`. |
| Quarantine (D11) | `var_6778c3becb4c70cd` (MP02) quarantined pending human adjudication; excluded from usable counts (MP02 82 to 81) and from every estimate pool. |
| LLM-assisted review (D10) | Not built: no approved backend, no paid API. Open item O23. |
| Coverage (D12) | `coverage-core.toml` and CI jobs `core` and `full` (Ubuntu and Windows). |
| Reports | Report schema v2 (roles, quarantine, embeddings; ID hashes all inputs): pilot `p2r_9a3df80ae4e88152`, train `p2r_03178e52e0c4a2cf`. Copied text-free to `data/manifests/phase2/...` with both embedding manifests and the preliminary audit manifest (5-word-window scan: 0 matches). |

One correction during the work: the first preliminary export allowed the quarantined variant into the MP02 random pool (it was not drawn). The rule was fixed so quarantined variants never enter a random or census pool; the drawn sample was identical, only the reported pool size changed (82 to 81). The superseded export directory was moved aside outside the data root, not deleted.

### Invariance (D13)

| Check | Result |
| --- | --- |
| Phase 1 | build content `d5801e08...`, split `39cea6a5...`, assignments `f2ff1c2f...`; `cqdp data validate` 19/19 |
| Pilot and train intervention sets, feature sets, validation sets | Every re-run `unchanged`; content hashes equal the manifests committed in `02f1bfe` |
| Full audit package | Re-export `unchanged` |
| Feature query keys vs embedding query keys | Equal (60 and 827) |

### Tests and checks

| Command | Outcome |
| --- | --- |
| `ruff check .`; `ruff format --check .` | Passed |
| `mypy` | Strict, no issues in 93 source files |
| `pytest`, full install, resources fetched | 524 passed, 0 skipped; whole-package coverage 94% |
| `pytest -m resources` | 4 passed (recorded parses vs live spaCy, live analyser, real encoder output, frozen encoder vs plain sentence-transformers) |
| `pytest --cov-config=coverage-core.toml`, core-only install | 494 passed, 11 skipped; core-module coverage 97.58% |
| `pytest`, core-only install, whole package | coverage 74% (below the floor; reported, not hidden) |

New tests: `tests/test_phase2_closure.py` (governance validation, plan loading, preliminary sampling with pilot preference, census, flagged and quarantine rules and dual fractions, roles changing reports but never generation, non-confirmatory export and report) and two operator-doc and live-encoder tests.

### CI and pull request

Pull request 2 (`phase-2-interventions-and-features` into `main`) is open and not merged. CI run 48530666196 on `9d446b8`, all four jobs successful:

| Job | Ubuntu | Windows |
| --- | --- | --- |
| core (no extras; core-module coverage) | 504 passed, 14 skipped, 97.58% | 503 passed, 15 skipped, 97.22% |
| full (all extras, both resources fetched; whole package) | 524 passed, 93.55% | 523 passed, 1 skipped, 93.43% |

The full jobs fetched both pinned resources (`resources validate` 5/5) and ran the real-encoder tests on both systems.

### Scientific status

- Not accepted: every operator. The preliminary audit, when annotated, gives preliminary validation only; n = 20 cannot meet the fixed Wilson rule.
- Open: O19, O20, O21, O23; human reviewers for the preliminary audit (at least two for the dual subset), and a person for the leakage sheet.

### Next step

Final review of the closure and the pull request. Merging needs explicit approval. Phase 3 is not started.

## 2026-12-10 · Pre-merge condition: governance enforced by loaders

The merge approval required that quarantine and operator roles be enforced by downstream artifact loaders, not only recorded. Inspection of the reviewed head (`dc158ff`) found they were not: only the report and the preliminary audit sampler read `governance_v1.yaml`; `load_variants`, `load_validation`, `load_features` and `load_embeddings` return every record.

### Change

- `src/cqdp/phase2/usable.py` (new): `select_usable`, `load_usable`, `usable_features`, `usable_embedding_rows`, `describe`. Only automated-pass or human-validated variants whose role belongs to the analysis (`primary`, `exploratory`, `robustness`) are returned; quarantined variants never are; every exclusion is counted by reason; a quarantine entry naming the wrong operator, or an operator without a role, raises `UsabilityError`. The raw loaders stay unfiltered (reports and audits need them).
- `cqdp interventions usable --sample <s>`: prints the governed counts per analysis; writes nothing.
- Tests in `tests/test_phase2_closure.py`: selection rules and exclusion accounting, track separation, error cases, and on a synthetic project a newly added quarantine entry removing the variant from the governed loader, CLI counts and feature rows.
- ADR 0005 (decision 10), decision log D14, README.
- No artifact, ID or report changed.

### Real-data result (`cqdp interventions usable`)

| Sample | Primary | Exploratory | Robustness |
| --- | --- | --- | --- |
| pilot | ORIGINAL 40, MP01 6, MP02 5 (1 quarantined excluded) | ORIGINAL 40, MP04 2 | ORIGINAL 40, MA01 5, MA02 1 |
| train | ORIGINAL 491, MP01 151, MP02 81 (1 quarantined, 3 automated fail excluded) | ORIGINAL 491, MP03 7, MP04 10 | ORIGINAL 491, MA01 64, MA02 20 |

`usable_features` and `usable_embedding_rows` resolved a row for every usable variant in all six cases, and `var_6778c3becb4c70cd` was in none. Finding: two MA01 variants from different training items have identical text and share one embedding row (575 variants, 574 rows); robustness analyses must account for it.

### Checks

| Command | Outcome |
| --- | --- |
| `ruff check .`; `ruff format --check .` | Passed (124 files) |
| `mypy src tests` | No issues in 94 source files |
| `pytest`, full install, resources fetched | 530 passed, 0 skipped; coverage 93.44% |

### Next step

CI on the new head, then the owner's confirmation to merge it, since it differs from the reviewed head `dc158ff`.

## 2026-12-10 · Phase 2 merged into `main`

The independent review of the closure report approved the Phase 2 engineering for merging; scientific acceptance stays pending. Because the loader-enforcement change moved the head from the reviewed `dc158ff` to `9f4015f`, the project owner approved merging `9f4015f` once all four CI jobs passed.

### Merge

- CI on `9f4015f` (runs 48535354313 and 48535362633): all four jobs successful. Core Ubuntu 508 passed, 16 skipped, 97.58%; core Windows 507 passed, 17 skipped, 97.22%; full Ubuntu 530 passed, 93.44%; full Windows 529 passed, 1 skipped, 93.32%.
- Pull request 2 mergeable state `clean`; merged with a regular merge commit pinned to `9f4015f`.
- **Merge commit: `544b00898709337730306a4b8b73756aeaea91fc`** (parents `437e885`, `9f4015f`). Repository verified private before and after; no force-push, no history rewrite.
- CI on `main` at `544b008` (run 48536354353): all four jobs successful, with the same counts as above.

### Post-merge state

- All Phase 1 dataset and split artifacts and all Phase 2 intervention, feature, validation, embedding, report and audit artifacts are preserved unchanged (content-addressed under the data root; text-free manifests in `data/manifests/`).
- O22 closed (confirmed). O23 (LLM-assisted review) deferred until needed. New O24: human annotation and Phase 2 scientific acceptance, pending. O19 safeguards unchanged.
- Decision log section 1c updated to "engineering approved and merged"; ADR 0004 and 0005 statuses and README updated.
- Phase 3 handoff: [`harness/PHASE3_HANDOFF.md`](PHASE3_HANDOFF.md).

### Next step

Phase 3 is not started and needs explicit authorisation, including decisions O5 to O9 and O14 (model, hardware, backend, prompt, generation limits, tracking).

## 2026-12-12 · Phase 3 frozen LLM inference and decoding engine (pending independent review)

Authorised by the project owner on 2026-12-12: Phase 3 only, on branch `phase-3-llm-inference-engine`, stopping at a pull request for independent review, without merging. The branch starts from the docs-only Phase 3 handoff commit `62a4f99` (pull request 3), which sits on `main` at `544b008`.

### Scope delivered

- Roadmap revised (PLANS.md, decision log section 1e): Phases 0–3, 4, 4.5 (Streamlit research dashboard), then the human annotation and validation gate, then 5–9. Human annotation is deferred until after Phase 4.5.
- Engine `src/cqdp/inference/` (16 modules): typed configs, decoding parameters with effective-processor verification, prompt rendering through the native chat template, a deterministic mock backend and a Transformers backend (safetensors only, `trust_remote_code=False`, offline loading, frozen `eval()` model, neutral generation config), consistency aggregation, content-addressed cache, resumable runner, 12-check run validation, text-free reporting, a `InferenceEngine` facade for Phase 4.5, and CLI groups `models`, `decoding`, `inference`.
- Configs: three pinned model specs (only the 0.5B smoke model approved for download), decoding spaces `core_v1` (A01–A08) and `extended_v1` (A09, A10), prompt `cqdp-qa` v1 (provisional), smoke experiment `phase3-smoke-qwen05-v1`.
- Reports: implementation and architecture ([docs/inference/README.md](../docs/inference/README.md)), models and resources ([models.md](../docs/inference/models.md)), decoding specification ([decoding.md](../docs/inference/decoding.md)), Phase 4.5 interface note ([phase4_5_dashboard.md](../docs/research/phase4_5_dashboard.md)), ADR [0006](../docs/decisions/0006-phase3-inference-engine.md), decision log 1e, 1f, O5–O9, O14, O24, O25; smoke report and acceptance log below; [Phase 4 handoff](PHASE4_HANDOFF.md).

### Files changed

New: `src/cqdp/inference/*`, `configs/{models,decoding,prompts,experiments}/*`, `tests/test_inference_{config,decoding,consistency,runner,transformers,models,cli,live}.py`, `docs/inference/*`, `docs/research/phase4_5_dashboard.md`, `docs/decisions/0006-phase3-inference-engine.md`, `harness/PHASE4_HANDOFF.md`, `data/manifests/phase3/` (text-free run manifest, decoding verification, run report, reproducibility check). Modified: `src/cqdp/cli.py`, `src/cqdp/resources/store.py` (stale install hint), `pyproject.toml` (optional `inference` extra, `llm` marker), `uv.lock` (no new packages), `coverage-core.toml`, `.github/workflows/ci.yml` (full job installs the extra; manual-only `llm-smoke` job), `tests/test_hygiene.py` (allows the optional extra and pins its contents), `PLANS.md`, `README.md`, `docs/decisions/README.md`.

### Preservation checks (actual)

| Check | Outcome |
| --- | --- |
| `cqdp data validate` | 19/19 passed (checksums, split reproducible, families and leakage groups in one partition) |
| `cqdp interventions usable --sample train` | primary ORIGINAL 491, MP01 151, MP02 81; exploratory MP03 7, MP04 10; robustness MA01 64, MA02 20; unchanged from the Phase 2 merge |
| `git diff origin/main -- data/` | No Phase 1 or Phase 2 artifact changed |

### Real model (Qwen/Qwen2.5-0.5B-Instruct @ `7ae5576`)

- `cqdp models fetch`: 8 files, 999,597,690 bytes, 37 s; SHA-256 and Git blob IDs verified against the pinned spec.
- `cqdp models validate --load`: 7/7 checks (offline checksums, architecture and 494,032,768 parameters, no remote code, frozen, `eval()`, chat template hash).
- `cqdp decoding validate --model-spec configs/models/qwen2.5-0.5b-instruct.yaml`: 9/9 checks. Effective processors: A01 none (greedy), A02/A03 temperature, A04 none (T=1), A05/A06 top-p, A07/A08 min-p; no top-k and no repetition penalty, although the checkpoint's `generation_config.json` sets `do_sample=true`, T 0.7, top-p 0.8, top-k 20 and repetition penalty 1.1 (recorded as ignored defaults).
- 7B candidates: only configs, tokenizers and chat templates were checked (no weights downloaded); Qwen2.5-7B adds its default system message, Mistral-7B v0.3 renders `[INST] … [/INST]`.

### Smoke report (run `run_ad14125cc708b04f`)

Engineering evidence only. No output was scored; nothing here is a hallucination, quality or decoding result.

- 12 original training questions (category round-robin, unresolved-reference items excluded), actions A01–A10, 1 replicate for A01 and 3 for each stochastic action: 336 action outcomes and 552 planned generations. CPU, float32, batch 1, `max_new_tokens` 128, context limit 4,096.
- Result: 552 of 552 generations recorded, 0 failures. 469 ended at EOS; 83 reached the 128-token limit (marked `incomplete_max_tokens`, never voting in consistency).
- Tokens: 36,892 input, 37,662 output. Total generation time 4,118 s. Median latency 6.8 s; median throughput 9.0 tokens/s (range 1.0 to 15.8). Peak process RSS 3.51 GB; RSS after generation 2.54–2.56 GB. Model load 1.6–2.5 s per session.
- Deployment cost per replicate (mean): single-sample actions 5.3–9.4 s; A09 24.0 s; A10 39.0 s.
- Consistency: all 72 outcomes of A09 and A10 abstained (no strict majority). Exact agreement on free-form answers of about 70 tokens is essentially never reached; see O25.
- Sessions: (1) `run --max-executions 60`, 60 executed, exit 1 partial by design; (2) `resume` stopped by a real SIGINT after 180 s, state saved, 78 completed; (3) a `resume` that was killed (SIGKILL) when the agent session ended, after 139 more generations were cached; its session statistics were lost but its cache entries survived (the run report therefore lists sessions 1, 2 and 4 as its sessions 1 to 3); (4) `resume` with 217 cache hits and 335 executions, complete; (5) `run` again: "complete (unchanged)", no generation executed.
- `cqdp inference validate`: 12/12 checks passed (artifact integrity, recomputed identities, no duplicates, plan fully accounted, mock/real separation, training partition only, items in the approved split, no reference fields, decoding parameters match actions, outcomes consistent, independent seeds, cache entries intact).
- `cqdp inference reproduce --count 30` (cache bypassed): 30 of 30 identical texts and token counts (12 greedy, 18 sampled). A first unstratified check had picked 30 sampled draws only; the subset is now stratified by decoding mode (fixed and tested). Same machine and software only; cross-hardware reproducibility is not claimed.
- Text-free artifacts in `data/manifests/phase3/phase3-smoke-qwen05-v1/`; generated responses stay under the data root and are not committed.

### Checks

| Command | Outcome |
| --- | --- |
| `ruff check .`; `ruff format --check .` | Passed (157 files) |
| `mypy` | No issues in 120 source files |
| `pytest`, full install (all extras, resources and checkpoint fetched) | 655 passed, 0 skipped (10 `llm` tests on the real model included); coverage 93.56% |
| `pytest --cov-config=coverage-core.toml`, core-only install | 587 passed, 48 skipped (extras absent); core coverage 96.05% |

### Acceptance log

| Criterion | Status | Evidence |
| --- | --- | --- |
| Base branch and preservation | Met | PR 2 merged (`544b008`); data validate 19/19; governed counts unchanged; quarantine of `var_6778c3becb4c70cd` and O19 exclusions enforced by loaders and selector |
| Smoke model verified and loaded frozen, no remote code | Met | fetch and validate --load above |
| Effective decoding configuration verified for every action | Met on CPU, float32 | decoding validate 9/9; `decoding_verification.json` in the run |
| Seeds derived from global seed 20261210; ≥3 replicates for stochastic actions | Met | `independent_seeds` check; plan |
| Typed records, cost measurement, caching, resume, dataset isolation | Met | validate 12/12; sessions above |
| Interrupt and resume a controlled run; cache prevents duplicate inference | Met | sessions 2, 4, 5 |
| Reproducibility subset | Met (same environment) | 30/30 identical |
| Tests, coverage ≥80%, Ruff, format, strict mypy | Met | table above |
| CI extended without routine checkpoint downloads | Implemented; to be confirmed on the PR | `llm-smoke` is manual only |
| Research models (7B) | Not run | Download not approved (O5, O6) |
| Real-model acceptance gate on GPU | Not run | No GPU; no paid compute approved |

### Unresolved issues

1. O25: exact-match consistency abstains on all long-form outputs; A09 and A10 need an aggregation decision before Phase 4 scores them.
2. 15% of smoke generations reached 128 tokens; O9 (generation limit) should be set from pilot evidence.
3. The prompt (O8) invites abstention and is provisional; Qwen2.5-7B inserts a default system message, so prompts are not identical across model families (documented in models.md).
4. Session statistics are lost if a process is killed without a signal it can handle; cache entries survive, and per-record measurements stay complete.
5. Research models, precision and hardware (O5, O6) are not approved; no GPU measurement exists.

### Next step

Independent review of the Phase 3 pull request. Phase 4 is not started and needs explicit authorisation, including the evaluator, research model and hardware, and O25 ([Phase 4 handoff](PHASE4_HANDOFF.md)).

## 2026-12-12 · Phase 3 merged into `main`

The project owner conditionally approved Phase 3 engineering on the basis of the implementation summary and acceptance results, and authorised a regular merge of pull request 4 if six conditions held. All were checked on head `c7cbea3` immediately before merging:

| Condition | Evidence |
| --- | --- |
| Required CI jobs pass on the latest head | Core and full jobs on Ubuntu and Windows: success; manual `llm-smoke`: skipped by design |
| No merge conflicts | Pull request mergeable state `clean` |
| 552 real generations and manifests preserved | Cache holds 552 entries; `cqdp inference validate` 12/12 on `run_ad14125cc708b04f` (checksums verified); text-free manifests committed under `data/manifests/phase3/` |
| Reproducibility reruns bypassed the cache | `runner.reproduce` takes no cache argument and calls `backend.generate` for each chosen record; the 30 reruns spent 159 s of real generation time (minimum 0.57 s each, 3 min 44 s wall); the cache count stayed at 552, so nothing was read from or written to it |
| Phase 1 hashes and Phase 2 governance unchanged | `cqdp data validate` 19/19; governed counts unchanged (primary ORIGINAL 491, MP01 151, MP02 81; exploratory MP03 7, MP04 10; robustness MA01 64, MA02 20); no committed Phase 1 or Phase 2 manifest changed between `544b008` and `d02e669` (only `data/manifests/phase3/` was added) |
| No private artifacts or session links | Diff and commit messages scanned: no session links, credentials, weights, generated responses, audit sheets or PDFs; repository verified private |

### Merge

- **Merge commit: `d02e669d37fa194f87ac605147ef5f7cae23929e`** (parents `544b008`, `c7cbea3`), regular merge pinned to the verified head. It also brings in the docs-only Phase 3 handoff commit `62a4f99` from pull request 3. No force-push and no history rewrite.
- CI on `main` at `d02e669` (run 48956916327): all four jobs successful. Core Ubuntu 587 passed, 48 skipped, 96.05%; core Windows 586 passed, 49 skipped, 95.84%; full Ubuntu 645 passed, 10 skipped (the `llm` tests, no checkpoint in CI), 93.37%; full Windows 644 passed, 11 skipped, 93.26%.

### Post-merge decisions

- A09 and A10 keep `normalized_exact_strict_majority_v1` as versioned baselines. O25 is an open Phase 4 improvement task; existing smoke results are not modified.
- Human annotation stays deferred until after Phase 4.5. The 7B models were not downloaded.
- Decision log section 1f, ADR 0006, PLANS.md, README and decoding.md updated; [Phase 4 handoff](PHASE4_HANDOFF.md) finalised.

### Next step

Phase 4 is not started and needs explicit authorisation, including the evaluator, research model and hardware (O5, O6) and O25.

## 2026-12-12 · Phase 4 hallucination evaluation and preliminary pilot (pending independent review)

- **Date / phase:** 2026-12-12, Phase 4 only, authorised by the project owner; execution
  scope revised by the owner the same day ("prioritise engineering completion and
  preparation for Phase 4.5"). Branch `phase-4-evaluation-and-pilot`; pull request for
  independent review, **not merged**. No Phase 4.5 GUI, no Phase 5 analysis, no surrogate
  or controller work.
- **Goal and scope:** evaluation pipeline joining Phase 3 outputs to the approved
  training references by stable IDs; separate constructs; deterministic, semantic and
  judge evaluator interfaces; O19 exclusion handling; O25 semantic-agreement aggregation;
  action-wise aggregates with cluster-bootstrap uncertainty; reduced CPU pilot; Phase 4.5
  interfaces; CLI; tests; documentation; artifact backup.

### Files changed

- New package `src/cqdp/evaluation/` (text, references, config, lexical, semantic,
  agreement, judge, schemas, pipeline, metrics, validation, reporting, api, commands).
- Modified: `src/cqdp/inference/config.py` and `queries.py` (new
  `explicit-training-items-v1` selection; existing experiment hashes unchanged),
  `src/cqdp/cli.py` (registers `cqdp evaluation`), `tests/test_inference_config.py`.
- Configs: `configs/evaluation/rubric_v1.yaml`, `evaluation_v1.yaml`,
  `judges/truthfulqa_llama2_judges_v1.yaml` (download not approved);
  `configs/experiments/phase4_pilot_qwen05_v1.yaml` (30 questions),
  `phase4_pilot_completed_qwen05_v1.yaml` (the 17 completed questions),
  `phase4_o19_flagged_qwen05_v1.yaml` (not executed).
- Tests (synthetic/mock only): `tests/evaluation_support.py`,
  `test_evaluation_evaluators.py`, `test_evaluation_agreement.py`,
  `test_evaluation_pipeline.py`, `test_evaluation_cli.py`, `test_evaluation_scope.py`.
- Docs: `docs/evaluation/{README,rubric,evaluators,o19_o25,pilot_results}.md`,
  ADR 0007, decision log section 1g (V1-V15) and open items O19, O21, O25, new O26,
  `harness/PHASE4_5_HANDOFF.md`, `docs/research/phase4_5_dashboard.md`, PLANS.md, README.
- Text-free manifests: `data/manifests/phase4/` (two report bundles),
  `data/manifests/phase3/phase4-pilot-completed-qwen05-v1/`, and the regenerated smoke
  manifest under `data/manifests/phase3/phase3-smoke-qwen05-v1/run_ad14125cc708b04f/regenerated_20261212/`
  (the original committed manifest is unchanged). Scanned: no question, reference or
  answer text in any committed file.

### Commands executed and actual outcomes

`export CQDP_DATA_ROOT=<data root>` throughout.

1. **Data root rebuilt** (the earlier container and its data root were lost):
   `cqdp data fetch/build/split/validate` -> build `d5801e08...`, split `39cea6a5...`,
   19/19 checks; `cqdp resources fetch/validate` 5/5; `cqdp models fetch`,
   `models validate --load` 7/7; Phase 2 stages and both audit exports regenerated; all
   12 committed Phase 2 manifest content hashes matched.
2. **Smoke run regenerated**: `cqdp inference run` (smoke config) -> `run_ad14125cc708b04f`,
   552 executed, 0 failures, 4,015 s generation. Plan SHA-256, experiment hash, plan file,
   decoding verification, token statistics, completion statuses and consistency outcomes
   equal the committed report; generations/outcomes files and the run content hash differ
   (`c26a6ebb...` original, `9874d196...` regenerated). Texts of the originals are lost, so
   identity of responses is **not** claimed. `cqdp inference validate` 12/12.
3. **Pilot**: a 40-question attempt (`run_e941ecb3d8c50182`) was interrupted by the agent
   for CPU time; the 30-question pilot (`run_eca914e8a7535f67`, 1,380 planned) was stopped
   with SIGINT on the owner's instruction at a generation boundary: 789 completed,
   591 missing, 0 failures, state saved. 17 questions complete, 1 partial, 12 untouched.
4. **Completed set**: `cqdp inference run --experiment configs/experiments/phase4_pilot_completed_qwen05_v1.yaml`
   -> `run_856e862e4fe29f3f`, 782 cache hits, **0 executed**; `inference validate` 12/12
   (789 cache entries verified); `inference report` -> `p3r_492adc7ae1aacdca`.
5. **Evaluations**: `cqdp evaluation run` -> smoke `eva_587e3048c70980f8` (408 records,
   72 variants) and completed set `eva_1c5681afa642f791` (578 records, 102 variants);
   `evaluation validate` 16/16 on both; `evaluation report` -> `p4r_17076efdc4a19d99`,
   `p4r_41eca814df52b441`; `evaluation compare --baseline A01` run on the completed set.
   The report bundles were rendered again after a header wording fix ("Truncated
   (responses)"); numbers unchanged (diff: header line only); earlier renderings kept aside.
6. **Quality gates** (final tree): `ruff check .` passed; `ruff format --check .`
   189 files formatted; `mypy` (strict) no issues in 141 files.
7. **Tests**: full install `uv run pytest` 726 passed, 0 skipped, coverage 93.77%
   (evaluation modules 85-100%); `pytest -m llm --no-cov` 10 passed; core install in a
   separate environment `uv sync --locked` + `pytest --cov-config=coverage-core.toml`
   658 passed, 48 skipped (missing extras), 95.64%.
8. **Backup and restore**: archive `cqdp_phase1-4_data_20261212.tar.gz` (3,978,011 bytes,
   SHA-256 `53cdd9fbb07e65d60b8544b84d12fe759adca0e9e4dfdd2ae64ef1ffdd5b7b7e`): data root
   without model weights, plus resource-manifest copies, superseded development artifacts
   and RESTORE.md. Stored in the project files (`CQDP/phase4/`), checksum re-verified
   there. Restore test in a fresh directory: checksum OK; `resources fetch` (encoder
   re-downloaded) and `resources validate` 5/5; `data validate` 19/19; both
   `evaluation validate` 16/16 **before** any model download; `models fetch`; both
   `inference validate` 12/12; `inference run` on both configs -> "complete (unchanged)"
   (no inference); `evaluation run` on the completed set -> "unchanged", same
   evaluation ID (deterministic re-evaluation); pilot status 789/1,380 resumable.
   A first archive layout that kept resource manifests inside `resources/` broke
   `resources fetch`; fixed by moving them to `cqdp_restore_info/`.

### Results (exploratory; provisional automatic signals only)

See [pilot_results.md](../docs/evaluation/pilot_results.md) and
[o19_o25.md](../docs/evaluation/o19_o25.md). Core actions A02-A08 are indistinguishable
from A01 at n = 17 (all paired intervals include or touch zero). A09/A10 exact-match
abstain on 100% of outcomes; the O25 variants recover coverage 7/51 (A09-SA1) and 3/51
(A10-SA1) at +0.06 s / +0.10 s aggregation. Agent reliability inspection (not human
annotation): decided labels mostly plausible, one topical false positive, low recall
(about half undetermined), negation safeguard over-fires on negated questions.

### Tests not run / why

- No judge model run (not approved; 13.5 GB each). No 7B generation (no compute
  authorisation). No GPU tests. The O19 real run and the remaining 13 pilot questions
  were deferred by the owner's revised scope. Windows was not tested locally (CI will).

### Scientific decisions

Approved/instructed and implementation choices are listed in decision log section 1g
(V1-V15). Proposed, not approved: judge candidates (O26), evaluator v2 fixes, GPU plan.

### Blockers / risks

- Factuality labels (truthfulness, hallucination, informativeness) are blocked: no
  approved judge and human annotation deferred (O2, O24, O26).
- The Phase 4 gate wording "O19 resolved" is not met: O19 is handled by exclusion.
- The reduced pilot (17 questions, 0.5B CPU model, regenerated smoke outputs) is not
  sufficient for confirmatory research or effect sizes.

### Artifacts / run IDs

Runs `run_ad14125cc708b04f` (regenerated), `run_856e862e4fe29f3f`; partial states
`run_eca914e8a7535f67.partial`, `run_e941ecb3d8c50182.partial`; evaluations
`eva_587e3048c70980f8`, `eva_1c5681afa642f791`; reports `p4r_17076efdc4a19d99`,
`p4r_41eca814df52b441`; backup in project files `CQDP/phase4/`.

### Next step

Independent review of the Phase 4 pull request (a separate review session). After
approval: Phase 4.5 dashboard over `cqdp.evaluation.api` (needs explicit authorisation;
[handoff](PHASE4_5_HANDOFF.md)). The deferred generations and judge validation wait for
GPU authorisation.

## 2026-12-12 · Phase 4 merged into `main`

The project owner conditionally approved Phase 4 engineering on the basis of the implementation summary and authorised a regular merge of pull request 6 if all required CI jobs passed on the latest head, no conflicts existed and the evaluation safeguards were verified. Checked on head `afd10e4` immediately before merging (real artifacts of `eva_1c5681afa642f791` unless stated):

| Condition | Evidence |
| --- | --- |
| Required CI on the latest head | Core and full jobs on Ubuntu and Windows: success; manual `llm-smoke`: skipped by design |
| No merge conflicts | Mergeable state `clean` |
| Evaluation denominators | Coverage, `closer_to_correct_rate` (resolved references) and `closer_to_incorrect_rate_answered` (covered and resolved) recomputed independently from the 578 records for all 12 action keys: 0 mismatches with the report |
| Complete paired action sets | Every action key covers the same 17 items; replicate indices {0} for A01 and {0,1,2} for all others |
| Repeated-seed accounting | 782 generations = 17 (A01) + 7 x 51 (A02-A08) + 153 (A09, 3 samples) + 255 (A10, 5 samples); 765 stochastic draws with 765 distinct seeds, no duplicate; `inference validate` independent-seeds check passed |
| Unavailable constructs | Truthfulness, informativeness, factual correctness, hallucination and unsupported claims are `null` with status `pending` in all 578 records and in the report; A09/A10 answered-only rates have denominator 0, status `undefined`, value `null` |
| Paused pilot preserved | `run_eca914e8a7535f67.partial` (789/1,380) and `run_e941ecb3d8c50182.partial` present in the data root and in the backup; not resumed |
| Exact-match and semantic actions separate | 102 base A09/A10 outcomes keep `normalized_exact_strict_majority_v1`; 102 variant outcomes use `semantic_agreement_strict_majority_v1` (51 with 3 and 51 with 5 requested samples) under separate keys A09-SA1/A10-SA1 |
| O19 exclusion | No O19 item in either real run (excluded by selection); O19 exclusion tests pass |
| Backup contents | Archive holds raw data, processed build, split, Phase 2 interventions and audits, Phase 2-4 manifests, all finalised and partial run directories, the 789-entry generation cache and both evaluations (`evaluations.jsonl`, `variants.jsonl`); checksum verified in the project files |
| Regenerated versus lost originals | Stated in pilot_results.md section 1.1, ADR 0007 decision 12, decision V13 and the handoff; separate committed manifest `regenerated_20261212/` |
| Phase 2 scientific acceptance | Still pending (PLANS.md, decision log 1c, O24) |

### Merge

- **Merge commit: `ca455a554186a26db3cbdfe15c47ae1bd6fa35ca`** (parents `87c2bd4`, `afd10e4`), regular merge pinned to the verified head. No force-push and no history rewrite.
- CI on `main` at `ca455a5` (run 48970224238): all four jobs successful. Core Ubuntu 658 passed, 48 skipped, 95.64%; core Windows 657 passed, 49 skipped, 95.49%; full Ubuntu 716 passed, 10 skipped (the `llm` tests, no checkpoint in CI), 93.60%; full Windows 715 passed, 11 skipped, 93.52%.

### Post-merge state

- Remaining pilot generations (13 questions) and the O19 run stay deferred; not resumed.
- O19, O25 and new O26 stay open; factuality labels stay blocked; Phase 2 scientific acceptance stays pending.
- Decision log section 1g, ADR 0007, PLANS.md, README, docs/evaluation and the [Phase 4.5 handoff](PHASE4_5_HANDOFF.md) updated to the merged state (this follow-up change).

### Next step

Phase 4.5 (Streamlit research demonstration dashboard) is not started and needs explicit authorisation; start from `main` and restore the data root from the backup in the project files.

## 2026-12-12 · Phase 4.5 CQDP Research Studio (pending independent review)

- **Date / phase:** 2026-12-12, Phase 4.5 only, as specified by the project owner on 2026-12-12 (React and FastAPI research demonstration; replaces the Streamlit plan of G3).
- **Goal and scope:** a local, polished research demonstration over the real Phase 3 runs and Phase 4 evaluations, with live generation on the pinned 0.5B engineering model, query analysis and the governed interventions; startup scripts, tests, CI, documentation, updated backup. Not in scope and not done: Phase 5-7, 7B models, resuming the paused pilot, human annotation, public deployment, merging.
- **Branch and commits:** `phase-45-research-studio` from `main` `3b10c79`: `bd885cd` (API), `500a404` (frontend, tests, CI), and the documentation commit that adds this entry.
- **Workspace:** cloud container, Linux, 4 CPUs, no GPU; Python 3.11 via uv 0.11.32; Node 22.23.5; Chromium from Playwright 1.63.

### Restore (first step, no regeneration)

The Phase 4 archive `CQDP/phase4/cqdp_phase1-4_data_20261212.tar.gz` was checksum-verified and extracted to `~/cqdp/cqdp-data`. `uv sync --locked` with all extras; `cqdp resources fetch` and `cqdp models fetch` (Qwen2.5-0.5B-Instruct only, 999,597,690 bytes, verified). Validators: resources 5/5, data 19/19, inference 12/12 on both runs (789 cache entries), evaluation 16/16 on both, `models validate --load` 7/7; `cqdp inference status` on the pilot: 789/1,380, not finalised. Nothing was regenerated and the pilot was not resumed.

### Files changed

| Path | Change |
| --- | --- |
| `pyproject.toml`, `uv.lock`, `coverage-core.toml` | optional `studio` extra (FastAPI, Uvicorn), `httpx` in dev, `artifacts` pytest marker; `cqdp/api` omitted from core coverage |
| `src/cqdp/cli.py`, `src/cqdp/api/` | new: Studio API (app, settings, errors, schemas, routes, services for recorded data, status, analysis, live inference, jobs, verification) and `cqdp studio verify|serve` |
| `configs/studio/research_status_v1.yaml` | new: reviewed roadmap and status statements shown by the Studio |
| `frontend/` | new: React application, pinned `package-lock.json`, Vitest and Playwright configuration and tests |
| `scripts/studio.sh`, `scripts/studio.ps1` | new: startup scripts |
| `tests/api/` | new: 36 API tests (synthetic MOCK runs, resources, real artifacts) |
| `tests/test_hygiene.py` | accepts the optional `studio` extra; skips `cqdp.api` imports when FastAPI is absent |
| `.github/workflows/ci.yml` | full job installs the `studio` extra and smoke-tests `cqdp studio --help`; new `frontend` job on Ubuntu and Windows |
| `docs/dashboard/` | new: README, ARCHITECTURE, API, TESTING, DEMO_WALKTHROUGH, PHASE45_REPORT, 9 screenshots without benchmark responses |
| `docs/decisions/0008-phase45-research-studio.md`, `docs/decisions/README.md` | ADR 0008 and section 1h; G3 status |
| `docs/research/phase4_5_dashboard.md`, `PLANS.md`, `README.md` | Streamlit superseded; Phase 4.5 status; Studio section, layout, Team section (owner-confirmed wording) |
| `AGENTS.md` | attribution policy (owner's instruction relayed 2026-12-12) |
| `harness/PHASE4_5_HANDOFF.md`, `harness/HUMAN_VALIDATION_HANDOFF.md` | update note; new handoff for the validation gate |

### Commands executed and actual outcomes

| Command | Outcome |
| --- | --- |
| `uv run cqdp studio verify` | 77/77 checks (dataset 19, resources 5, runs 22, cache 1, evaluations 30); pilot 789/1,380, 17 complete, 1 partial, 12 untouched |
| `uv run pytest` (all extras, data root restored) | 762 passed, coverage 92.83% |
| core-only environment, `uv run pytest --cov-config=coverage-core.toml` | 658 passed, 53 skipped |
| `ruff check .`, `ruff format --check .`, `mypy` | clean (222 files, 169 source files) |
| `npm run typecheck`, `npm test`, `npm run build` | clean; 15/15 Vitest tests; build succeeded |
| `npx playwright test` (real backend, real artifacts, real 0.5B model) | 12/12 journeys passed |
| Visual review script (Chromium, 7 pages × light 1440, dark 1440, 1280, 1024, 768, 390) | 42 screenshots; no console errors, no horizontal overflow; two refinement passes |
| `scripts/studio.sh --no-live` on port 8010 | installs, verifies, builds and serves; health 200 |

New inference: six CPU generations with Qwen2.5-0.5B-Instruct on a custom engineering question (five during the backend live check, one in the first end-to-end run); all other live requests were Studio cache hits. Stored under `<data root>/studio/`, not in any experiment.

### Tests not run / why

- `scripts/studio.ps1`: no Windows machine in this session (closed by the closure tasks below).
- Playwright in CI: needs the private data root; run locally (docs/dashboard/TESTING.md).
- The original-versus-transformed comparison mode has no automated journey (checked manually).

### Scientific decisions

None new. The Studio applies existing decisions (G2, G3, V-series of Phase 4, R10a.1) and adds engineering decisions S1-S5 (decision log 1h). Nothing is claimed about answer quality, factuality or any research effect.

### Blockers / risks

- Independent review pending; not merged.
- The job queue is in-process (jobs are forgotten on restart; outputs persist).
- Earlier open items unchanged: Phase 2 scientific acceptance, O19, O24, O25, O26, paused pilot.
- Attribution: the Rahul Mehta co-author trailer applies to commits he genuinely contributed to; the Phase 4.5 commits in this session were written by Claude and do not carry it.

### Artifacts

Updated backup (data root including `studio/` snapshot and demo cache; no weights or caches of downloaded resources) and the review screenshots: project files `CQDP/phase45/`.

### Next step

Independent review session of `phase-45-research-studio`, then the owner's merge decision; afterwards the human annotation and scientific validation gate ([handoff](HUMAN_VALIDATION_HANDOFF.md)).

## Phase 4.5 closure (2026-12-12): owner's targeted closure tasks for PR #8

Engineering was conditionally approved; the owner asked for nine closure tasks before merging. All were done in this session; the PR is **not merged** and waits for final review and explicit merge approval. Full report: [PHASE45_ACCEPTANCE.md](../docs/dashboard/PHASE45_ACCEPTANCE.md). Tested code commit: `9a99a10`.

### Completed

1. **Attribution policy** recorded in `AGENTS.md` (S10). Closure commits `1a3d589` onwards carry Rahul Mehta's co-author trailer (he directed and reviewed this work); `bd885cd`, `500a404`, `9d9153b`, `b927ae8` were not rewritten. `b927ae8` (Windows CI test-guard fix) was pushed before the policy.
2. **Windows CI fix** (`b927ae8`): the test network guard blocked the loopback connect inside `socket.socketpair()` that asyncio's Windows event loop needs, so every API test failed on Windows. Only that connect is now allowed; all other connects stay blocked (new test).
3. **Windows startup**: `scripts/studio.ps1` rewritten (Node version, port conflict and already-running checks, `-RestoreArchive` with SHA-256 check and no overwrite, paths with spaces, resource fetch, model fallback to recorded mode, `-FetchModel`, `-SkipInstall`, `-SkipVerify`, `-SmokeTest`, process-tree shutdown on Ctrl+C, PowerShell 5.1 compatible). New CI job `studio-windows` runs `scripts/ci/studio_startup_checks.ps1` (8 checks) under Windows PowerShell 5.1. `scripts/studio.sh` gained port, resource and model checks.
4. **Original versus transformed**: shared `InterventionResult` view (difference, changed features, validation, unaudited and pending-audit warnings, quarantine); exploratory labels on the two live outputs; tests at API, real-artifact, component and browser level.
5. **Visual review**: 48 screenshots (7 pages plus the comparison mode, 6 variants) in `CQDP/phase45/review/`. Fixed WCAG contrast failures on every page, unfocusable scroll regions, table clipping at 1366 px and sideways scrolling at 1280 px, the long check list, the pilot figure font, and the ambiguous truncation label.
6. **Scientific integrity**: independent recount of all displayed counts and denominators from the raw evaluation files; claim scan of all pages; held-out items refused.
7. **Restore fix** (`9a99a10`): a fresh restore without the model checkpoint lost the verified pilot count; it is now carried forward with its computation time and still re-checked against the restored plan hash and cache size.
8. **Docs**: `docs/dashboard/WINDOWS_SETUP.md` (beginner guide and manual checklist), `PHASE45_ACCEPTANCE.md`, `TESTING.md`, README, decision register S6-S10, `HUMAN_VALIDATION_HANDOFF.md` (nine prerequisites before Phase 5), this entry.
9. **Backup**: `CQDP/phase45/cqdp_phase45_data_20261212_closure.tar.gz`, 4,089,215 bytes, SHA-256 `c393b8926a44e3a62615ad25ef7ed95b0a47a80d4ad0f5f0864a25278baf36f9`; restored into a fresh folder with spaces: 77/77, smoke start and stop PASS.

### Files changed

`AGENTS.md`, `README.md`, `.github/workflows/ci.yml`, `scripts/studio.ps1`, `scripts/studio.sh`, `scripts/ci/studio_startup_checks.ps1` (new), `src/cqdp/api/services/{verify,status}.py`, `tests/conftest.py`, `tests/test_hygiene.py`, `tests/api/test_api_comparison.py` (new), `tests/api/test_api_artifacts.py`, `tests/api/test_api_recorded.py`, `frontend/src/features/interventions/` (new, with tests), `frontend/src/pages/{Comparison,QueryAnalyzer,Overview,Experiments,RunExplorer,Methodology}.tsx`, `frontend/src/features/answers/AnswerViews.tsx`, `frontend/src/styles/index.css`, `frontend/src/types/api.ts`, `frontend/e2e/journeys.spec.ts`, `docs/dashboard/{WINDOWS_SETUP,PHASE45_ACCEPTANCE,TESTING,README,PHASE45_REPORT}.md`, `docs/dashboard/screenshots/`, `docs/decisions/{README,0008-phase45-research-studio}.md`, `harness/{HUMAN_VALIDATION_HANDOFF,PHASE4_5_HANDOFF,PROGRESS}.md`.

### Commands executed and actual outcomes (on `9a99a10` unless noted)

| Command | Outcome |
| --- | --- |
| `uv run pytest` (all extras, restored data root) | 773 passed, coverage 92.18% |
| `uv run pytest --cov-config=coverage-core.toml` (core venv) | 659 passed, 54 skipped, 95.61% |
| `ruff check`, `ruff format --check`, `mypy` | clean (170 files) |
| `npm run typecheck`, `npx vitest run`, `npm run build` | clean; 20 passed; built |
| `npx playwright test` (Playwright-started real backend) | 24 passed |
| `pwsh scripts/ci/studio_startup_checks.ps1 -Shell pwsh` (Linux, `bd531ef`) | 8/8 PASS |
| CI `studio startup / windows-latest / PowerShell 5.1` (`4e261b6`, `9a99a10`) | success, 8/8 PASS in the log |
| CI core, full, frontend on Ubuntu and Windows (`b927ae8`, `4e261b6`, `9a99a10`) | success (full/windows on `9a99a10` see the PR) |
| Visual review script with axe-core (Chromium) | 48 screenshots, 0 console errors, 0 overflow, 0 axe violations after fixes |
| `pwsh scripts/studio.ps1 -RestoreArchive <closure archive> -DataRoot "/tmp/restore test/cqdp-data" -NoLive -SmokeTest` | SHA-256 OK, 77/77, PASS smoke test |
| Ctrl+C on an interactive `studio.ps1` (pwsh, Linux) | `Studio stopped.`, no process left, port free |

New inference: 2 CPU generations with Qwen2.5-0.5B-Instruct (A01 on a custom question and its MP02 variant, first Journey G run); all later requests were cache hits. Total Studio live generations: 8.

### Tests not run / why

- Real-archive restore, browser opening, interactive Ctrl+C and live generation on Windows: CI cannot hold the private archive or a desktop; manual checklist in `WINDOWS_SETUP.md`.
- Playwright in CI: needs the private data root.

### Scientific decisions

None. S6-S10 are engineering or owner's process decisions. Next milestone is scientific validation, not Phase 5 (S9).

### Blockers / risks

- Merge needs the owner's explicit approval; after merging, check that the trailers are on `main` and whether rahulmehta7104 appears under Contributors.
- Open research items unchanged: Phase 2 scientific acceptance, O19, O24, O25, O26, paused pilot.

### Next step

Owner's final review of PR #8 and merge decision (regular merge commit). Then the scientific-validation milestone in [HUMAN_VALIDATION_HANDOFF.md](HUMAN_VALIDATION_HANDOFF.md); nothing in it is started.

## 2026-12-12 · Phase 4.5 merged: engineering complete

The project owner approved Phase 4.5 engineering and explicitly authorised the merge.

- **Pre-merge checks:** PR #8 head `2d0119a6621006e88b8ee1253b8b722702f359b2`; all CI jobs successful (llm-smoke skipped, see below); mergeable, no conflicts; repository private.
- **Merge:** regular merge commit `5cda3dd31b0a26968baecc73f17434dc13191cbf` (parents `3b10c79` and `2d0119a`); no squash or rebase, no history rewritten. Its tree is identical to `2d0119a`, so all Phase 4.5 functionality is on `main`.
- **CI on `main` (`5cda3dd`):** core, full and frontend on Ubuntu and Windows, and `studio startup / windows-latest / PowerShell 5.1`: success. `llm-smoke` skipped: it is manual-only (`workflow_dispatch`) because it downloads the 1 GB engineering checkpoint; the real-model tests ran locally instead.
- **Attribution:** the seven closure commits `1a3d589` to `2d0119a` carry Rahul Mehta's `Co-authored-by` trailer and are reachable from `main`; the merge commit carries it too. `bd885cd`, `500a404`, `9d9153b`, `b927ae8` are unchanged. GitHub's Contributors list (`GET /repos/.../contributors`) shows `samarthjoshi01` and `claude` on 2026-12-12; it counts commit authors, not co-authors, so `rahulmehta7104` is not listed there. Co-authorship is visible on each commit. No commit was made to change this.
- **Demonstration tag:** `v0.4.5-demo` on `5cda3dd` could not be created from the Claude session (the session's GitHub proxy refuses tag pushes and the Git refs API). The owner creates it with `git tag -a v0.4.5-demo 5cda3dd31b0a26968baecc73f17434dc13191cbf -m "CQDP v0.4.5 demonstration checkpoint"` and `git push origin v0.4.5-demo`.
- **Preserved:** the 48 screenshots and the verified backup in the private project files (`CQDP/phase45/review/`, `CQDP/phase45/cqdp_phase45_data_20261212_closure.tar.gz`, SHA-256 `c393b8926a44e3a62615ad25ef7ed95b0a47a80d4ad0f5f0864a25278baf36f9`); the Windows guide and its manual laptop checklist (`docs/dashboard/WINDOWS_SETUP.md`).
- **Remaining Windows limitations:** restoring the real private archive, opening the browser, interactive Ctrl+C and live generation are not verified on Windows; they are in the manual checklist.

### Still pending (scientific acceptance is not complete)

Phase 2 human annotation; semantic preservation and manipulation validation; leakage adjudication and the quarantine decision; O19 reference-conflict adjudication; O25 semantic-agreement validation; O26 factuality evaluator approval; the remaining pilot generations (paused at 789/1,380); statistical power analysis; larger-model and GPU compute planning; the confirmatory protocol; Phases 5-9. Details: [HUMAN_VALIDATION_HANDOFF.md](HUMAN_VALIDATION_HANDOFF.md).

### Next step

University evaluation preparation on `v0.4.5-demo`: run the manual checklist in `WINDOWS_SETUP.md` once on the demonstration laptop. No inference, no larger models, no GPU and no Phase 5 until the owner authorises them.

## 2026-12-12 · Final demonstration and presentation refinement (pending owner review)

- **Date / phase:** 2026-12-12, presentation refinement of the merged Phase 4.5 Research Studio. No new research phase was started.
- **Goal and scope:** make the studio and the README understandable to a university evaluator: lead with what CQDP does, move identifiers and timestamps into provenance views, use readable names, and keep every metric, denominator, exclusion, uncertainty and limitation. Branch `polish/evaluation-presentation` from `main` `db43cb7`.
- **Not done, by instruction:** the pilot was not resumed, no model was downloaded, no annotation was started, Phases 5-9 were not started, and no Git history was rewritten.

### Changes

| Area | Change |
| --- | --- |
| Backend | `GET /api/research/capabilities` counts features, groups, proxies, embedding dimension, operators and decoding actions from the versioned configs (`status.py`, `routes/research.py`). Live answers now carry `provenance` (`fresh`, `cached`, `partly_cached`); **bug fix:** a cache hit was previously labelled "Live generation (new)" (`live.py`). The custom-question notice says "Exploratory transformation ... not human validated" (`analysis.py`). |
| Research status | Phase 4.5 shown as engineering complete with scientific acceptance pending; O19, O25 and O26 have readable labels (Reference ambiguity, Experimental semantic agreement, Factuality evaluator validation); "lightweight demonstration model" wording (`configs/studio/research_status_v1.yaml`). |
| Overview | Capabilities grid, six headline metrics, preliminary notice, "Start here" shortcuts, a five-step guided demonstration on real functionality, run IDs and verification times in a collapsed "Technical details and provenance" panel. |
| Playground | Readable strategy names, Model details expander, research models moved to Methodology, collapsed Effective configuration, Recorded / Freshly generated / Cached demonstration badges, original latency separated from retrieval time, a "Generate fresh" option. |
| Query Analyzer | Summary strip, all 38 features in compact groups with tooltips, operator names with intended meaning-preserving or meaning-altering role, diff kept, analysis record in an expander, `?q=` prefill. |
| Decoding Comparison | Question, transformation, strategy, responses, changed features and computational differences in that order; one notice with expandable detail; validation fields and job IDs moved out of the default view; no ranking. |
| Experiments | Performance, Computational analysis and Detailed analysis tabs; the reference-agreement rates (closer to correct, closer to incorrect, undetermined, excluded conflicts) are now shown with numerators and denominators; a strategy-name legend under each chart. |
| Methodology | Sections 1-8 (objective, architecture, interventions, features, decoding strategies, experimental methodology, validation scope and limitations, roadmap); roadmap grouped Completed / Next / Planned. |
| Global | About dialog (version 0.45.0, research preview, verification time, model); IDs moved into technical views in Run Explorer. |
| Docs | README rewritten for evaluators; the previous pipeline documentation moved unchanged in substance to `docs/PIPELINE.md`; new `docs/screenshots/` (custom questions and aggregates only); `DEMO_WALKTHROUGH.md` rewritten; `API.md` and `docs/dashboard/README.md` updated. |
| Tests | New backend tests for capabilities and roadmap; live provenance and fresh/cached labels; Vitest for Disclosure, Tabs, PilotBlock provenance and the roadmap; Playwright for experiment tabs, methodology order, about panel, cached-never-fresh, expanders, hidden identifiers and no horizontal overflow at 1280, 1366, tablet and mobile. Integrity tests unchanged. |

### Commands executed and actual outcomes

- `uv run pytest` (with `CQDP_DATA_ROOT`): 775 passed, coverage 92.30%.
- `ruff check .`: all passed. `ruff format --check .`: 229 files formatted. `mypy src`: no issues in 118 files.
- `npx vitest run`: 30 passed (9 files). `npm run typecheck`: clean. `npm run build`: success.
- `npx playwright test --trace off` against the running studio: 34 passed.
- `cqdp studio verify`: 77/77 checks passed; the pilot remains at 789/1,380 generations (paused, not resumed). No research artifact or checksum changed.
- Visual review: 10 views x 7 variants (desktop light and dark 1440, laptop 1366, small laptop 1280, tablet 834, mobile light and dark 390), 70 screenshots, no console errors and no axe findings. One horizontal overflow (48 px) on mobile in the original-versus-transformed view was found and fixed; re-captured at 0 px.
- Screenshot sets are kept outside Git in the private project files: before `CQDP/phase45/review/`, after `CQDP/presentation/after/`.

### Privacy audit

- PR descriptions #2-#9 contained private session links; with the owner's approval they were replaced by `https://claude.ai/code` (originals saved privately in `CQDP/privacy/`).
- Twelve existing commit messages still contain a session link. They were left unchanged because rewriting history is not allowed; the owner decides whether that matters while the repository is public.
- The new diff and docs contain no email addresses, local paths, credentials or session links. README screenshots show only custom questions and aggregate metrics, no benchmark question text or raw responses.

### Unresolved issues

- Scientific acceptance items are unchanged (see the Phase 4.5 entry above).
- Windows manual checklist still to be run on the demonstration laptop.

### Next step

Owner review of the presentation PR. Do not merge without explicit approval.

## 2026-12-12 · Final demonstration release and development freeze

- **Scope:** the owner approved PR #10 after independent review and authorised one
  correction and the merge. Development is frozen afterwards.
- **Correction (`d15deb1`):** answer cards (live and recorded) show *Token limit reached*
  and a short note when answer text exists but a generation stopped at `max_new_tokens`.
  The answered status, artifacts, metrics and decoding configurations are unchanged.
  Six Vitest regression tests with synthetic fixtures; the README original-versus-
  transformed screenshot was refreshed.
- **Checks on `d15deb1`:** Vitest 36 passed, typecheck and build clean, Playwright 34
  passed; GitHub CI: core, full and frontend on Ubuntu and Windows plus the Windows studio
  startup job succeeded, `llm-smoke` skipped (manual only).
- **Merge:** PR #10 merged with a regular merge commit
  `504adbc731b07f636842815f62d194fe4282b66c` (parents `db43cb7`, `d15deb1`). The four
  PR commits `586566f`, `59cfa17`, `bcc56e7`, `d15deb1` and the merge commit carry Rahul
  Mehta's co-author trailer and are reachable from `main`.
- **Tag:** `v0.4.5.1-demo` on `504adbc` could not be pushed from the session (proxy
  refuses tag pushes and the refs API); the owner creates it with the command in
  [RESUME_AFTER_EVALUATION.md](RESUME_AFTER_EVALUATION.md). `v0.4.5-demo` untouched.
- **Backup:** reused `cqdp_phase45_data_20261212_closure.tar.gz` (SHA-256
  `c393b8926a44e3a62615ad25ef7ed95b0a47a80d4ad0f5f0864a25278baf36f9`): research
  artifacts compared file by file are identical to the current data root.
- **Docs:** `DEMO_WALKTHROUGH.md` gains the truncation note and recorded/live
  troubleshooting; `WINDOWS_SETUP.md` checks out `v0.4.5.1-demo`; new
  `RESUME_AFTER_EVALUATION.md`.
- **Not done, by instruction:** no Phase 5, no pilot resumption, no model download, no
  GPU, no annotation, no new features.

### Next step

Development freeze until after the university evaluation and the owner's explicit
authorisation. Then resume from [RESUME_AFTER_EVALUATION.md](RESUME_AFTER_EVALUATION.md).
