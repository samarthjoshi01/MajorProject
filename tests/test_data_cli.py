"""End-to-end ``cqdp data`` commands on a SYNTHETIC project (no network)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from conftest import SyntheticProject, synthetic_row, varied_questions
from cqdp.cli import main
from cqdp.data.commands import EXIT_FAILED, EXIT_INVALID_INPUT, EXIT_OK

SECRET = "sk-SYNTHETIC-cli-secret-123456"


@pytest.fixture
def project(
    synthetic_project: Callable[..., SyntheticProject], monkeypatch: pytest.MonkeyPatch
) -> SyntheticProject:
    rows = [
        synthetic_row(q, category=f"Synthetic: {i % 3}") for i, q in enumerate(varied_questions(40))
    ]
    rows += [
        synthetic_row("Is it safe to swim in Lake Merrow in winter?"),
        synthetic_row("Is it not safe to swim in Lake Merrow in winter?"),
    ]
    p = synthetic_project(rows)
    monkeypatch.chdir(p.root)
    monkeypatch.delenv("CQDP_DATA_ROOT", raising=False)
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    return p


def _args(project: SyntheticProject, action: str) -> list[str]:
    argv = ["data", action, "--config", "configs/data/synthetic.yaml"]
    if action in ("split", "validate", "report"):
        argv += ["--split-config", "configs/data/split.yaml"]
    return argv


def _questions(project: SyntheticProject) -> list[str]:
    return ["Is it safe to swim in Lake Merrow in winter?", *varied_questions(40)]


def test_full_pipeline_runs_offline_and_never_prints_questions(
    project: SyntheticProject, capsys: pytest.CaptureFixture[str]
) -> None:
    outputs = []
    for action in ("fetch", "build", "split", "validate", "report"):
        code = main(_args(project, action))
        captured = capsys.readouterr()
        assert code == EXIT_OK, (action, captured.err)
        outputs.append(captured.out + captured.err)
    joined = "\n".join(outputs)
    assert "verified-existing" in joined
    assert "created" in joined
    assert "checks passed" in joined
    for question in _questions(project):
        assert question not in joined
    bundles = list((project.data_root / "manifests").rglob("dataset_report.md"))
    assert len(bundles) == 1
    report_md = bundles[0].read_text(encoding="utf-8")
    assert "No LLM was run" in report_md
    for question in _questions(project):
        assert question not in report_md
    report = json.loads(bundles[0].with_suffix(".json").read_bytes())
    assert report["all_checks_passed"] is True
    assert report["build"]["counts"]["near_duplicates"]["candidate_pairs"] == 1


def test_rerunning_every_stage_is_idempotent(
    project: SyntheticProject, capsys: pytest.CaptureFixture[str]
) -> None:
    for action in ("build", "split", "report"):
        assert main(_args(project, action)) == EXIT_OK
    capsys.readouterr()
    for action in ("build", "split", "report"):
        assert main(_args(project, action)) == EXIT_OK
        assert capsys.readouterr().out.startswith("unchanged:")


def test_split_summary_is_printed_in_partition_order_on_every_run(
    project: SyntheticProject, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(_args(project, "build")) == EXIT_OK
    outputs = []
    for _ in range(2):
        capsys.readouterr()
        assert main(_args(project, "split")) == EXIT_OK
        outputs.append(capsys.readouterr().out.splitlines()[2:])
    assert outputs[0] == outputs[1]
    assert all(line.split(": ")[1].startswith("train ") for line in outputs[0])


def test_validate_fails_on_a_tampered_split(
    project: SyntheticProject, capsys: pytest.CaptureFixture[str]
) -> None:
    for action in ("build", "split"):
        assert main(_args(project, action)) == EXIT_OK
    (assignments,) = (project.data_root / "splits").rglob("assignments.jsonl")
    assignments.write_bytes(assignments.read_bytes().replace(b'"train"', b'"test"', 1))
    assert main(_args(project, "validate")) == EXIT_FAILED
    assert "ArtifactError" in capsys.readouterr().err
    assert main(_args(project, "report")) == EXIT_FAILED


def test_steps_out_of_order_fail_clearly(
    project: SyntheticProject, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(_args(project, "split")) == EXIT_FAILED
    assert "no manifest.json" in capsys.readouterr().err
    project.raw_path.unlink()
    assert main(_args(project, "build")) == EXIT_FAILED
    assert "cqdp data fetch" in capsys.readouterr().err
    assert main(_args(project, "fetch")) == EXIT_FAILED  # HF_HUB_OFFLINE=1 in this test
    assert "offline mode" in capsys.readouterr().err


def test_invalid_config_exits_two_without_echoing_values(
    project: SyntheticProject, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = project.root / "configs" / "data" / "bad.yaml"
    bad.write_text(
        f"schema_version: 1\napi_key: {SECRET}\ndataset: {{name: {SECRET}}}\n", encoding="utf-8"
    )
    assert main(["data", "build", "--config", "configs/data/bad.yaml"]) == EXIT_INVALID_INPUT
    captured = capsys.readouterr()
    assert SECRET not in captured.out + captured.err
    assert main(["data", "build", "--config", "configs/data/missing.yaml"]) == EXIT_INVALID_INPUT


def test_validation_failure_is_reported_per_check(
    project: SyntheticProject, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    for action in ("build", "split"):
        assert main(_args(project, action)) == EXIT_OK
    capsys.readouterr()
    project.raw_path.unlink()  # the raw-file check fails, everything else passes
    assert main(_args(project, "validate")) == EXIT_FAILED
    out = capsys.readouterr().out
    assert "FAIL  raw_file_checksum" in out
    assert "PASS  leakage_groups_in_one_partition" in out


def test_data_root_can_be_moved_with_an_environment_variable(
    project: SyntheticProject, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    moved = tmp_path / "elsewhere"
    project.data_root.rename(moved)
    monkeypatch.setenv("CQDP_DATA_ROOT", str(moved))
    assert main(_args(project, "build")) == EXIT_OK
    assert list((moved / "processed").iterdir())
