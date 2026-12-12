# Research Studio API

Base URL `http://127.0.0.1:8000`. Interactive documentation (OpenAPI) at `/api/docs`,
schema at `/api/openapi.json`. All responses are JSON unless noted. Version `0.45.0`.

## Errors

Every error has one shape:

```json
{"error": {"code": "invalid_input", "message": "…", "hint": "…", "detail": {}}}
```

| Status | Code | When |
| --- | --- | --- |
| 403 | `forbidden_scope` | an item outside the training partition was requested |
| 404 | `not_found` | unknown run, record, evaluation, job, or any unknown `/api/*` path |
| 422 | `invalid_input` | schema or limit violation; `detail` lists the fields, or `{"generations": N, "requires_confirmation": true}` when a request needs confirmation |
| 429 | `busy` | four inference jobs are already queued or running |
| 503 | `unavailable` / `artifact_integrity` | artifacts missing or failing verification, live inference disabled, or model not installed |

## Endpoints

### System and research state

| Method and path | Returns |
| --- | --- |
| `GET /api/health` | product, version, recorded availability (runs, evaluations, default evaluation), live model state, active jobs, last verification |
| `GET /api/models` | registered models with pinned revisions, installed and selectable flags (only Qwen2.5-0.5B-Instruct is selectable; 7B models are "not authorised"), live model state |
| `GET /api/decoding/actions` | approved actions A01-A10 with parameters, family and stochasticity; aggregation variants A09-SA1 and A10-SA1 (experimental) |
| `GET /api/research/capabilities` | implemented capabilities counted from the versioned configs and registry: features (count, categories, heuristic proxies, per category), embedding dimension, interventions (preserving, altering, roles), decoding actions (single, multi-sample, sample sizes) and experimental aggregation variants |
| `GET /api/research/status` | roadmap and statements, artifact-backed facts (evaluated questions, units, multi-sample coverage, paired-interval counts, unavailable constructs, rubric, provenance, limitations), pilot progress, verification snapshot |
| `GET /api/datasets/summary` | dataset, build and split identity and hashes, partition sizes, accessible partitions (`train` only) |
| `GET /api/questions` | training questions; `search`, `recorded_only`, `page`, `page_size` (≤ 100) |

### Query analysis and interventions

| Method and path | Body or parameters | Returns |
| --- | --- | --- |
| `POST /api/query/analyze` | `{"question": str (1-500 chars), "include_embedding": bool}` | 38 features in 10 groups (value, units, explanation, missing reason, proxy flag), tokens with cues, entities, embedding information (encoder, revision, dimension, norm) and a notice that no risk model exists before Phase 6 |
| `GET /api/interventions/operators` | | operators ORIGINAL, MP01-MP04, MA01-MA02 with role, meaning (control, meaning-preserving, meaning-altering), eligibility and limitations; number of quarantined variants |
| `POST /api/query/intervene` | `{"operator_id", "item_id"}` (recorded) or `{"operator_id", "question"}` (ad hoc), exactly one | original and transformed text, word diff, automated checks, manipulation check, leakage finding, validation and human status, analyses it may be used in, quarantine (text withheld), changed features; inapplicable operators return reasons and no text |

### Live inference and jobs

| Method and path | Body | Notes |
| --- | --- | --- |
| `GET /api/inference/status` | | model state and enforced limits (`max_question_chars`, `max_new_tokens`, `confirm_generations_above`, `max_generations_per_job`) |
| `POST /api/inference/generate` → 202 | `{"question", "action_id": "A01"…"A10" or null, "custom": {strategy, temperature, top_p, min_p, samples ≤ 5} or null, "seed", "replicate" (0-9), "max_new_tokens" (8-256), "use_cache", "confirm_expensive"}` | one action with all of its samples; custom configurations are validated by the action schema and labelled custom. Each answer carries `cache_status` (`all_new`, `all_hits`, `mixed`), `provenance` (`fresh`, `cached`, `partly_cached`) and a `label` that never calls a demo-cache hit a new generation; a hit keeps its originally measured `generation_s` and `originally_generated_at`, and `use_cache: false` forces fresh generation |
| `POST /api/inference/compare` → 202 | `{"question", "action_ids": [2-4 unique], "seed", "replicate", "max_new_tokens", "use_cache", "confirm_expensive"}` | |
| `GET /api/jobs` | | this server session's jobs, newest first, without results |
| `GET /api/jobs/{job_id}` | | state, stage, progress (`completed_generations` / `total_generations`, cache hits included), queue position, result or error |
| `POST /api/jobs/{job_id}/cancel` | | queued jobs stop at once; running jobs at the next generation boundary; partial outputs are discarded; cancelling a finished job returns it unchanged |

A completed job's result holds, per action: answer or abstention, aggregation, cost
(tokens, generation and total seconds), every generation (seed, text, tokens, termination,
latency, cache hit or miss), effective decoding parameters, root seed and namespace,
model identity, cache status, the evaluation status of a user question (every
reference-dependent construct unavailable, with the reason) and, for multi-sample actions,
the experimental semantic agreement (O25).

Identical active requests are de-duplicated (`"deduplicated": true`). More than 16
generations per job are rejected.

### Recorded runs and evaluations

| Method and path | Parameters | Returns |
| --- | --- | --- |
| `GET /api/runs` | | finalised runs (synthetic runs only in developer mode) with counts and model |
| `GET /api/runs/{run_id}` | | identity, content hash, unique questions, generations and completion statuses per action, evaluations, regenerated flag |
| `GET /api/runs/{run_id}/records` | `search` (≤ 200 chars), `action`, `status`, `replicate`, `sort` (`query_id`, `action_id`, `seed`, `generated_tokens`, `generation_s`), `order`, `page`, `page_size` (≤ 200) | generation records |
| `GET /api/runs/{run_id}/records/{generation_id}` | | question (training only), response, effective request and decoding, model and tokenizer, measurement and resources, cache, source artifact, evaluation labels |
| `GET /api/runs/{run_id}/export` | `format=csv|json` plus the record filters | attachment with a private-use notice |
| `GET /api/experiments/summary` | | evaluations with model, counts and units |
| `GET /api/experiments/metrics` | `evaluation_id`, `family` | per action key: metrics with numerator, denominator, 95% cluster-bootstrap interval and status; unavailable constructs; cost; paired differences against A01; O25 analysis with threshold sensitivity; limitations; provenance; units |
| `GET /api/experiments/{evaluation_id}/questions` | | questions of an evaluation |
| `GET /api/experiments/{evaluation_id}/outcomes` | `query_id`, `actions` (comma list), `replicate` | recorded outcomes with samples, agreement matrices and labels |
