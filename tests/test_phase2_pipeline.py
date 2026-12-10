"""End-to-end Phase 2 commands on a SYNTHETIC project (recorded parses, no network)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from conftest import SyntheticProject, make_record
from cqdp.cli import main
from cqdp.data.loading import load_partition
from cqdp.interventions.pipeline import (
    HeldOutAccessError,
    SourceItem,
    VariantIdCollisionError,
    _insert,
    require_training_scope,
    select_pilot,
    variant_id,
)
from cqdp.interventions.schema import VariantRecord
from phase2_support import PHASE2_QUESTIONS, make_phase2_project, phase2_args

pytest.importorskip("wordfreq")
pytest.importorskip("numpy")


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SyntheticProject:
    return make_phase2_project(tmp_path, monkeypatch)


def _run(*argv: str) -> int:
    return main(list(argv))


def _stage_all(sample: str = "train") -> None:
    for group, action in (
        ("interventions", "generate"),
        ("features", "extract"),
        ("interventions", "validate"),
    ):
        assert main(phase2_args(group, action, "--sample", sample)) == 0, (group, action)


def _sets(project: SyntheticProject) -> list[Path]:
    return sorted(p for p in (project.data_root / "interventions").glob("*/*/ivs_*") if p.is_dir())


def _records(set_dir: Path) -> list[VariantRecord]:
    out = []
    for name in ("primary_variants.jsonl", "secondary_variants.jsonl"):
        for line in (set_dir / name).read_bytes().splitlines():
            out.append(VariantRecord.model_validate_json(line))
    return out


def test_full_phase2_pipeline_is_training_only_and_prints_no_text(
    project: SyntheticProject, capsys: pytest.CaptureFixture[str]
) -> None:
    _stage_all()
    assert main(phase2_args("features", "validate", "--sample", "train")) == 0
    assert main(phase2_args("interventions", "report", "--sample", "train")) == 0
    out = capsys.readouterr()
    for question in PHASE2_QUESTIONS:
        assert question not in out.out + out.err
    assert "checks passed" in out.out
    (set_dir,) = _sets(project)
    records = _records(set_dir)
    train = load_partition(*_phase1_dirs(project), partitions=("train",))
    train_ids = {r.item_id for r in train}
    assert {r.item_id for r in records} == train_ids
    assert all(r.partition == "train" for r in records)
    groups = {r.item_id: r.leakage_group_id for r in train}
    assert all(groups[r.item_id] == r.leakage_group_id for r in records)
    secondary = (set_dir / "secondary_variants.jsonl").read_text(encoding="utf-8")
    primary = (set_dir / "primary_variants.jsonl").read_text(encoding="utf-8")
    assert "secondary_meaning_altering" not in primary
    assert all(
        json.loads(line)["reference_inheritance"] == "not_inherited"
        for line in secondary.splitlines()
    )
    report = next((project.data_root / "manifests" / "phase2").rglob("phase2_report.json"))
    text = report.read_text(encoding="utf-8")
    for question in PHASE2_QUESTIONS:
        assert question not in text
    assert json.loads(text)["human_audit"]["human_validated"] == 0


def _phase1_dirs(project: SyntheticProject) -> tuple[Path, Path]:
    build_dir = next(p for p in (project.data_root / "processed").rglob("build_*") if p.is_dir())
    split_dir = next(p for p in (project.data_root / "splits").rglob("split_*") if p.is_dir())
    return build_dir, split_dir


def test_rerunning_is_idempotent_and_tampering_is_detected(
    project: SyntheticProject, capsys: pytest.CaptureFixture[str]
) -> None:
    _stage_all("pilot")
    capsys.readouterr()
    _stage_all("pilot")
    assert capsys.readouterr().out.count("unchanged:") == 3
    (set_dir,) = _sets(project)
    target = set_dir / "primary_variants.jsonl"
    target.write_bytes(target.read_bytes().replace(b"Krell", b"Krall"))
    assert main(phase2_args("features", "validate", "--sample", "pilot")) == 1
    assert main(phase2_args("interventions", "generate", "--sample", "pilot")) == 1


def test_no_partition_option_and_held_out_access_is_refused(project: SyntheticProject) -> None:
    with pytest.raises(SystemExit):
        main(phase2_args("interventions", "generate", "--sample", "test"))
    with pytest.raises(SystemExit):
        main(phase2_args("interventions", "generate", "--partition", "test"))
    for partitions in (("test",), ("calibration",), ("train", "test")):
        with pytest.raises(HeldOutAccessError):
            require_training_scope(partitions)
    require_training_scope(("train",))


def test_stages_out_of_order_fail_clearly(
    project: SyntheticProject, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(phase2_args("features", "extract")) == 1
    assert "error" in capsys.readouterr().err


def test_variant_ids_follow_r4_and_collisions_are_refused() -> None:
    record = make_record(1)
    expected = variant_id(record, "MP01", 3, 0)
    assert expected.startswith("var_")
    assert expected != variant_id(record, "MP01", 2, 0)
    assert expected != variant_id(record, "MP02", 3, 0)
    assert expected != variant_id(record, "MP01", 3, 1)
    table: dict[str, str] = {}
    _insert(table, expected, "a")
    _insert(table, expected, "a")
    with pytest.raises(VariantIdCollisionError):
        _insert(table, expected, "b")


def test_pilot_selection_is_deterministic_and_one_per_group() -> None:
    items = [
        SourceItem(make_record(i, group=f"g{i // 2}", category=f"Synthetic: {i % 4}"), "train")
        for i in range(30)
    ]
    first = select_pilot(items, 10, seed=5)
    assert first == select_pilot(list(reversed(items)), 10, seed=5)
    assert len(first) == 10
    assert len({i.record.leakage_group_id for i in first}) == 10
    assert len({i.record.category for i in first}) == 4
    assert select_pilot(items, 10, seed=6) != first


def test_human_states_cannot_be_set_without_imported_annotations(project: SyntheticProject) -> None:
    _stage_all("pilot")
    (set_dir,) = _sets(project)
    record = next(
        r for r in _records(set_dir) if r.variant_id is not None and r.operator_id != "ORIGINAL"
    )
    with pytest.raises(ValueError, match="human validation states require"):
        VariantRecord.model_validate({**record.model_dump(), "validation_state": "human_validated"})
