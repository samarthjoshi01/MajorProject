"""Planning, execution, resumption and finalisation of generation runs.

A run is fully determined by its plan: the experiment configuration, the model
identity, the selected queries and, for every planned draw, its
:class:`GenerationRequest`. The run ID is derived from that plan.

Execution walks the plan in a fixed order. A draw whose request is already in
the cache is a *cache hit* (no inference, no latency counted). Otherwise the
backend generates it and the record is written to the cache atomically before
the next draw starts, so an interruption loses at most the draw in progress.
Failed draws are recorded in the run's state and are retried only on explicit
request. Finalisation publishes an immutable run artifact once every planned
draw has a record (or, if explicitly allowed, a recorded failure).
"""

from __future__ import annotations

import json
import platform
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cqdp.data.artifacts import (
    ArtifactError,
    git_state,
    jsonl_bytes,
    load_manifest,
    read_jsonl,
    utc_now,
    write_artifact,
    write_bytes_atomic,
)
from cqdp.hashing import canonical_json, hash_json
from cqdp.ids import stable_id
from cqdp.inference import consistency
from cqdp.inference.backend import Backend, GenerationFailure
from cqdp.inference.caching import GenerationCache
from cqdp.inference.config import (
    ActionSpace,
    ConsistencyAction,
    ExperimentConfig,
    PromptTemplate,
    SingleAction,
    experiment_hash,
)
from cqdp.inference.decoding import explicit_parameters
from cqdp.inference.measurement import process_memory
from cqdp.inference.prompting import (
    ContextOverflowError,
    RenderedPrompt,
    build_messages,
    check_context,
    template_sha256,
)
from cqdp.inference.queries import QueryInput, selection_hash
from cqdp.inference.schemas import (
    ActionCost,
    ActionOutcome,
    FailureRecord,
    GenerationRecord,
    GenerationRequest,
    Measurement,
    PromptIdentity,
    QueryLineage,
)
from cqdp.seeding import derive_seed

RUN_KIND = "generation_run"
RUN_SCHEME = "cqdp-generation-run-v1"
STATE_SUFFIX = ".partial"


class RunStateError(ArtifactError):
    """The run's saved state does not match its plan, or a run is not resumable."""


@dataclass(frozen=True)
class PlannedDraw:
    query: QueryInput
    prompt: RenderedPrompt
    request: GenerationRequest
    action_id: str
    replicate_index: int
    sample_index: int


@dataclass(frozen=True)
class PlannedAction:
    query_id: str
    action_id: str
    action_version: int
    space: str
    replicate_index: int
    generation_ids: tuple[str, ...]
    aggregation: str


@dataclass
class RunPlan:
    experiment: ExperimentConfig
    run_id: str
    draws: list[PlannedDraw]
    actions: list[PlannedAction]
    queries: list[QueryInput]
    deterministic: dict[str, Any]

    def summary(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "queries": len(self.queries),
            "actions": len(self.actions),
            "planned_generations": len(self.draws),
        }


@dataclass
class ExecutionSummary:
    executed: int = 0
    cache_hits: int = 0
    failed: int = 0
    skipped_failed: int = 0
    remaining: int = 0
    interrupted: bool = False
    generation_s: float = 0.0
    output_tokens: int = 0
    model_load_s: float | None = None
    warmup_s: float | None = None
    events: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {k: v for k, v in self.__dict__.items() if k != "events"}


# --- planning -----------------------------------------------------------------------


def draw_seed(
    global_seed: int,
    namespace: str,
    model_key: str,
    query_id: str,
    action_id: str,
    action_version: int,
    replicate: int,
    sample: int,
) -> int:
    """Seed of one draw: independent across queries, actions, replicates and samples."""
    return derive_seed(
        global_seed, namespace, model_key, query_id, action_id, action_version, replicate, sample
    )


def _requests_for(
    backend: Backend,
    template: PromptTemplate,
    prompt: RenderedPrompt,
    space: ActionSpace,
    action_id: str,
    query: QueryInput,
    replicate: int,
    *,
    global_seed: int,
    namespace: str,
    max_new_tokens: int,
    context_limit: int,
) -> list[GenerationRequest]:
    action = space[action_id]
    base = space.base_of(action_id)
    params = explicit_parameters(base, max_new_tokens)
    identity = backend.identity
    prompt_identity = PromptIdentity(
        template_id=template.template_id,
        template_version=template.version,
        template_sha256=template_sha256(template),
        chat_template_sha256=prompt.chat_template_sha256,
        rendered_prompt_sha256=prompt.sha256,
        input_tokens=prompt.input_tokens,
    )
    model_key = f"{identity.repo_id}@{identity.revision}"
    out = []
    for sample in range(action.samples):
        seed = draw_seed(
            global_seed,
            namespace,
            model_key,
            query.query_id,
            action.action_id,
            action.version,
            replicate,
            sample,
        )
        out.append(
            GenerationRequest(
                model=identity,
                prompt=prompt_identity,
                action_id=action.action_id,
                action_version=action.version,
                base_action_id=base.action_id,
                decoding=params,
                seed=seed,
                replicate_index=replicate,
                sample_index=sample,
                context_limit=context_limit,
                batch_size=1,
            )
        )
    return out


def replicates_for(
    action: SingleAction | ConsistencyAction, experiment: ExperimentConfig, space: ActionSpace
) -> int:
    base = space.base_of(action.action_id)
    return (
        experiment.replicates.stochastic if base.stochastic else experiment.replicates.deterministic
    )


def plan_run(
    experiment: ExperimentConfig,
    queries: Sequence[QueryInput],
    space: ActionSpace,
    template: PromptTemplate,
    backend: Backend,
    *,
    global_seed: int,
    source_checksums: dict[str, str] | None = None,
) -> RunPlan:
    """Render every prompt and derive every request; no model weights are needed."""
    if not queries:
        raise ValueError("no queries to plan")
    missing = [a for a in experiment.actions if a not in space]
    if missing:
        raise ValueError(f"unknown actions {missing}")
    execution = experiment.execution
    draws: list[PlannedDraw] = []
    actions: list[PlannedAction] = []
    for query in queries:
        prompt = backend.render(build_messages(template, query.question))
        for action_id in experiment.actions:
            action = space[action_id]
            for replicate in range(replicates_for(action, experiment, space)):
                requests = _requests_for(
                    backend,
                    template,
                    prompt,
                    space,
                    action_id,
                    query,
                    replicate,
                    global_seed=global_seed,
                    namespace=experiment.seed_namespace,
                    max_new_tokens=execution.max_new_tokens,
                    context_limit=execution.context_limit,
                )
                for request in requests:
                    draws.append(
                        PlannedDraw(
                            query, prompt, request, action_id, replicate, request.sample_index
                        )
                    )
                actions.append(
                    PlannedAction(
                        query.query_id,
                        action_id,
                        action.version,
                        space.space_of(action_id),
                        replicate,
                        tuple(r.generation_id for r in requests),
                        "single" if isinstance(action, SingleAction) else consistency.METHOD,
                    )
                )
    ids = [d.request.generation_id for d in draws]
    if len(ids) != len(set(ids)):
        raise RunStateError("two planned draws have the same generation ID")
    deterministic = {
        "scheme": RUN_SCHEME,
        "experiment_id": experiment.experiment_id,
        "experiment_hash": experiment_hash(experiment),
        "experiment": experiment.model_dump(mode="json"),
        "action_space": space.as_json(),
        "prompt_template": template.model_dump(mode="json"),
        "model": backend.identity.model_dump(mode="json"),
        "synthetic": backend.synthetic,
        "global_seed": global_seed,
        "queries": {
            "count": len(queries),
            "selection_sha256": selection_hash(queries),
            "query_ids": [q.query_id for q in queries],
            "partitions": sorted({str(q.partition) for q in queries}),
        },
        "source_checksums": source_checksums or {},
        "plan_sha256": hash_json([d.request.cache_key for d in draws]),
    }
    run_id = stable_id("run", hash_json(deterministic))
    return RunPlan(experiment, run_id, draws, actions, list(queries), deterministic)


# --- state --------------------------------------------------------------------------


def run_dir_for(runs_root: Path, plan: RunPlan) -> Path:
    return runs_root / plan.experiment.experiment_id / plan.run_id


def state_dir_for(run_dir: Path) -> Path:
    return run_dir.with_name(run_dir.name + STATE_SUFFIX)


def _load_state(state_dir: Path, plan: RunPlan) -> tuple[dict[str, FailureRecord], dict[str, Any]]:
    plan_file = state_dir / "plan.json"
    if plan_file.is_file():
        saved = json.loads(plan_file.read_bytes())
        if saved.get("plan_sha256") != plan.deterministic["plan_sha256"]:
            raise RunStateError(f"{state_dir}: saved state belongs to a different plan")
    else:
        write_bytes_atomic(
            plan_file,
            canonical_json(
                {"run_id": plan.run_id, "plan_sha256": plan.deterministic["plan_sha256"]}
            ).encode(),
        )
    failures = {}
    if (state_dir / "failures.jsonl").is_file():
        for row in read_jsonl(state_dir / "failures.jsonl"):
            failure = FailureRecord.model_validate(row)
            failures[failure.generation_id] = failure
    verification = {}
    if (state_dir / "verification.json").is_file():
        verification = json.loads((state_dir / "verification.json").read_bytes())
    return failures, verification


def _save_failures(state_dir: Path, failures: dict[str, FailureRecord]) -> None:
    rows = [f.model_dump(mode="json") for _, f in sorted(failures.items())]
    write_bytes_atomic(state_dir / "failures.jsonl", jsonl_bytes(rows))


def _append_session(state_dir: Path, summary: ExecutionSummary) -> None:
    path = state_dir / "sessions.jsonl"
    rows = read_jsonl(path) if path.is_file() else []
    rows.append({"ended_at": utc_now(), **summary.as_dict()})
    write_bytes_atomic(path, jsonl_bytes(rows))


# --- execution ----------------------------------------------------------------------


def _record(
    draw: PlannedDraw, backend: Backend, raw: Any, warm: bool, synthetic: bool
) -> GenerationRecord:
    rss, peak = process_memory()
    text = raw.text
    if raw.termination == "max_new_tokens":
        status = "incomplete_max_tokens"
    elif not text.strip():
        status = "empty"
    else:
        status = "completed"
    rate = raw.generated_tokens / raw.generation_s if raw.generation_s > 0 else None
    return GenerationRecord(
        generation_id=draw.request.generation_id,
        cache_key=draw.request.cache_key,
        synthetic=synthetic,
        request=draw.request,
        query=QueryLineage.model_validate(draw.query.lineage()),
        response_text=text,
        generated_tokens=raw.generated_tokens,
        termination=raw.termination,
        completion_status=status,
        measurement=Measurement(
            prompt_render_s=draw.prompt.render_s,
            tokenization_s=draw.prompt.tokenize_s,
            generation_s=raw.generation_s,
            output_tokens_per_s=rate,
            rss_bytes_after=rss,
            peak_rss_bytes=peak,
            gpu_peak_allocated_bytes=raw.gpu_peak_allocated_bytes,
            warm=warm,
            executed_at=utc_now(),
        ),
    )


def execute_plan(
    plan: RunPlan,
    backend: Backend,
    cache: GenerationCache,
    state_dir: Path,
    *,
    max_executions: int | None = None,
    retry_failed: bool = False,
    progress: Callable[[str], None] | None = None,
) -> ExecutionSummary:
    """Execute every draw that is neither cached nor (unless retried) recorded as failed."""
    state_dir.mkdir(parents=True, exist_ok=True)
    failures, verification = _load_state(state_dir, plan)
    if retry_failed and failures:
        failures = {}
        _save_failures(state_dir, failures)
    summary = ExecutionSummary()
    warmed = False
    warmups = plan.experiment.execution.warmup_generations
    try:
        for index, draw in enumerate(plan.draws):
            request = draw.request
            if cache.get(request) is not None:
                summary.cache_hits += 1
                continue
            if request.generation_id in failures:
                summary.skipped_failed += 1
                continue
            if max_executions is not None and summary.executed >= max_executions:
                summary.remaining = sum(
                    1
                    for d in plan.draws[index:]
                    if cache.get(d.request) is None and d.request.generation_id not in failures
                )
                break
            params = dict(request.decoding)
            try:
                check_context(
                    draw.prompt.input_tokens, request.max_new_tokens, request.context_limit
                )
                base = request.base_action_id
                if base not in verification:
                    verification[base] = backend.verify_decoding(params, draw.prompt.input_tokens)
                    write_bytes_atomic(
                        state_dir / "verification.json", canonical_json(verification).encode()
                    )
                if not warmed and warmups:
                    summary.warmup_s = sum(
                        backend.warm_up(draw.prompt, params) for _ in range(warmups)
                    )
                    summary.model_load_s = backend.load_s
                warmed = True
                raw = backend.generate(draw.prompt, params, request.seed)
            except ContextOverflowError:
                failures[request.generation_id] = _failure(
                    draw, "context_overflow", "ContextOverflowError"
                )
                _save_failures(state_dir, failures)
                summary.failed += 1
                continue
            except GenerationFailure as exc:
                failures[request.generation_id] = _failure(draw, exc.category, type(exc).__name__)
                _save_failures(state_dir, failures)
                summary.failed += 1
                continue
            record = _record(
                draw,
                backend,
                raw,
                warm=warmups > 0 or summary.executed > 0,
                synthetic=backend.synthetic,
            )
            cache.put(record)
            summary.executed += 1
            summary.generation_s += raw.generation_s
            summary.output_tokens += raw.generated_tokens
            if progress is not None and summary.executed % 25 == 0:
                progress(f"executed {summary.executed}, cache hits {summary.cache_hits}")
    except KeyboardInterrupt:
        summary.interrupted = True
        summary.remaining = sum(
            1
            for d in plan.draws
            if cache.get(d.request) is None and d.request.generation_id not in failures
        )
        if summary.model_load_s is None:
            summary.model_load_s = backend.load_s
        _append_session(state_dir, summary)
        raise
    if summary.model_load_s is None:
        summary.model_load_s = backend.load_s
    _append_session(state_dir, summary)
    return summary


def _failure(draw: PlannedDraw, category: str, error_type: str) -> FailureRecord:
    return FailureRecord(
        generation_id=draw.request.generation_id,
        cache_key=draw.request.cache_key,
        query_id=draw.query.query_id,
        action_id=draw.action_id,
        replicate_index=draw.replicate_index,
        sample_index=draw.sample_index,
        error_category=category,
        error_type=error_type,
        attempted_at=utc_now(),
    )


# --- finalisation -------------------------------------------------------------------


def outcomes_for(plan: RunPlan, records: dict[str, GenerationRecord]) -> list[ActionOutcome]:
    outcomes = []
    for action in plan.actions:
        members = [records.get(g) for g in action.generation_ids]
        if action.aggregation == "single":
            result = consistency.single(members[0].generation_id if members[0] else None)
        else:
            result = consistency.aggregate(
                [m.generation_id if m else None for m in members],
                [m.response_text if m else None for m in members],
                [m.completion_status if m else None for m in members],
                len(action.generation_ids),
            )
        present = [m for m in members if m is not None]
        cost = None
        if len(present) == len(members):
            generation_s = sum(m.measurement.generation_s for m in present)
            cost = ActionCost(
                generations=len(present),
                input_tokens=sum(m.request.prompt.input_tokens for m in present),
                output_tokens=sum(m.generated_tokens for m in present),
                generation_s=generation_s,
                aggregation_s=result.aggregation_s,
                total_s=generation_s + result.aggregation_s,
                execution_mode="sequential_batch_1",
            )
        outcomes.append(
            ActionOutcome(
                outcome_id=stable_id("aout", plan.run_id, *action.generation_ids),
                query_id=action.query_id,
                action_id=action.action_id,
                action_version=action.action_version,
                space=action.space,
                replicate_index=action.replicate_index,
                generation_ids=list(action.generation_ids),
                aggregation=result,
                deployment_cost=cost,
            )
        )
    return outcomes


def run_status(plan: RunPlan, cache: GenerationCache, state_dir: Path) -> dict[str, int]:
    failures, _ = _load_state(state_dir, plan) if state_dir.is_dir() else ({}, {})
    done = sum(1 for d in plan.draws if cache.get(d.request) is not None)
    failed = sum(
        1
        for d in plan.draws
        if d.request.generation_id in failures and cache.get(d.request) is None
    )
    return {
        "planned": len(plan.draws),
        "completed": done,
        "failed": failed,
        "missing": len(plan.draws) - done - failed,
    }


def finalize_run(
    plan: RunPlan,
    cache: GenerationCache,
    run_dir: Path,
    project_root: Path,
    *,
    allow_failures: bool = False,
) -> tuple[dict[str, Any], str]:
    """Publish the immutable run artifact; refuses while any draw is missing."""
    if run_dir.exists():
        return load_manifest(run_dir, RUN_KIND), "unchanged"
    state_dir = state_dir_for(run_dir)
    state_dir.mkdir(parents=True, exist_ok=True)
    failures, verification = _load_state(state_dir, plan)
    records: dict[str, GenerationRecord] = {}
    missing = 0
    for draw in plan.draws:
        record = cache.get(draw.request)
        if record is not None:
            records[record.generation_id] = record
        elif draw.request.generation_id not in failures:
            missing += 1
    open_failures = {k: v for k, v in failures.items() if k not in records}
    if missing:
        raise RunStateError(f"{missing} planned generations are missing; resume the run first")
    if open_failures and not allow_failures:
        raise RunStateError(
            f"{len(open_failures)} generations failed; retry them (--retry-failed) or "
            "finalise with failures explicitly"
        )
    outcomes = outcomes_for(plan, records)
    ordered = [
        records[d.request.generation_id] for d in plan.draws if d.request.generation_id in records
    ]
    sessions = (
        read_jsonl(state_dir / "sessions.jsonl") if (state_dir / "sessions.jsonl").is_file() else []
    )
    files = {
        "generations.jsonl": jsonl_bytes(r.model_dump(mode="json") for r in ordered),
        "outcomes.jsonl": jsonl_bytes(o.model_dump(mode="json") for o in outcomes),
        "failures.jsonl": jsonl_bytes(
            f.model_dump(mode="json") for _, f in sorted(open_failures.items())
        ),
        "plan.jsonl": jsonl_bytes(
            {
                "generation_id": d.request.generation_id,
                "cache_key": d.request.cache_key,
                "query_id": d.query.query_id,
                "action_id": d.action_id,
                "replicate_index": d.replicate_index,
                "sample_index": d.sample_index,
                "seed": d.request.seed,
            }
            for d in plan.draws
        ),
        "decoding_verification.json": canonical_json(verification).encode() + b"\n",
    }
    deterministic = {
        **plan.deterministic,
        "counts": {
            "planned_generations": len(plan.draws),
            "records": len(ordered),
            "failures": len(open_failures),
            "action_outcomes": len(outcomes),
        },
        "status": "complete" if not open_failures else "complete_with_failures",
    }
    volatile = {
        "finalized_at": utc_now(),
        "git": git_state(project_root),
        "python": platform.python_version(),
        "platform": platform.system(),
        "machine": platform.machine(),
        "sessions": sessions,
    }
    return write_artifact(run_dir, RUN_KIND, plan.run_id, files, deterministic, volatile)


def load_run(
    run_dir: Path,
) -> tuple[dict[str, Any], list[GenerationRecord], list[ActionOutcome], list[FailureRecord]]:
    manifest = load_manifest(run_dir, RUN_KIND)
    records = [
        GenerationRecord.model_validate(r) for r in read_jsonl(run_dir / "generations.jsonl")
    ]
    outcomes = [ActionOutcome.model_validate(r) for r in read_jsonl(run_dir / "outcomes.jsonl")]
    failures = [FailureRecord.model_validate(r) for r in read_jsonl(run_dir / "failures.jsonl")]
    return manifest, records, outcomes, failures


# --- reproducibility ----------------------------------------------------------------


def _reproducibility_subset(
    records: Sequence[GenerationRecord], count: int
) -> list[GenerationRecord]:
    ordered = sorted(records, key=lambda r: r.generation_id)
    greedy = [r for r in ordered if not r.request.decoding["do_sample"]]
    sampled = [r for r in ordered if r.request.decoding["do_sample"]]
    n_greedy = min(len(greedy), (count + 1) // 2)
    n_sampled = min(len(sampled), count - n_greedy)
    n_greedy = min(len(greedy), count - n_sampled)
    chosen = greedy[:n_greedy] + sampled[:n_sampled]
    return sorted(chosen, key=lambda r: r.generation_id)


def reproduce(
    plan: RunPlan, records: Sequence[GenerationRecord], backend: Backend, count: int
) -> dict[str, Any]:
    """Re-execute ``count`` stored generations (bypassing the cache) and compare outputs.

    The subset is stratified by decoding mode so that greedy and sampled draws
    are both checked: up to half of ``count`` (rounded up) greedy records, the
    rest sampled, each stratum taken in generation-ID order and the remainder
    filled from the other stratum when one is short. The choice is
    deterministic and independent of the outputs. Nothing is written to the
    cache.
    """
    draws = {d.request.generation_id: d for d in plan.draws}
    chosen = _reproducibility_subset(records, count)
    rows = []
    for record in chosen:
        draw = draws[record.generation_id]
        raw = backend.generate(draw.prompt, dict(record.request.decoding), record.request.seed)
        rows.append(
            {
                "generation_id": record.generation_id,
                "action_id": record.request.action_id,
                "do_sample": bool(record.request.decoding["do_sample"]),
                "identical_text": raw.text == record.response_text,
                "identical_token_count": raw.generated_tokens == record.generated_tokens,
                "original_s": record.measurement.generation_s,
                "repeat_s": raw.generation_s,
            }
        )

    def share(subset: list[dict[str, Any]]) -> dict[str, int]:
        return {
            "checked": len(subset),
            "identical_text": sum(r["identical_text"] for r in subset),
            "identical_token_count": sum(r["identical_token_count"] for r in subset),
        }

    return {
        "run_id": plan.run_id,
        "method": f"re-execute {len(chosen)} records stratified by decoding mode "
        "(up to half greedy, rest sampled; generation-ID order; cache bypassed)",
        "all": share(rows),
        "greedy": share([r for r in rows if not r["do_sample"]]),
        "sampled": share([r for r in rows if r["do_sample"]]),
        "rows": rows,
    }
