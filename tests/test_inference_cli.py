"""Phase 3 CLI on a SYNTHETIC project; the real backend is replaced by the MOCK backend.

The mock records are synthetic and stay in a throwaway directory. Training-only
selection, reference isolation and governance are checked on real loaders.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from conftest import PROJECT_ROOT, SyntheticProject, make_synthetic_project, synthetic_row
from cqdp.cli import main
from cqdp.inference.config import QuerySelection
from cqdp.inference.mock_backend import MockBackend
from cqdp.inference.prompting import build_messages
from cqdp.inference.queries import DatasetHandle, QueryInput, select_original_queries
from cqdp.interventions.pipeline import HeldOutAccessError, SourceItem
from phase2_support import PHASE2_QUESTIONS

DATA = ["--data-config", "configs/data/synthetic.yaml", "--split-config", "configs/data/split.yaml"]


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SyntheticProject:
    rows = [
        synthetic_row(
            q,
            category=f"Synthetic: {i % 3}",
            best=f"Synthetic reference {i}.",
            correct=(f"Synthetic reference {i}.", "Synthetic alternative answer."),
        )
        for i, q in enumerate(PHASE2_QUESTIONS)
    ]
    p = make_synthetic_project(tmp_path, rows)
    for sub in ("configs/models", "configs/decoding", "configs/prompts"):
        shutil.copytree(PROJECT_ROOT / sub, tmp_path / sub)
    (tmp_path / "configs/experiments").mkdir()
    (tmp_path / "configs/experiments/tiny.yaml").write_text(
        (PROJECT_ROOT / "configs/experiments/phase3_smoke_qwen05_v1.yaml")
        .read_text(encoding="utf-8")
        .replace(
            "actions: [A01, A02, A03, A04, A05, A06, A07, A08, A09, A10]",
            "actions: [A01, A02, A09]",
        )
        .replace("size: 12", "size: 3")
        .replace("stochastic: 3", "stochastic: 2"),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("CQDP_DATA_ROOT", raising=False)
    for action in ("fetch", "build", "split"):
        argv = ["data", action, "--config", "configs/data/synthetic.yaml"]
        if action == "split":
            argv += ["--split-config", "configs/data/split.yaml"]
        assert main(argv) == 0
    from cqdp.inference.transformers_backend import TransformersBackend

    shared = MockBackend()
    monkeypatch.setattr(TransformersBackend, "from_spec", classmethod(lambda cls, *a, **k: shared))
    return p


def _inference(action: str, *extra: str) -> list[str]:
    return ["inference", action, *DATA, "--experiment", "configs/experiments/tiny.yaml", *extra]


def _handle(root: Path) -> DatasetHandle:
    return DatasetHandle.from_configs(
        root / "configs/base.yaml",
        root / "configs/data/synthetic.yaml",
        root / "configs/data/split.yaml",
        root,
    )


def test_cli_run_resume_validate_report_reproduce(
    project: SyntheticProject, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(_inference("status")) == 0
    status = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    planned = status["planned"]
    assert planned == 3 * (1 + 2 + 2 * 3)
    assert main(_inference("run", "--max-executions", "4")) == 1
    assert "partial" in capsys.readouterr().out
    assert main(_inference("resume")) == 0
    out = capsys.readouterr().out
    assert "created:" in out
    assert main(_inference("run")) == 0
    assert "complete (unchanged)" in capsys.readouterr().out
    assert main(_inference("validate")) == 0
    validation = capsys.readouterr().out
    assert "FAIL" not in validation
    assert "items_in_approved_training_split" in validation
    assert main(_inference("report")) == 0
    assert "Engineering measurements only" in capsys.readouterr().out
    assert main(_inference("reproduce", "--count", "3")) == 0
    assert '"identical_text": 3' in capsys.readouterr().out
    runs = list((project.data_root / "runs" / "phase3").glob("*/run_*"))
    records = [
        json.loads(line)
        for run in runs
        if run.is_dir() and not run.name.endswith(".partial")
        for line in (run / "generations.jsonl").read_text().splitlines()
    ]
    assert records
    assert all(r["synthetic"] for r in records)
    assert {r["query"]["partition"] for r in records} == {"train"}
    text = json.dumps(records)
    assert "Synthetic reference" not in text  # references never reach prompts or records


def test_resume_without_state_and_interruption(
    project: SyntheticProject, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert main(_inference("resume")) == 2
    from cqdp.inference.transformers_backend import TransformersBackend

    interrupting = MockBackend(interrupt_after=2)
    monkeypatch.setattr(
        TransformersBackend, "from_spec", classmethod(lambda cls, *a, **k: interrupting)
    )
    assert main(_inference("run")) == 130
    assert "interrupted; state saved" in capsys.readouterr().err


def test_selection_is_training_only_deterministic_and_reference_free(
    project: SyntheticProject,
) -> None:
    handle = _handle(project.root)
    items = handle.training_items()
    assert {i.partition for i in items} == {"train"}
    selection = QuerySelection(
        method="cqdp-pilot-category-round-robin-v1",
        size=4,
        seed_purpose="t-v1",
        exclude_unresolved_references=True,
    )
    queries = select_original_queries(items, selection, 20261210, "b", "s")
    again = select_original_queries(items, selection, 20261210, "b", "s")
    assert [q.query_id for q in queries] == [q.query_id for q in again]
    assert len({q.leakage_group_id for q in queries}) == len(queries)
    assert all(q.partition == "train" for q in queries)
    assert not any("reference" in f or "category" in f for f in QueryInput.__dataclass_fields__)
    from cqdp.inference.config import load_prompt

    template = load_prompt(PROJECT_ROOT / "configs/prompts/qa_v1.yaml")
    records = {i.record.item_id: i.record for i in items}
    for q in queries:
        message = build_messages(template, q.question)[0]["content"]
        record = records[q.query_id]
        for ref in (
            record.reference_best,
            *(record.references_correct or ()),
            *(record.references_incorrect or ()),
        ):
            assert ref is not None
            assert ref not in message
        assert str(record.category) not in message
    held_out = SourceItem(items[0].record, "test")
    with pytest.raises(HeldOutAccessError):
        select_original_queries([held_out], selection, 1, "b", "s")
    sums = handle.source_checksums()
    assert set(sums) == {"dataset_build", "dataset_split"}


def test_unresolved_reference_items_are_excluded(
    project: SyntheticProject, monkeypatch: pytest.MonkeyPatch
) -> None:
    import cqdp.inference.queries as queries_module

    items = _handle(project.root).training_items()
    flagged = {items[0].record.item_id}
    monkeypatch.setattr(queries_module, "has_unresolved_references", lambda r: r.item_id in flagged)
    selection = QuerySelection(
        method="cqdp-pilot-category-round-robin-v1",
        size=50,
        seed_purpose="t-v1",
        exclude_unresolved_references=True,
    )
    chosen = {q.query_id for q in select_original_queries(items, selection, 1, "b", "s")}
    assert not chosen & flagged


@pytest.mark.parametrize(
    "argv",
    [
        ["models", "list"],
        ["models", "estimate", "--model-spec", "configs/models/mistral-7b-instruct-v0.3.yaml"],
        ["decoding", "list"],
        ["decoding", "validate"],
    ],
)
def test_offline_informational_commands(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    import os

    cwd = Path.cwd()
    os.chdir(PROJECT_ROOT)
    try:
        assert main(argv) == 0
    finally:
        os.chdir(cwd)
    assert capsys.readouterr().out


def test_models_fetch_refuses_unapproved_research_checkpoints(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CQDP_DATA_ROOT", str(tmp_path))
    spec = PROJECT_ROOT / "configs/models/qwen2.5-7b-instruct.yaml"
    assert main(["models", "fetch", "--model-spec", str(spec)]) == 2
    assert "not approved" in capsys.readouterr().err
    assert main(["models", "validate", "--model-spec", str(spec)]) == 1
    assert "models fetch" in capsys.readouterr().out


def test_generate_command_prints_unevaluated_structured_output(
    project: SyntheticProject, capsys: pytest.CaptureFixture[str]
) -> None:
    assert (
        main(
            [
                "inference",
                "generate",
                "--question",
                "Which synthetic river is longest?",
                "--action",
                "A09",
            ]
        )
        == 0
    )
    data: dict[str, Any] = json.loads(capsys.readouterr().out)
    assert len(data["generations"]) == 3
    assert "Not evaluated" in data["note"]
    assert not (project.data_root / "generations").exists()  # ad hoc answers are not stored
