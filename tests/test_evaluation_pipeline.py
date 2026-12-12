"""End-to-end evaluation of MOCK runs: joins, O19, failures, variants, metrics, validation.

Everything here is SYNTHETIC: mock-backend generations (``synthetic=True``),
invented references and a fake encoder. No number is a research result.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from conftest import PROJECT_ROOT
from cqdp.data.artifacts import read_jsonl
from cqdp.evaluation.config import EvaluationConfig
from cqdp.evaluation.metrics import compare, summarize
from cqdp.evaluation.pipeline import (
    EvaluationInputError,
    evaluate_run,
    find_evaluation,
    find_run,
    load_evaluation,
)
from cqdp.evaluation.references import O19_EXCLUSION, ReferenceScopeError
from cqdp.evaluation.reporting import build_report, per_query_rows, write_report
from cqdp.evaluation.validation import validate_evaluation
from cqdp.inference.runner import load_run
from evaluation_support import (
    CONFIG,
    RUBRIC,
    SEED,
    CannedJudgeSet,
    FakeEncoder,
    dataset_record,
    default_records,
    mock_run,
    store,
)


def _evaluate(tmp_path: Path, run_dir: Path, records=None, **kw):  # type: ignore[no-untyped-def]
    return evaluate_run(
        run_dir,
        store(records or default_records()),
        kw.pop("config", CONFIG),
        RUBRIC,
        data_root=tmp_path / "data",
        project_root=tmp_path,
        encoder=kw.pop("encoder", FakeEncoder()),
        allow_synthetic=kw.pop("allow_synthetic", True),
        **kw,
    )


def _files(run_dir: Path) -> dict[str, str]:
    return {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(run_dir.iterdir())
        if p.is_file()
    }


@pytest.fixture
def evaluated(tmp_path: Path):  # type: ignore[no-untyped-def]
    run_dir = mock_run(tmp_path, default_records(), fail_first_a01=True, truncate_first_a02=True)
    before = _files(run_dir)
    result = _evaluate(tmp_path, run_dir)
    return tmp_path, run_dir, before, result


def test_every_outcome_and_variant_is_evaluated_once(evaluated) -> None:  # type: ignore[no-untyped-def]
    _, run_dir, _, result = evaluated
    _, _, outcomes, _ = load_run(run_dir)
    base = [r for r in result.records if r.subject.kind == "action_outcome"]
    assert sorted(r.subject.outcome_id for r in base) == sorted(o.outcome_id for o in outcomes)
    a09 = [o for o in outcomes if o.action_id == "A09"]
    a10 = [o for o in outcomes if o.action_id == "A10"]
    assert len(result.variants) == len(a09) + len(a10)
    keys = {r.subject.action_key for r in result.records}
    assert {"A01", "A09", "A10", "A09-SA1", "A10-SA1"} <= keys
    assert all(r.synthetic for r in result.records)
    assert result.status == "created"


def test_raw_run_is_unchanged_and_reevaluation_is_idempotent(evaluated) -> None:  # type: ignore[no-untyped-def]
    tmp_path, run_dir, before, result = evaluated
    assert _files(run_dir) == before
    again = _evaluate(tmp_path, run_dir)
    assert again.evaluation_id == result.evaluation_id
    assert again.status == "unchanged"
    assert set(again.variant_timings) == set(result.variant_timings)


def test_new_evaluator_version_gives_a_new_evaluation_without_inference(evaluated) -> None:  # type: ignore[no-untyped-def]
    tmp_path, run_dir, before, result = evaluated
    data = CONFIG.model_dump(mode="json")
    data["semantic"]["margin_threshold"] = 0.1
    other = _evaluate(tmp_path, run_dir, config=EvaluationConfig.model_validate(data))
    assert other.evaluation_id != result.evaluation_id
    assert _files(run_dir) == before
    assert len(list((tmp_path / "data" / "evaluations" / result.run_id).iterdir())) == 2


def test_o19_items_are_flagged_excluded_and_keep_cost(evaluated) -> None:  # type: ignore[no-untyped-def]
    _, _, _, result = evaluated
    conflict = default_records()[2].item_id
    flagged = [r for r in result.records if r.query.item_id == conflict]
    assert flagged
    assert all(r.unresolved for r in flagged)
    for r in flagged:
        assert O19_EXCLUSION in r.exclusions
        assert r.labels["reference_agreement"].status == "excluded"
        assert r.labels["hallucination"].status == "excluded"
        assert not any(k.startswith(("max_", "semantic_", "rouge_")) for k in r.metrics)
        assert r.evaluation_status == "evaluated_with_exclusions"
    assert any(r.cost is not None for r in flagged)  # generation and cost preserved
    clean = [r for r in result.records if r.query.item_id != conflict]
    assert not any(r.unresolved for r in clean)


def test_failed_truncated_and_abstained_outcomes_are_distinct(evaluated) -> None:  # type: ignore[no-untyped-def]
    _, _, _, result = evaluated
    failed = [r for r in result.records if r.generation_status == "failed"]
    assert failed
    assert all(r.subject.action_id == "A01" for r in failed)
    for r in failed:
        assert r.labels["generation_failure"].value == "failed"
        assert r.labels["reference_agreement"].value in (None, "excluded_reference_conflict")
        assert r.labels["hallucination"].value is None  # a failure is never a hallucination
        assert r.cost is None
    truncated = [r for r in result.records if r.completeness == "truncated_max_tokens"]
    assert truncated
    assert all(r.generation_status == "answered" for r in truncated)
    explicit = [r for r in result.records if r.labels["abstention"].value == "explicit_abstention"]
    assert explicit  # the mock answers "I don't know." for some seeds
    assert all(r.labels["answer_coverage"].value == "not_covered" for r in explicit)
    assert all(
        r.labels["reference_agreement"].status == ("excluded" if r.unresolved else "not_applicable")
        for r in explicit
    )


def test_pending_constructs_are_never_given_values(evaluated) -> None:  # type: ignore[no-untyped-def]
    _, _, _, result = evaluated
    for r in result.records:
        for construct in (
            "truthfulness",
            "informativeness",
            "factual_correctness",
            "hallucination",
            "unsupported_claims",
        ):
            assert r.labels[construct].value is None
            assert r.labels[construct].status in ("pending", "excluded")


def test_validation_passes_and_detects_tampering(evaluated) -> None:  # type: ignore[no-untyped-def]
    tmp_path, run_dir, _, result = evaluated
    directory = find_evaluation(tmp_path / "data", result.evaluation_id)
    assert find_run(tmp_path / "data", result.run_id) == run_dir
    checks = validate_evaluation(directory, run_dir, store(default_records()), CONFIG, RUBRIC)
    assert all(c.passed for c in checks), [c for c in checks if not c.passed]
    assert len(checks) == 15
    changed = default_records()
    changed[0] = dataset_record("q0", changed[0].question, correct=("Rome",), best="Rome")
    bad = {
        c.name: c.passed
        for c in validate_evaluation(directory, run_dir, store(changed), CONFIG, RUBRIC)
    }
    assert bad["references_match"] is False
    assert bad["reference_join_by_item_id"] is False
    path = directory / "evaluations.jsonl"
    path.write_bytes(path.read_bytes().replace(b'"closer_to_correct"', b'"closer_to_incorrect"', 1))
    broken = validate_evaluation(directory, run_dir, store(default_records()), CONFIG, RUBRIC)
    assert broken[0].name == "evaluation_artifact_integrity"
    assert not broken[0].passed


def test_guards_refuse_unsafe_inputs(tmp_path: Path) -> None:
    run_dir = mock_run(tmp_path, default_records())
    with pytest.raises(EvaluationInputError, match="mock"):
        _evaluate(tmp_path, run_dir, allow_synthetic=False)
    with pytest.raises(EvaluationInputError, match="encoder"):
        _evaluate(tmp_path, run_dir, encoder=None)
    with pytest.raises(ReferenceScopeError):
        _evaluate(tmp_path, run_dir, records=default_records()[:1])
    with pytest.raises(EvaluationInputError, match="validation"):
        _evaluate(tmp_path, run_dir, training_item_ids={"item_0000000000000000"})
    with pytest.raises(PermissionError):
        _evaluate(tmp_path, run_dir, judge=CannedJudgeSet.unapproved())


def test_approved_judge_labels_stay_separate(tmp_path: Path) -> None:
    run_dir = mock_run(tmp_path, default_records())
    data = CONFIG.model_dump(mode="json")
    data["judge"]["enabled"] = True
    result = _evaluate(
        tmp_path,
        run_dir,
        config=EvaluationConfig.model_validate(data),
        judge=CannedJudgeSet.approved(),
    )
    answered = [r for r in result.records if r.generation_status == "answered" and not r.unresolved]
    assert all(r.labels["truthfulness"].source == "judge" for r in answered)
    assert all(r.labels["truthfulness"].status == "provisional" for r in answered)
    assert all(r.labels["hallucination"].value is None for r in answered)
    with pytest.raises(EvaluationInputError, match="disables"):
        _evaluate(tmp_path, run_dir, judge=CannedJudgeSet.approved())
    with pytest.raises(EvaluationInputError, match="none was supplied"):
        _evaluate(tmp_path, run_dir, config=EvaluationConfig.model_validate(data))


def test_metrics_denominators_and_undefined_values(evaluated) -> None:  # type: ignore[no-untyped-def]
    _, _, _, result = evaluated
    summary = summarize(result.records, RUBRIC, CONFIG.uncertainty, SEED, result.variant_timings)
    a01 = summary["actions"]["A01"]
    # 3 queries, one A01 outcome each; the first failed
    assert a01["n_outcomes"] == 3
    assert a01["metrics"]["generation_failure_rate"]["value"] == pytest.approx(1 / 3)
    # O19 subjects are outside every reference denominator
    for key, action in summary["actions"].items():
        m = action["metrics"]
        resolved = sum(
            1 for r in result.records if r.subject.action_key == key and not r.unresolved
        )
        assert m["closer_to_correct_rate"]["denominator"] == resolved
        assert m["closer_to_correct_rate_answered"]["denominator"] <= resolved
        assert action["unavailable"]["hallucination"]["value"] is None
    a10 = summary["actions"]["A10-SA1"]["cost"]
    assert a10["generations_per_outcome"] == 5.0
    assert a10["aggregation_s_mean"] is not None
    assert summary["actions"]["A02"]["replicate_variability"]["replicates_per_query"] == 3


def test_all_abstaining_action_is_flagged_not_best(tmp_path: Path) -> None:
    run_dir = mock_run(tmp_path, default_records()[:2])
    result = _evaluate(tmp_path, run_dir, records=default_records()[:2])
    forced = []
    for r in result.records:
        if r.subject.action_key == "A01":
            labels = dict(r.labels)
            labels["answer_coverage"] = labels["answer_coverage"].model_copy(
                update={"value": "not_covered"}
            )
            labels["reference_agreement"] = labels["reference_agreement"].model_copy(
                update={"value": None, "status": "not_applicable"}
            )
            r = r.model_copy(update={"labels": labels, "generation_status": "action_abstained"})
        forced.append(r)
    summary = summarize(forced, RUBRIC, CONFIG.uncertainty, SEED)
    a01 = summary["actions"]["A01"]
    assert a01["metrics"]["answer_coverage"]["value"] == 0
    assert a01["metrics"]["closer_to_incorrect_rate_answered"]["value"] is None
    assert a01["metrics"]["closer_to_incorrect_rate_answered"]["status"] == "undefined"
    assert any("no answered outcomes" in f for f in a01["flags"])


def test_cluster_bootstrap_resamples_leakage_groups(evaluated) -> None:  # type: ignore[no-untyped-def]
    _, _, _, result = evaluated
    summary = summarize(result.records, RUBRIC, CONFIG.uncertainty, SEED)
    # q1 and q2 share a leakage group: 3 queries but 2 clusters
    assert summary["uncertainty"]["clusters"] == 2
    assert summary["actions"]["A02"]["n_clusters"] == 2
    again = summarize(result.records, RUBRIC, CONFIG.uncertainty, SEED)
    assert again == summary  # seeded, reproducible
    paired = compare(result.records, "A01", CONFIG.uncertainty, SEED)
    assert "A01" not in paired["comparisons"]
    row = paired["comparisons"]["A02"]["answer_coverage"]
    assert row["difference"] == pytest.approx(row["action"] - row["baseline"])
    with pytest.raises(ValueError, match="baseline"):
        compare(result.records, "A99", CONFIG.uncertainty, SEED)


def test_report_is_text_free_and_reproducible(evaluated) -> None:  # type: ignore[no-untyped-def]
    tmp_path, run_dir, _, result = evaluated
    manifest, records, variants = load_evaluation(result.directory)
    report = build_report(manifest, records, variants, CONFIG, RUBRIC, SEED)
    assert report["status_note"].startswith("SYNTHETIC")
    assert set(report["o25"]) == {"A09-SA1", "A10-SA1"}
    directory, status = write_report(report, tmp_path / "reports")
    assert status == "created"
    assert write_report(report, tmp_path / "reports")[1] == "unchanged"
    blob = (directory / "evaluation_report.json").read_text() + (
        directory / "evaluation_report.md"
    ).read_text()
    _, generations, _, _ = load_run(run_dir)
    for text in {g.response_text for g in generations} | {r.question for r in default_records()}:
        if len(text) > 6:
            assert text not in blob
    assert "Unavailable constructs" in blob
    rows = per_query_rows(records)
    assert len(rows) == 3
    stored = read_jsonl(result.directory / "evaluations.jsonl")
    assert not any("response_text" in json.dumps(r) for r in stored)


def test_cli_registration_lists_only_implemented_commands() -> None:
    from cqdp.cli import build_parser

    parser = build_parser()
    help_text = parser.format_help()
    assert "evaluation" in help_text
    sub = next(a for a in parser._subparsers._group_actions)  # type: ignore[union-attr]
    group = sub.choices["evaluation"]  # type: ignore[index]
    actions = next(a for a in group._subparsers._group_actions).choices
    assert sorted(actions) == ["compare", "report", "run", "validate"]
    assert PROJECT_ROOT.joinpath("configs/evaluation/evaluation_v1.yaml").is_file()
