"""``cqdp evaluation`` commands on a MOCK run with SYNTHETIC references.

The dataset context and the encoder are replaced by synthetic fixtures; the
command handlers, argument parsing, artifact layout and exit codes are real.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cqdp.cli import main
from cqdp.evaluation import api, commands
from cqdp.evaluation.config import EvaluationConfig
from evaluation_support import CONFIG, RUBRIC, SEED, FakeEncoder, default_records, mock_run, store


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    run_dir = mock_run(tmp_path, default_records())
    references = store(default_records())

    class SyntheticContext(api.EvaluationContext):
        pass

    ctx = SyntheticContext(tmp_path, tmp_path / "data", SEED, references, CONFIG, RUBRIC)
    monkeypatch.setattr(commands, "_context", lambda args: ctx)
    monkeypatch.setattr(commands, "_encoder", lambda args, c: FakeEncoder())

    from cqdp.evaluation import pipeline

    original = pipeline.evaluate_run

    def synthetic_ok(*a, **kw):  # type: ignore[no-untyped-def]
        kw["allow_synthetic"] = True
        return original(*a, **kw)

    monkeypatch.setattr(pipeline, "evaluate_run", synthetic_ok)
    return tmp_path, run_dir, ctx


def _run_id(run_dir: Path) -> str:
    return run_dir.name


def test_run_validate_report_compare(project, capsys) -> None:  # type: ignore[no-untyped-def]
    tmp_path, run_dir, ctx = project
    assert main(["evaluation", "run", "--run", _run_id(run_dir)]) == 0
    out = capsys.readouterr().out
    payload = json.loads(out.splitlines()[0])
    evaluation_id = payload["evaluation_id"]
    assert payload["status"] == "created"
    assert main(["evaluation", "run", "--run", _run_id(run_dir)]) == 0
    assert json.loads(capsys.readouterr().out.splitlines()[0])["status"] == "unchanged"

    assert main(["evaluation", "validate", "--evaluation", evaluation_id]) == 0
    out = capsys.readouterr().out
    assert "16/16 checks passed" in out
    assert "judge_configuration" in out

    assert main(["evaluation", "report", "--evaluation", evaluation_id]) == 0
    out = capsys.readouterr().out
    assert out.startswith("created: ")
    report_dir = Path(out.split(": ", 1)[1].strip())
    assert (report_dir / "evaluation_report.md").is_file()
    assert str(report_dir).startswith(str(tmp_path / "data" / "manifests" / "phase4"))

    assert main(["evaluation", "compare", "--evaluation", evaluation_id, "--actions", "A02"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert list(result["comparisons"]) == ["A02"]

    views = api.outcome_views(ctx, evaluation_id, query_id=default_records()[0].item_id)
    assert views
    assert all(v["query"]["query_id"] == default_records()[0].item_id for v in views)
    variant_view = next(v for v in views if v["kind"] == "aggregation_variant")
    assert variant_view["agreement"]["pairwise_similarity"]
    assert api.list_runs(tmp_path / "data")[0]["synthetic"] is True
    assert api.list_evaluations(tmp_path / "data")[0]["evaluation_id"] == evaluation_id
    summary = api.action_summary(ctx, evaluation_id)
    assert summary["comparison"]["baseline"] == "A01"
    assert len(api.rubric_table(ctx)) == 11
    assert api.limitations()


def test_missing_artifacts_and_enabled_judge_fail_cleanly(project, monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    _, _, ctx = project
    assert main(["evaluation", "run", "--run", "run_0000000000000000"]) == 1
    assert "not found" in capsys.readouterr().err
    assert main(["evaluation", "validate", "--evaluation", "eva_0000000000000000"]) == 1
    data = CONFIG.model_dump(mode="json")
    data["judge"]["enabled"] = True
    judged = type(ctx)(
        ctx.project_root,
        ctx.data_root,
        SEED,
        ctx.references,
        EvaluationConfig.model_validate(data),
        RUBRIC,
    )
    monkeypatch.setattr(commands, "_context", lambda args: judged)
    monkeypatch.chdir(Path(__file__).resolve().parents[1])
    assert main(["evaluation", "run", "--run", "run_0000000000000000"]) == 2
    assert "no judge is approved" in capsys.readouterr().err


def test_user_questions_get_no_labels() -> None:
    status = api.user_question_evaluation_status()
    assert all(v["value"] is None for v in status["constructs"].values())
    assert "Phase 7" in status["note"]
