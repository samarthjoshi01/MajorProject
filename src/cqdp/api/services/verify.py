"""``cqdp studio verify``: run the existing validators and record a text-free snapshot.

Groups (each calls the validator the corresponding CLI command uses):

1. dataset: every Phase 1 check (``cqdp data validate``);
2. resources: spaCy model and MiniLM encoder files (``cqdp resources validate``);
3. runs: every finalised non-synthetic run (``cqdp inference validate``);
4. cache: every generation-cache entry (checksum, identity);
5. evaluations: every evaluation against its run (``cqdp evaluation validate``);
6. pilot: progress of the paused pilot from its plan and the cache
   (``cqdp inference status``); never resumed.

No inference is executed. The pilot plan renders prompts with the pinned
tokenizer, so it needs the inference extra and the local model files; when they
are missing the pilot is reported as unavailable instead of guessed.
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
from typing import Any

from cqdp.api.services.status import (
    PILOT_EXPERIMENT,
    cache_entry_count,
    checks_payload,
    now_utc,
    read_snapshot,
    write_snapshot,
)
from cqdp.data.leakage import Check


def _group(name: str, checks: list[Check], detail: str = "") -> dict[str, Any]:
    return {"name": name, "detail": detail, **checks_payload(checks)}


def _guard(name: str, fn: Any) -> dict[str, Any]:
    try:
        result: dict[str, Any] = fn()
        return result
    except Exception as exc:
        return _group(name, [Check(name, False, f"{type(exc).__name__}: {exc}")])


def dataset_group(root: Path) -> dict[str, Any]:
    from cqdp.data.commands import (
        DEFAULT_DATA_CONFIG,
        DEFAULT_PROJECT_CONFIG,
        DEFAULT_SPLIT_CONFIG,
        _all_checks,
        _Context,
    )

    args = argparse.Namespace(
        project_config=root / DEFAULT_PROJECT_CONFIG,
        config=root / DEFAULT_DATA_CONFIG,
        split_config=root / DEFAULT_SPLIT_CONFIG,
    )
    checks, _ = _all_checks(_Context(args))
    return _group("dataset", checks, "Phase 1 build, split and leakage checks")


def resources_group(root: Path, data_root: Path) -> dict[str, Any]:
    from cqdp.phase2.context import installed_version
    from cqdp.resources.config import DEFAULT_RESOURCES_CONFIG, load_resources_config
    from cqdp.resources.store import validate_resources

    resources = load_resources_config(root / DEFAULT_RESOURCES_CONFIG)
    versions = {p: installed_version(p) for p in ("spacy", "sentence-transformers", "torch")}
    return _group(
        "resources", validate_resources(resources, data_root, versions), "spaCy model, MiniLM"
    )


def runs_group(ctx: Any) -> dict[str, Any]:
    from cqdp.evaluation.api import list_runs
    from cqdp.evaluation.pipeline import find_run
    from cqdp.inference.config import load_action_space
    from cqdp.inference.validation import validate_run

    space = load_action_space(
        ctx.project_root / "configs/decoding/core_v1.yaml",
        ctx.project_root / "configs/decoding/extended_v1.yaml",
    )
    checks: list[Check] = []
    runs = [r for r in list_runs(ctx.data_root) if not r["synthetic"]]
    for run in runs:
        for check in validate_run(
            find_run(ctx.data_root, run["run_id"]),
            training_item_ids=ctx.training_item_ids,
            space=space,
        ):
            checks.append(Check(f"{run['run_id']}:{check.name}", check.passed, check.detail))
    return _group("runs", checks, f"{len(runs)} finalised runs")


def cache_group(data_root: Path) -> dict[str, Any]:
    from cqdp.inference.caching import GenerationCache

    valid, problems = GenerationCache(data_root / "generations" / "cache").scan()
    check = Check(
        "cache_entries_intact", not problems, f"{valid} entries; {len(problems)} problems"
    )
    return _group("cache", [check], "content-addressed generation cache")


def evaluations_group(ctx: Any) -> dict[str, Any]:
    from cqdp.evaluation.api import list_evaluations
    from cqdp.evaluation.pipeline import find_evaluation, find_run
    from cqdp.evaluation.validation import validate_evaluation

    checks: list[Check] = []
    rows = [e for e in list_evaluations(ctx.data_root) if not e["synthetic"]]
    for row in rows:
        for check in validate_evaluation(
            find_evaluation(ctx.data_root, row["evaluation_id"]),
            find_run(ctx.data_root, row["run_id"]),
            ctx.references,
            ctx.config,
            ctx.rubric,
            training_item_ids=ctx.training_item_ids,
        ):
            checks.append(Check(f"{row['evaluation_id']}:{check.name}", check.passed, check.detail))
    return _group("evaluations", checks, f"{len(rows)} evaluations")


def pilot_snapshot(root: Path, data_root: Path) -> dict[str, Any]:
    """Status of the paused pilot, computed exactly as `cqdp inference status` does."""
    from cqdp.data.commands import DEFAULT_DATA_CONFIG, DEFAULT_PROJECT_CONFIG, DEFAULT_SPLIT_CONFIG
    from cqdp.inference.caching import GenerationCache
    from cqdp.inference.config import (
        load_action_space,
        load_experiment,
        load_model_spec,
        load_prompt,
    )
    from cqdp.inference.queries import DatasetHandle, select_original_queries
    from cqdp.inference.runner import plan_run, run_dir_for, run_status, state_dir_for
    from cqdp.inference.transformers_backend import TransformersBackend

    def r(p: Path | str) -> Path:
        path = Path(p)
        return path if path.is_absolute() else root / path

    exp = load_experiment(r(PILOT_EXPERIMENT))
    handle = DatasetHandle.from_configs(
        r(DEFAULT_PROJECT_CONFIG), r(DEFAULT_DATA_CONFIG), r(DEFAULT_SPLIT_CONFIG), root
    )
    queries = select_original_queries(
        handle.training_items(),
        exp.selection,
        handle.global_seed,
        handle.build_dir.name,
        handle.split_dir.name,
    )
    backend = TransformersBackend.from_spec(
        load_model_spec(r(exp.model_spec)),
        data_root,
        device=exp.execution.device,
        dtype=exp.execution.dtype,
    )
    space = load_action_space(
        r(exp.core_actions), None if exp.extended_actions is None else r(exp.extended_actions)
    )
    plan = plan_run(
        exp,
        queries,
        space,
        load_prompt(r(exp.prompt)),
        backend,
        global_seed=handle.global_seed,
        source_checksums=handle.source_checksums(),
    )
    cache = GenerationCache(data_root / "generations" / "cache")
    run_dir = run_dir_for(data_root / "runs" / "phase3", plan)
    status = run_status(plan, cache, state_dir_for(run_dir))
    per_query_total: Counter[str] = Counter()
    per_query_done: Counter[str] = Counter()
    for draw in plan.draws:
        per_query_total[draw.query.query_id] += 1
        if cache.get(draw.request) is not None:
            per_query_done[draw.query.query_id] += 1
    complete = sum(1 for q, n in per_query_total.items() if per_query_done[q] == n)
    untouched = sum(1 for q in per_query_total if per_query_done[q] == 0)
    from cqdp.api.services.status import pilot_plan_hash

    return {
        "run_id": plan.run_id,
        "experiment_id": exp.experiment_id,
        "plan_sha256": pilot_plan_hash(data_root, plan.run_id),
        "finalized": run_dir.exists(),
        "queries": len(per_query_total),
        "queries_complete": complete,
        "queries_partial": len(per_query_total) - complete - untouched,
        "queries_untouched": untouched,
        "generations_per_query": max(per_query_total.values()) if per_query_total else 0,
        "cache_entries": cache_entry_count(data_root),
        "state": "paused",
        "note": "Stopped on the project owner's instruction at a generation boundary; "
        "deferred, not resumed by the Studio.",
        **status,
    }


def carry_forward_pilot(previous: dict[str, Any] | None, error: str) -> dict[str, Any] | None:
    """Keep an earlier pilot count when it cannot be recomputed here (no model files).

    The count is never recomputed or guessed: the earlier snapshot is kept with the time
    it was computed and marked as carried forward. The Studio still re-checks it against
    the restored plan hash and cache size before showing it (``pilot_progress``).
    """
    if not previous or not isinstance(previous.get("pilot"), dict):
        return None
    pilot = dict(previous["pilot"])
    pilot.setdefault("computed_at", previous.get("written_at"))
    pilot["carried_forward"] = True
    pilot["recheck_error"] = error
    return pilot


def run_verification(root: Path) -> dict[str, Any]:
    from cqdp.evaluation.api import EvaluationContext

    ctx = EvaluationContext.from_configs(root)
    data_root = ctx.data_root
    groups = [
        _guard("dataset", lambda: dataset_group(root)),
        _guard("resources", lambda: resources_group(root, data_root)),
        _guard("runs", lambda: runs_group(ctx)),
        _guard("cache", lambda: cache_group(data_root)),
        _guard("evaluations", lambda: evaluations_group(ctx)),
    ]
    snapshot: dict[str, Any] = {
        "groups": groups,
        "passed": sum(g["passed"] for g in groups),
        "total": sum(g["total"] for g in groups),
    }
    try:
        snapshot["pilot"] = {**pilot_snapshot(root, data_root), "computed_at": now_utc()}
    except Exception as exc:
        snapshot["pilot_error"] = f"{type(exc).__name__}: {exc}"
        carried = carry_forward_pilot(read_snapshot(data_root), snapshot["pilot_error"])
        if carried is not None:
            snapshot["pilot"] = carried
    write_snapshot(data_root, snapshot)
    return snapshot
