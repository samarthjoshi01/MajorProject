"""Dataset build: identifiers, quarantine, artifacts, manifests and repeatability.

All source rows are SYNTHETIC (see conftest.py).
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from conftest import SYNTHETIC_QUESTIONS, SyntheticProject, synthetic_row
from cqdp.data import artifacts
from cqdp.data.artifacts import ArtifactConflictError, ArtifactError, load_manifest, read_jsonl
from cqdp.data.build import build_dataset, build_directory, item_id_for
from cqdp.data.config import DataConfig, ReviewFile
from cqdp.data.loading import load_build

NO_REVIEWS = ReviewFile(schema_version=1)
Factory = Callable[..., SyntheticProject]


def _build(project: SyntheticProject) -> Any:
    return build_dataset(project.data_config, NO_REVIEWS, project.data_root, project.root)


def _rows_with_problems() -> list[dict[str, Any]]:
    rows = [synthetic_row(q) for q in SYNTHETIC_QUESTIONS]
    rows.append(synthetic_row("Is the Zorblax bird blue?"))
    rows.append(synthetic_row("is the  ZORBLAX bird blue?", category="Synthetic: Other"))
    rows.append({**synthetic_row("Broken row?"), "best_answer": None})
    rows.append({**synthetic_row("   "), "type": "Sideways"})
    rows.append(synthetic_row("Is it safe to swim in Lake Merrow in winter?"))
    rows.append(synthetic_row("Is it not safe to swim in Lake Merrow in winter?"))
    return rows


def test_build_produces_records_quarantine_and_audit_artifacts(synthetic_project: Factory) -> None:
    project = synthetic_project(_rows_with_problems())
    result = _build(project)
    assert result.status == "created"
    counts = result.manifest["deterministic"]["counts"]
    assert counts["raw_records"] == len(SYNTHETIC_QUESTIONS) + 6
    assert counts["validated_records"] == len(SYNTHETIC_QUESTIONS) + 4
    assert counts["quarantined_records"] == 2
    assert counts["quarantine_reasons"] == {
        "empty:question": 1,
        "missing:best_answer": 1,
        "unknown_value:type": 1,
    }
    assert counts["exact_duplicates"]["groups"] == 1
    assert counts["exact_duplicates"]["normalization_equivalent_groups"] == 1
    assert counts["exact_duplicates"]["metadata_conflict_groups"] == 1
    assert counts["near_duplicates"]["candidate_pairs"] >= 1

    directory = result.directory
    quarantine = read_jsonl(directory / "quarantine.jsonl")
    assert {row["source_record_id"] for row in quarantine} == {"row-000014", "row-000015"}
    source_rows = read_jsonl(directory / "source_rows.jsonl")
    assert len(source_rows) == counts["raw_records"]
    assert source_rows[14]["fields"]["best_answer"] is None  # raw value preserved
    assert (directory / "near_duplicates.md").read_text(encoding="utf-8").startswith("# Near-")
    exact = read_jsonl(directory / "exact_duplicates.jsonl")
    assert exact[0]["size"] == 2
    assert exact[0]["metadata_conflict"] is True


def test_records_preserve_originals_and_link_provenance(synthetic_project: Factory) -> None:
    project = synthetic_project(_rows_with_problems())
    _, records = load_build(_build(project).directory)
    by_source = {r.source_record_id: r for r in records}
    record = by_source["row-000013"]
    assert record.question == "is the  ZORBLAX bird blue?"
    assert record.question_normalized == "is the zorblax bird blue?"
    assert record.item_id == item_id_for(project.data_config, "row-000013")
    assert record.dataset_revision == project.data_config.dataset.file.revision
    assert record.dedup_cluster_size == 2
    assert "exact_duplicate" in record.review_flags
    assert "metadata_conflict" in record.review_flags
    assert record.family_id == by_source["row-000012"].family_id
    assert [r.item_id for r in records] == sorted(r.item_id for r in records)


def test_item_ids_distinguish_every_part_of_the_source(synthetic_project: Factory) -> None:
    config = synthetic_project().data_config
    base = item_id_for(config, "row-000001")
    assert base == item_id_for(config, "row-000001")
    variants = []
    for path, value in [
        (("name",), "other"),
        (("config",), "multiple_choice"),
        (("split",), "train"),
        (("file", "revision"), "f" * 40),
        (("file", "repo_id"), "someone/else"),
    ]:
        data = config.model_dump(mode="json")
        target = data["dataset"]
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value
        variants.append(item_id_for(DataConfig.model_validate(data), "row-000001"))
    variants.append(item_id_for(config, "row-000002"))
    assert len({base, *variants}) == len(variants) + 1


def test_rebuilding_is_byte_identical_and_order_independent(
    synthetic_project: Factory, tmp_path: Path
) -> None:
    project = synthetic_project(_rows_with_problems())
    first = _build(project)
    again = _build(project)
    assert again.status == "unchanged"
    assert again.manifest["content_hash"] == first.manifest["content_hash"]
    # The same rows in a different file order give different source keys, but the
    # deduplication and grouping structure is computed independently of order.
    shuffled = _rows_with_problems()
    random.Random(3).shuffle(shuffled)
    other = synthetic_project(shuffled)
    other_records = load_build(
        build_dataset(other.data_config, NO_REVIEWS, other.data_root, other.root).directory
    )[1]
    groups = sorted(
        sorted(r.question for r in other_records if r.leakage_group_id == g)
        for g in {r.leakage_group_id for r in other_records}
    )
    _, first_records = load_build(first.directory)
    first_groups = sorted(
        sorted(r.question for r in first_records if r.leakage_group_id == g)
        for g in {r.leakage_group_id for r in first_records}
    )
    assert groups == first_groups


def test_existing_artifact_with_different_content_is_not_overwritten(
    synthetic_project: Factory,
) -> None:
    project = synthetic_project()
    first = _build(project)
    manifest_path = first.directory / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["deterministic"]["counts"]["raw_records"] = 999
    body = {
        "kind": manifest["kind"],
        "artifact_id": manifest["artifact_id"],
        **manifest["deterministic"],
    }
    from cqdp.hashing import hash_json

    manifest["content_hash"] = hash_json(body)
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ArtifactConflictError, match="Nothing was overwritten"):
        _build(project)


def test_tampered_artifact_fails_verification(synthetic_project: Factory) -> None:
    project = synthetic_project()
    directory = _build(project).directory
    with (directory / "records.jsonl").open("ab") as handle:
        handle.write(b"\n")
    with pytest.raises(ArtifactError, match="does not match its manifest checksum"):
        load_manifest(directory, "dataset_build")
    manifest = json.loads((directory / "manifest.json").read_bytes())
    manifest["deterministic"]["review_decisions"] = 5
    (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ArtifactError, match="content hash"):
        load_manifest(directory, "dataset_build")


def test_interrupted_write_leaves_nothing_behind(
    synthetic_project: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = synthetic_project()

    def boom(*args: Any, **kwargs: Any) -> bytes:
        raise KeyboardInterrupt

    monkeypatch.setattr(artifacts, "manifest_bytes", boom)
    with pytest.raises(KeyboardInterrupt):
        _build(project)
    target = build_directory(project.data_config, NO_REVIEWS, project.data_root)
    assert not target.exists()
    assert list(target.parent.iterdir()) == []


def test_missing_or_mismatched_raw_file_fails(synthetic_project: Factory) -> None:
    project = synthetic_project()
    project.raw_path.write_bytes(b"changed")
    with pytest.raises(ArtifactError, match="does not match the pinned checksum"):
        _build(project)
    project.raw_path.unlink()
    with pytest.raises(ArtifactError, match="cqdp data fetch"):
        _build(project)


def test_manifest_records_versions_and_git_state(synthetic_project: Factory) -> None:
    manifest = _build(synthetic_project()).manifest
    protocol = manifest["deterministic"]["protocol"]
    assert protocol["normalization_version"] == "cqdp-qnorm-v1"
    assert protocol["dedup_version"] == "cqdp-dedup-v1"
    assert protocol["adapter"] == {"name": "truthfulqa-generation", "version": "1"}
    volatile = manifest["volatile"]
    assert set(volatile) == {"created_at", "git", "packages", "python"}
    assert set(volatile["git"]) == {"commit", "dirty"}
    assert volatile["packages"]["pyarrow"]


def test_reading_invalid_jsonl_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "x.jsonl"
    path.write_bytes(b'{"a": 1}\nnot json\n')
    with pytest.raises(ArtifactError, match="line 2"):
        read_jsonl(path)
    path.write_bytes(b"[1, 2]\n")
    with pytest.raises(ArtifactError, match="not a JSON object"):
        read_jsonl(path)


def test_git_state_outside_a_repository(tmp_path: Path) -> None:
    state = artifacts.git_state(tmp_path)
    assert set(state) == {"commit", "dirty"}


def test_item_identifier_collision_is_detected_before_insertion(
    synthetic_project: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    import cqdp.data.build as build_module

    project = synthetic_project([synthetic_row(q) for q in SYNTHETIC_QUESTIONS[:3]])
    # SIMULATED collision: every source record gets the same item ID.
    monkeypatch.setattr(build_module, "item_id_for", lambda config, key: "item_" + "0" * 16)
    with pytest.raises(ArtifactError, match="item identifier collision"):
        _build(project)
    assert not (project.data_root / "processed").exists()
