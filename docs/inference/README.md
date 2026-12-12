# Phase 3 inference engine

Status: implemented on `phase-3-llm-inference-engine`, pending independent review.
Phase 3 is an engineering milestone. It produces raw generations and measurements;
it does **not** score correctness or hallucination, fit surrogates or select actions.

- Model and resource report: [models.md](models.md)
- Decoding specification: [decoding.md](decoding.md)
- Decision record: [ADR 0006](../decisions/0006-phase3-inference-engine.md)
- Phase 4.5 dashboard specification: [phase4_5_dashboard.md](../research/phase4_5_dashboard.md)

## Architecture

`src/cqdp/inference/` (PyTorch and Transformers are imported only by the real backend):

| Module | Responsibility |
| --- | --- |
| `config.py` | Strict models for pinned generative models, core and extended action spaces, the prompt template and experiments (`partition: train`, `query_source: original` are the only accepted values) |
| `models.py` | `fetch_model` (the only network access; refuses `download_approved: false`), `verify_model` (offline checksums, config facts, no `auto_map`), theoretical memory estimates |
| `prompting.py` | One user turn built from the question only; native chat template; prompt hashes; context check that refuses, never truncates |
| `decoding.py` | Complete explicit generation parameters per action; expected logits processors; an independent reference implementation of temperature, top-p and min-p |
| `backend.py` | The backend protocol (render, verify decoding, warm up, generate) |
| `transformers_backend.py` | Real backend: local verified files only, `trust_remote_code=False`, safetensors, eval mode, `requires_grad=False`, `torch.inference_mode()`, neutral checkpoint defaults, verified effective processors, prompt tokens removed from the answer |
| `mock_backend.py` | Deterministic test backend (`backend="mock"`, records `synthetic=True`); not reachable from the CLI |
| `consistency.py` | `normalized_exact_strict_majority_v1` aggregation for A09 and A10 |
| `measurement.py` | Resident memory (Linux `/proc`, Windows `GetProcessMemoryInfo`) and timers; unavailable values are `None` |
| `schemas.py` | Versioned records: `GenerationRequest` (cache identity), `GenerationRecord`, `ActionOutcome`, `FailureRecord` |
| `caching.py` | Content-addressed cache, one atomically written file per generation, verified on every read |
| `queries.py` | Original training questions through the verified Phase 1 loader; deterministic selection; no reference fields |
| `runner.py` | Plan, execute (cache hits skipped, failures recorded), resume, finalise an immutable run artifact, reproduce a subset stratified by decoding mode (greedy and sampled) |
| `validation.py`, `reporting.py` | Offline run checks; text-free engineering report |
| `engine.py` | `InferenceEngine`: CLI-independent single-question interface for `cqdp inference generate` and Phase 4.5 |
| `commands.py` | `cqdp models`, `cqdp decoding`, `cqdp inference` |

## Data layout (under `CQDP_DATA_ROOT`, never committed)

```
resources/llm/<repo>/<revision>/            verified checkpoint + resource_manifest.json
generations/cache/<backend>/<xx>/gen_*.json one generation per file (record + checksum)
runs/phase3/<experiment>/<run_id>/          finalised run: generations.jsonl, outcomes.jsonl,
                                            failures.jsonl, plan.jsonl, decoding_verification.json,
                                            manifest.json (content hash over the deterministic part)
runs/phase3/<experiment>/<run_id>.partial/  state while running: plan.json, failures.jsonl,
                                            sessions.jsonl, verification.json
runs/phase3/<experiment>/reproducibility/   re-execution comparisons
manifests/phase3/<experiment>/<run_id>/p3r_*/ text-free run report (JSON and Markdown)
```

Generated responses are research data and are not committed; only text-free reports are.

## Commands

```
cqdp models list | fetch | validate [--load] | estimate
cqdp decoding list | validate [--model-spec ...]
cqdp inference status | run | resume | validate | report | reproduce   --experiment <yaml>
cqdp inference generate --question "..." --action A06     # ad hoc; not stored, not evaluated
```

`run` stops early with `--max-executions N` (controlled partial run, exit 1 "partial");
`resume` continues; Ctrl+C exits 130 with the state saved; `--retry-failed` retries
recorded failures; finalisation refuses while any planned draw is missing or failed,
unless `--allow-failures`. Re-running a finalised experiment reports `complete (unchanged)`
and executes nothing.

## Run identity, cache and resumption

- **Generation ID / cache key**: SHA-256 of the `GenerationRequest` (model repo, revision,
  tokenizer revision, pinned-file hash, `config.json` hash, chat-template hash, backend,
  device, dtype, quantisation, library versions, template ID/version/hash, rendered-prompt
  hash, input tokens, action ID/version, complete decoding parameters, seed, replicate and
  sample indices, context limit, batch size). No timestamps.
- **Run ID**: hash of the experiment configuration, action space, prompt template, model
  identity, selected queries, dataset checksums and the ordered list of cache keys.
- A cache hit costs no inference and its latency is not counted; the stored measurement
  is the one taken when the draw was executed. Every session's executed count, cache hits,
  failures, model-load and warm-up time are logged in `sessions.jsonl` and copied to the
  run manifest's volatile section.
- Corrupted entries (checksum), entries stored under the wrong key and unreadable files
  are detected and never used. Existing entries are never overwritten.

## Interfaces for the Phase 4.5 dashboard (not built in Phase 3)

| Dashboard need | Phase 3 interface |
| --- | --- |
| User question, model and action choice, parameters, responses, tokens, latency, agreement | `InferenceEngine(backend, space, template, global_seed=...).answer(question, action_id)` returns `ActionAnswer.as_dict()`: every sample's text, seed, tokens, termination, latency, the aggregation and the full cost. The `note` says the answer is not evaluated and that automatic CQDP selection arrives in Phase 7. |
| Action list and settings | `InferenceEngine.actions()`, `cqdp decoding list` (explicit parameters and expected processors) |
| Decoding comparison | Call `answer` per action; or read `outcomes.jsonl` and `generations.jsonl` of a run |
| Benchmark results | Phase 4 evaluation outputs joined on `generation_id` / `query_id` (not produced in Phase 3) |
| Linguistic analysis, interventions | Phase 2 feature registry and the governed loader `cqdp.phase2.usable` (roles, quarantine, validation states) |
| Transparency | Run manifest (model revisions, configs, dataset checksums, sessions), `decoding_verification.json`, the text-free report |

Arbitrary user questions get no correctness label; the engine has no evaluation path.

## Mock versus real

The mock backend exists only for offline tests. Its identity says `backend="mock"`,
its records carry `synthetic=True`, they are cached under `cache/mock/`, and
`inference validate` fails a run whose records disagree with the run's synthetic flag.
The CLI cannot select it.
