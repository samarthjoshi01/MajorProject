"""Leakage validation on intentionally leaking SYNTHETIC splits, and guarded loading."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from conftest import SyntheticProject, make_record, synthetic_row, varied_questions
from cqdp.data.artifacts import ArtifactError
from cqdp.data.build import build_dataset
from cqdp.data.config import ReviewFile
from cqdp.data.leakage import LeakageError, check_split, require_passed
from cqdp.data.loading import FinalTestAccessError, load_partition, load_split
from cqdp.data.schema import ASSIGNMENT_SCHEMA, DatasetRecord, PartitionAssignment
from cqdp.data.split import run_split


def _assign(record: DatasetRecord, partition: str, **overrides: str) -> PartitionAssignment:
    data = {
        "schema_version": ASSIGNMENT_SCHEMA,
        "item_id": record.item_id,
        "family_id": record.family_id,
        "leakage_group_id": record.leakage_group_id,
        "partition": partition,
        **overrides,
    }
    return PartitionAssignment.model_validate(data)


def _failed(checks: list) -> set[str]:  # type: ignore[type-arg]
    return {c.name for c in checks if not c.passed}


def test_clean_split_passes_every_check() -> None:
    records = [make_record(i) for i in range(6)]
    assignments = [
        _assign(r, ["train", "calibration", "test"][i % 3]) for i, r in enumerate(records)
    ]
    checks = check_split(records, assignments)
    assert _failed(checks) == set()
    require_passed(checks)


def test_family_crossing_partitions_is_detected() -> None:
    a, b = make_record(1, family="shared", group="g1"), make_record(2, family="shared", group="g1")
    checks = check_split([a, b], [_assign(a, "train"), _assign(b, "test")])
    assert {"families_in_one_partition", "leakage_groups_in_one_partition"} <= _failed(checks)
    with pytest.raises(LeakageError, match="families_in_one_partition"):
        require_passed(checks)


def test_group_crossing_partitions_is_detected() -> None:
    a, b = make_record(1, family="f1", group="g"), make_record(2, family="f2", group="g")
    assert _failed(check_split([a, b], [_assign(a, "train"), _assign(b, "calibration")])) == {
        "leakage_groups_in_one_partition"
    }


def test_normalised_duplicates_crossing_partitions_are_detected() -> None:
    a = make_record(1, question="Is the Zorblax bird blue?")
    b = make_record(2, question="is the ZORBLAX  bird blue?")
    assert "normalized_duplicates_in_one_partition" in _failed(
        check_split([a, b], [_assign(a, "train"), _assign(b, "test")])
    )


def test_near_duplicate_candidates_crossing_partitions_are_detected() -> None:
    a, b = make_record(1), make_record(2)
    checks = check_split(
        [a, b], [_assign(a, "train"), _assign(b, "test")], [([a.item_id], [b.item_id])]
    )
    assert _failed(checks) == {"near_duplicate_candidates_in_one_partition"}


def test_missing_duplicate_and_unknown_assignments_are_detected() -> None:
    a, b, c = make_record(1), make_record(2), make_record(3)
    stranger = make_record(99)
    assignments = [_assign(a, "train"), _assign(a, "train"), _assign(stranger, "test")]
    failed = _failed(check_split([a, b, c], assignments))
    assert {
        "no_duplicate_item_assignments",
        "no_unknown_items_assigned",
        "every_item_assigned",
    } <= failed


def test_assignment_grouping_mismatch_and_family_split_across_groups() -> None:
    a = make_record(1, family="f", group="g1")
    b = make_record(2, family="f", group="g2")
    wrong = _assign(a, "train", family_id=make_record(5).family_id)
    failed = _failed(check_split([a, b], [wrong, _assign(b, "train")]))
    assert {"assignment_groupings_match_records", "families_within_one_group"} <= failed


def test_duplicate_record_ids_and_stale_normalisation_are_detected() -> None:
    a = make_record(1)
    stale = a.model_copy(update={"question_normalized": "something else"})
    failed = _failed(check_split([a, stale], [_assign(a, "train")]))
    assert {"record_item_ids_unique", "normalization_current"} <= failed


@pytest.fixture
def built(
    synthetic_project: Callable[..., SyntheticProject],
) -> tuple[SyntheticProject, Path, Path]:
    rows = [
        synthetic_row(q, category=f"Synthetic: {i % 3}") for i, q in enumerate(varied_questions(30))
    ]
    project = synthetic_project(rows)
    build = build_dataset(
        project.data_config, ReviewFile(schema_version=1), project.data_root, project.root
    )
    split = run_split(build.directory, project.split_config, project.data_root, project.root)
    return project, build.directory, split.directory


def test_load_partition_returns_only_requested_partitions(
    built: tuple[SyntheticProject, Path, Path],
) -> None:
    _, build_dir, split_dir = built
    _, assignments = load_split(split_dir)
    train = load_partition(build_dir, split_dir, ["train"])
    expected = {a.item_id for a in assignments if a.partition == "train"}
    assert {r.item_id for r in train} == expected
    both = load_partition(build_dir, split_dir, {"train", "calibration"})
    assert len(both) == sum(a.partition != "test" for a in assignments)


def test_final_test_partition_needs_explicit_permission(
    built: tuple[SyntheticProject, Path, Path],
) -> None:
    _, build_dir, split_dir = built
    with pytest.raises(FinalTestAccessError):
        load_partition(build_dir, split_dir, ["test"])
    with pytest.raises(FinalTestAccessError):
        load_partition(build_dir, split_dir, ["train", "test"])
    test = load_partition(build_dir, split_dir, ["test"], allow_final_test=True)
    assert test


def test_unknown_partition_names_are_rejected(built: tuple[SyntheticProject, Path, Path]) -> None:
    _, build_dir, split_dir = built
    with pytest.raises(ValueError, match="non-empty subset"):
        load_partition(build_dir, split_dir, ["development"])
    with pytest.raises(ValueError, match="non-empty subset"):
        load_partition(build_dir, split_dir, [])


def test_tampered_assignments_are_refused(built: tuple[SyntheticProject, Path, Path]) -> None:
    _, build_dir, split_dir = built
    path = split_dir / "assignments.jsonl"
    lines = path.read_bytes().splitlines(keepends=True)
    row = json.loads(lines[0])
    row["partition"] = "test" if row["partition"] != "test" else "train"
    lines[0] = (json.dumps(row) + "\n").encode()
    path.write_bytes(b"".join(lines))
    with pytest.raises(ArtifactError, match="checksum"):
        load_partition(build_dir, split_dir, ["train"])


def test_split_from_another_build_is_refused(
    built: tuple[SyntheticProject, Path, Path],
    tmp_path: Path,
    synthetic_project: Callable[..., SyntheticProject],
) -> None:
    _project, build_dir, split_dir = built
    manifest_path = split_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["deterministic"]["dataset_build"]["content_hash"] = "0" * 64
    from cqdp.hashing import hash_json

    body = {
        "kind": manifest["kind"],
        "artifact_id": manifest["artifact_id"],
        **manifest["deterministic"],
    }
    manifest["content_hash"] = hash_json(body)
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ArtifactError, match="was not made from"):
        load_partition(build_dir, split_dir, ["train"])
