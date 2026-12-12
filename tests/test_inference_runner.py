"""Planning, seeds, caching, interruption and resumption with the MOCK backend.

Every record produced here is synthetic (``backend="mock"``, ``synthetic=True``).
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from conftest import PROJECT_ROOT
from cqdp.data.artifacts import write_artifact
from cqdp.inference.caching import CacheCorruptionError, GenerationCache
from cqdp.inference.config import ExperimentConfig, load_action_space, load_experiment, load_prompt
from cqdp.inference.engine import NOT_EVALUATED, InferenceEngine
from cqdp.inference.mock_backend import MockBackend
from cqdp.inference.queries import synthetic_query, user_query
from cqdp.inference.reporting import write_report
from cqdp.inference.runner import (
    RunStateError,
    draw_seed,
    execute_plan,
    finalize_run,
    load_run,
    plan_run,
    reproduce,
    run_dir_for,
    run_status,
    state_dir_for,
)
from cqdp.inference.validation import validate_run

SPACE = load_action_space(
    PROJECT_ROOT / "configs/decoding/core_v1.yaml",
    PROJECT_ROOT / "configs/decoding/extended_v1.yaml",
)
TEMPLATE = load_prompt(PROJECT_ROOT / "configs/prompts/qa_v1.yaml")
EXPERIMENT = load_experiment(PROJECT_ROOT / "configs/experiments/phase3_smoke_qwen05_v1.yaml")
SEED = 20261210
QUERIES = [synthetic_query(f"Synthetic question number {i}?", f"q{i}") for i in range(2)]


def _plan(backend: MockBackend | None = None, experiment: ExperimentConfig = EXPERIMENT):  # type: ignore[no-untyped-def]
    return plan_run(
        experiment, QUERIES, SPACE, TEMPLATE, backend or MockBackend(), global_seed=SEED
    )


def _env(tmp_path: Path):  # type: ignore[no-untyped-def]
    plan = _plan()
    cache = GenerationCache(tmp_path / "cache")
    run_dir = run_dir_for(tmp_path / "runs", plan)
    return plan, cache, run_dir, state_dir_for(run_dir)


def test_plan_counts_replicates_and_samples() -> None:
    plan = _plan()
    # per query: A01 x1, A02-A08 x3 replicates, A09 3 samples x3, A10 5 samples x3
    assert len(plan.draws) == 2 * (1 + 7 * 3 + 3 * 3 + 5 * 3)
    assert len(plan.actions) == 2 * (1 + 7 * 3 + 3 + 3)
    per_action = Counter((a.action_id, len(a.generation_ids)) for a in plan.actions)
    assert per_action[("A10", 5)] == 6
    assert per_action[("A01", 1)] == 2
    assert plan.run_id == _plan().run_id  # deterministic
    assert plan.deterministic["synthetic"] is True


def test_seeds_are_traceable_and_independent() -> None:
    plan = _plan()
    seeds = [d.request.seed for d in plan.draws]
    assert len(set(seeds)) == len(seeds)
    a10 = [d for d in plan.draws if d.action_id == "A10" and d.replicate_index == 0][:5]
    assert [d.sample_index for d in a10] == [0, 1, 2, 3, 4]
    first = a10[0]
    assert first.request.seed == draw_seed(
        SEED,
        EXPERIMENT.seed_namespace,
        "cqdp/mock-model@mock-v1",
        first.query.query_id,
        "A10",
        1,
        0,
        0,
    )


def test_cache_key_covers_every_generation_affecting_setting() -> None:
    base = _plan().draws[0].request
    keys = {base.cache_key}
    variants = [
        base.model_copy(update={"seed": base.seed + 1}),
        base.model_copy(update={"replicate_index": 1}),
        base.model_copy(update={"sample_index": 1}),
        base.model_copy(update={"context_limit": 8192}),
        base.model_copy(update={"decoding": {**base.decoding, "max_new_tokens": 64}}),
        base.model_copy(update={"decoding": {**base.decoding, "temperature": 0.5}}),
        base.model_copy(update={"model": base.model.model_copy(update={"dtype": "bfloat16"})}),
        base.model_copy(update={"model": base.model.model_copy(update={"revision": "other"})}),
        base.model_copy(
            update={"model": base.model.model_copy(update={"software": {"torch": "9"}})}
        ),
        base.model_copy(
            update={"prompt": base.prompt.model_copy(update={"rendered_prompt_sha256": "0" * 64})}
        ),
    ]
    for request in variants:
        keys.add(request.cache_key)
    assert len(keys) == len(variants) + 1
    other_ns = ExperimentConfig.model_validate(
        {**EXPERIMENT.model_dump(), "seed_namespace": "other-v1"}
    )
    assert _plan(experiment=other_ns).draws[3].request.seed != _plan().draws[3].request.seed


def test_partial_run_resume_and_finalise(tmp_path: Path) -> None:
    plan, cache, run_dir, state = _env(tmp_path)
    backend = MockBackend()
    first = execute_plan(plan, backend, cache, state, max_executions=10)
    assert (first.executed, first.cache_hits, first.remaining) == (10, 0, len(plan.draws) - 10)
    with pytest.raises(RunStateError, match="missing"):
        finalize_run(plan, cache, run_dir, tmp_path)
    second = execute_plan(plan, backend, cache, state)
    assert (second.executed, second.cache_hits) == (len(plan.draws) - 10, 10)
    assert backend.calls == len(plan.draws)  # nothing generated twice
    manifest, status = finalize_run(plan, cache, run_dir, tmp_path)
    assert status == "created"
    assert manifest["deterministic"]["status"] == "complete"
    _, again = finalize_run(plan, cache, run_dir, tmp_path)
    assert again == "unchanged"
    third = execute_plan(plan, backend, cache, state)
    assert (third.executed, third.cache_hits) == (0, len(plan.draws))
    assert backend.calls == len(plan.draws)
    sessions = [json.loads(line) for line in (state / "sessions.jsonl").read_text().splitlines()]
    assert [s["executed"] for s in sessions] == [10, len(plan.draws) - 10, 0]
    checks = validate_run(run_dir, space=SPACE)
    assert all(c.passed for c in checks), [c for c in checks if not c.passed]


def test_interrupted_run_keeps_completed_work(tmp_path: Path) -> None:
    plan, cache, _, state = _env(tmp_path)
    with pytest.raises(KeyboardInterrupt):
        execute_plan(plan, MockBackend(interrupt_after=7), cache, state)
    status = run_status(plan, cache, state)
    assert status["completed"] == 7
    assert status["missing"] == len(plan.draws) - 7
    session = json.loads((state / "sessions.jsonl").read_text().splitlines()[-1])
    assert session["interrupted"] is True
    backend = MockBackend()
    summary = execute_plan(plan, backend, cache, state)
    assert (summary.cache_hits, summary.executed) == (7, len(plan.draws) - 7)


def test_failures_are_recorded_skipped_and_retried_only_on_request(tmp_path: Path) -> None:
    plan, cache, run_dir, state = _env(tmp_path)
    bad_seed = plan.draws[4].request.seed
    summary = execute_plan(plan, MockBackend(fail={(bad_seed, "out_of_memory")}), cache, state)
    assert summary.failed == 1
    assert run_status(plan, cache, state)["failed"] == 1
    again = execute_plan(plan, MockBackend(), cache, state)
    assert (again.skipped_failed, again.executed) == (1, 0)
    with pytest.raises(RunStateError, match="failed"):
        finalize_run(plan, cache, run_dir, tmp_path)
    retried = execute_plan(plan, MockBackend(), cache, state, retry_failed=True)
    assert retried.executed == 1
    assert finalize_run(plan, cache, run_dir, tmp_path)[1] == "created"


def test_finalise_with_failures_needs_explicit_permission(tmp_path: Path) -> None:
    plan, cache, run_dir, state = _env(tmp_path)
    a10 = next(d for d in plan.draws if d.action_id == "A10")
    execute_plan(plan, MockBackend(fail={(a10.request.seed, "model_error")}), cache, state)
    manifest, _ = finalize_run(plan, cache, run_dir, tmp_path, allow_failures=True)
    assert manifest["deterministic"]["status"] == "complete_with_failures"
    _, _, outcomes, failures = load_run(run_dir)
    assert [f.error_category for f in failures] == ["model_error"]
    outcome = next(o for o in outcomes if a10.request.generation_id in o.generation_ids)
    assert outcome.aggregation.requested_samples == 5  # never reduced
    assert outcome.deployment_cost is None  # not all samples exist
    checks = {c.name: c for c in validate_run(run_dir, space=SPACE)}
    assert checks["plan_fully_accounted"].passed


def test_context_overflow_is_a_failure_not_a_truncation(tmp_path: Path) -> None:
    tight = ExperimentConfig.model_validate(
        {
            **EXPERIMENT.model_dump(),
            "actions": ["A01"],
            "execution": {**EXPERIMENT.execution.model_dump(), "context_limit": 100},
        }
    )
    plan = plan_run(tight, QUERIES, SPACE, TEMPLATE, MockBackend(), global_seed=SEED)
    cache = GenerationCache(tmp_path / "cache")
    run_dir = run_dir_for(tmp_path / "runs", plan)
    summary = execute_plan(plan, MockBackend(), cache, state_dir_for(run_dir))
    assert summary.failed == len(plan.draws)
    rows = (state_dir_for(run_dir) / "failures.jsonl").read_text().splitlines()
    assert {json.loads(r)["error_category"] for r in rows} == {"context_overflow"}


def test_cache_detects_corruption_and_foreign_entries(tmp_path: Path) -> None:
    plan, cache, _, state = _env(tmp_path)
    execute_plan(plan, MockBackend(), cache, state, max_executions=2)
    first, second = plan.draws[0].request, plan.draws[1].request
    record = cache.get(first)
    assert record is not None
    assert cache.put(record) == "unchanged"
    path = cache.path(first)
    path.write_bytes(path.read_bytes().replace(b'"response_text":"', b'"response_text":"X'))
    with pytest.raises(CacheCorruptionError, match="checksum"):
        cache.get(first)
    valid, problems = cache.scan()
    assert (valid, len(problems)) == (1, 1)
    cache.path(second).replace(path)  # an entry stored under the wrong key
    with pytest.raises(CacheCorruptionError, match="different request"):
        cache.get(first)
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(CacheCorruptionError, match="unreadable"):
        cache.get(first)


def test_saved_state_of_another_plan_is_rejected(tmp_path: Path) -> None:
    plan, cache, _, state = _env(tmp_path)
    execute_plan(plan, MockBackend(), cache, state, max_executions=1)
    other = ExperimentConfig.model_validate({**EXPERIMENT.model_dump(), "actions": ["A01"]})
    with pytest.raises(RunStateError, match="different plan"):
        execute_plan(_plan(experiment=other), MockBackend(), cache, state)


def test_report_is_text_free_and_counts_costs(tmp_path: Path) -> None:
    plan, cache, run_dir, state = _env(tmp_path)
    execute_plan(plan, MockBackend(), cache, state)
    finalize_run(plan, cache, run_dir, tmp_path)
    directory, status, summary = write_report(run_dir, tmp_path / "reports")
    assert status == "created"
    text = (directory / "run_report.json").read_text() + (directory / "run_report.md").read_text()
    assert "Synthetic question" not in text
    assert "Paris" not in text
    assert summary["kind"] == "engineering_measurements_not_evaluation"
    assert summary["totals"]["multi_sample_outcomes"] == 12
    _, records, outcomes, _ = load_run(run_dir)
    a10 = next(o for o in outcomes if o.action_id == "A10")
    assert a10.deployment_cost is not None
    members = [r for r in records if r.generation_id in a10.generation_ids]
    assert a10.deployment_cost.generations == 5
    assert a10.deployment_cost.output_tokens == sum(r.generated_tokens for r in members)
    assert a10.deployment_cost.generation_s == pytest.approx(
        sum(r.measurement.generation_s for r in members)
    )


def test_reproduce_reexecutes_without_the_cache(tmp_path: Path) -> None:
    plan, cache, run_dir, state = _env(tmp_path)
    execute_plan(plan, MockBackend(), cache, state)
    finalize_run(plan, cache, run_dir, tmp_path)
    _, records, _, _ = load_run(run_dir)
    backend = MockBackend()
    result = reproduce(plan, records, backend, 10)
    assert backend.calls == 10
    assert result["all"] == {"checked": 10, "identical_text": 10, "identical_token_count": 10}
    assert result["greedy"]["checked"] >= 1
    assert result["greedy"]["checked"] + result["sampled"]["checked"] == 10


def test_reproduce_subset_is_stratified_and_handles_short_strata(tmp_path: Path) -> None:
    plan, cache, run_dir, state = _env(tmp_path)
    execute_plan(plan, MockBackend(), cache, state)
    finalize_run(plan, cache, run_dir, tmp_path)
    _, records, _, _ = load_run(run_dir)
    n_greedy = sum(not r.request.decoding["do_sample"] for r in records)
    result = reproduce(plan, records, MockBackend(), 4)
    assert result["greedy"]["checked"] == min(2, n_greedy)
    assert result["all"]["checked"] == 4
    everything = reproduce(plan, records, MockBackend(), len(records) + 5)
    assert everything["all"]["checked"] == len(records)
    assert everything["greedy"]["checked"] == n_greedy


def test_mock_records_cannot_pass_as_a_real_run(tmp_path: Path) -> None:
    plan, cache, run_dir, state = _env(tmp_path)
    execute_plan(plan, MockBackend(), cache, state)
    finalize_run(plan, cache, run_dir, tmp_path)
    files = {
        n: (run_dir / n).read_bytes()
        for n in ("generations.jsonl", "outcomes.jsonl", "failures.jsonl", "plan.jsonl")
    }
    manifest = json.loads((run_dir / "manifest.json").read_bytes())
    fake = tmp_path / "fake_run"
    write_artifact(
        fake,
        "generation_run",
        "run_fake",
        files,
        {**manifest["deterministic"], "synthetic": False},
        {},
    )
    checks = {c.name: c for c in validate_run(fake)}
    assert not checks["mock_real_separation"].passed
    assert not checks["training_partition_only"].passed


def test_engine_answers_user_questions_without_labels() -> None:
    engine = InferenceEngine(MockBackend(), SPACE, TEMPLATE, global_seed=SEED)
    assert [a["action_id"] for a in engine.actions()] == SPACE.ids
    answer = engine.answer("What is the capital of a synthetic country?", "A10")
    data = answer.as_dict()
    assert len(data["generations"]) == 5
    assert data["note"] == NOT_EVALUATED
    assert data["cost"]["generations"] == 5
    assert "correct" not in json.dumps(data["aggregation"])
    assert answer.query.source == "user"
    assert user_query("x").query_id.startswith("user:")
    greedy = engine.answer("Another synthetic question?", "A01")
    assert greedy.answer == "Paris."
    failing = InferenceEngine(
        MockBackend(fail={(greedy.records[0].request.seed, "model_error")}),
        SPACE,
        TEMPLATE,
        global_seed=SEED,
    ).answer("Another synthetic question?", "A01")
    assert failing.aggregation.outcome == "failed"
    assert failing.cost is None
