"""Verified, partition-aware loading of Phase 1 artifacts.

Later stages should read data through :func:`load_partition`. It verifies every
checksum, confirms the split belongs to the build, reruns the leakage checks and
returns only the requested partitions. Reading the final test partition needs
``allow_final_test=True``, so test items cannot be consumed by accident during
development. This is a workflow safeguard: TruthfulQA is public, and nothing
here makes its questions inaccessible.
"""

from __future__ import annotations

from collections.abc import Collection
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from cqdp.data.artifacts import ArtifactError, load_manifest, read_jsonl
from cqdp.data.leakage import check_split, require_passed
from cqdp.data.schema import PARTITIONS, DatasetRecord, PartitionAssignment

BUILD_KIND = "dataset_build"
SPLIT_KIND = "split"


class FinalTestAccessError(PermissionError):
    """The final test partition was requested without explicit permission."""


def _load_models(path: Path, model: type[Any]) -> list[Any]:
    rows = []
    with path.open("rb") as handle:
        for number, line in enumerate(handle, start=1):
            try:
                rows.append(model.model_validate_json(line))
            except ValidationError:
                raise ArtifactError(
                    f"{path.name}: line {number} is not a valid {model.__name__}"
                ) from None
    return rows


def load_build(build_dir: Path) -> tuple[dict[str, Any], list[DatasetRecord]]:
    """Verify a build's manifest and checksums, then load its canonical records."""
    manifest = load_manifest(build_dir, BUILD_KIND)
    records: list[DatasetRecord] = _load_models(build_dir / "records.jsonl", DatasetRecord)
    return manifest, records


def load_split(split_dir: Path) -> tuple[dict[str, Any], list[PartitionAssignment]]:
    """Verify a split's manifest and checksums, then load its assignments."""
    manifest = load_manifest(split_dir, SPLIT_KIND)
    assignments: list[PartitionAssignment] = _load_models(
        split_dir / "assignments.jsonl", PartitionAssignment
    )
    return manifest, assignments


def load_candidate_pairs(build_dir: Path) -> list[tuple[list[str], list[str]]]:
    """Item IDs on each side of every near-duplicate candidate pair in a build."""
    return [
        (list(row["item_ids_a"]), list(row["item_ids_b"]))
        for row in read_jsonl(build_dir / "near_duplicates.jsonl")
    ]


def load_partition(
    build_dir: Path,
    split_dir: Path,
    partitions: Collection[str],
    *,
    allow_final_test: bool = False,
) -> list[DatasetRecord]:
    """Return the records of the requested partitions after full verification."""
    requested = set(partitions)
    unknown = sorted(requested - set(PARTITIONS))
    if unknown or not requested:
        raise ValueError(f"partitions must be a non-empty subset of {PARTITIONS}, got {unknown}")
    if "test" in requested and not allow_final_test:
        raise FinalTestAccessError(
            "the final test partition is reserved for the frozen final evaluation; "
            "pass allow_final_test=True only for that evaluation"
        )
    build_manifest, records = load_build(build_dir)
    split_manifest, assignments = load_split(split_dir)
    if (
        split_manifest["deterministic"]["dataset_build"]["content_hash"]
        != build_manifest["content_hash"]
    ):
        raise ArtifactError(f"{split_dir} was not made from {build_dir}")
    require_passed(check_split(records, assignments, load_candidate_pairs(build_dir)))
    keep = {a.item_id for a in assignments if a.partition in requested}
    return [r for r in records if r.item_id in keep]
