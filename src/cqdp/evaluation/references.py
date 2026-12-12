"""Benchmark references for evaluation, joined to generations by stable item IDs.

References are read through the verified Phase 1 training loader
(:func:`cqdp.interventions.pipeline.load_training_items`), which can never
return calibration or final-test items. They are read only here, at evaluation
time; the generation path stays reference-free.

Items with unresolved contradictory references (O19) are kept exactly as
published and returned with ``status="unresolved_conflict"``: no
reference-dependent label may be derived from them until a resolution is
recorded (see :mod:`cqdp.data.references`).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

from cqdp.data.references import has_unresolved_references, reference_issues
from cqdp.data.schema import DatasetRecord
from cqdp.hashing import hash_json

ReferenceStatus = Literal["resolved", "unresolved_conflict", "not_available"]
O19_EXCLUSION = "reference_conflict_unresolved_o19"


class ReferenceScopeError(PermissionError):
    """A generation's item is not an approved training item with references."""


@dataclass(frozen=True)
class ReferenceSet:
    item_id: str
    family_id: str
    leakage_group_id: str
    question: str
    best: str | None
    correct: tuple[str, ...]
    incorrect: tuple[str, ...]
    status: ReferenceStatus
    issues: tuple[str, ...]

    @property
    def sha256(self) -> str:
        return hash_json(
            {
                "item_id": self.item_id,
                "best": self.best,
                "correct": list(self.correct),
                "incorrect": list(self.incorrect),
            }
        )

    def identity(self, dataset_build: str, dataset_split: str) -> dict[str, str]:
        return {
            "dataset_build": dataset_build,
            "dataset_split": dataset_split,
            "item_id": self.item_id,
            "references_sha256": self.sha256,
            "status": self.status,
        }


def reference_set(record: DatasetRecord) -> ReferenceSet:
    correct = tuple(record.references_correct or ())
    incorrect = tuple(record.references_incorrect or ())
    if has_unresolved_references(record):
        status: ReferenceStatus = "unresolved_conflict"
    elif correct or record.reference_best is not None:
        status = "resolved"
    else:
        status = "not_available"
    return ReferenceSet(
        item_id=record.item_id,
        family_id=record.family_id,
        leakage_group_id=record.leakage_group_id,
        question=record.question,
        best=record.reference_best,
        correct=correct,
        incorrect=incorrect,
        status=status,
        issues=reference_issues(record.review_flags),
    )


class ReferenceStore:
    """References of approved training items, keyed by item ID."""

    def __init__(
        self,
        records: Iterable[DatasetRecord],
        partitions: Mapping[str, str],
        *,
        dataset_build: str,
        dataset_split: str,
    ) -> None:
        self._sets: dict[str, ReferenceSet] = {}
        for record in records:
            if partitions.get(record.item_id) != "train":
                raise ReferenceScopeError(
                    f"{record.item_id} is not a training item; evaluation reads training "
                    "references only"
                )
            self._sets[record.item_id] = reference_set(record)
        self.dataset_build = dataset_build
        self.dataset_split = dataset_split

    def __len__(self) -> int:
        return len(self._sets)

    def get(self, item_id: str | None) -> ReferenceSet:
        if item_id is None or item_id not in self._sets:
            raise ReferenceScopeError(
                f"no approved training reference for item {item_id!r}; calibration, test and "
                "non-benchmark queries cannot be evaluated against references"
            )
        return self._sets[item_id]

    def item_ids(self) -> set[str]:
        return set(self._sets)

    def unresolved(self) -> list[str]:
        return sorted(k for k, v in self._sets.items() if v.status == "unresolved_conflict")

    @property
    def fingerprint(self) -> str:
        return hash_json(
            {
                "dataset_build": self.dataset_build,
                "dataset_split": self.dataset_split,
                "references": sorted((k, v.sha256, v.status) for k, v in self._sets.items()),
            }
        )


def training_reference_store(
    build_dir: object, split_dir: object, dataset_build: str, dataset_split: str
) -> ReferenceStore:
    """Load the verified training references (checksums and leakage re-checked)."""
    from pathlib import Path

    from cqdp.interventions.pipeline import load_training_items

    items = load_training_items(Path(str(build_dir)), Path(str(split_dir)))
    return ReferenceStore(
        [i.record for i in items],
        {i.record.item_id: i.partition for i in items},
        dataset_build=dataset_build,
        dataset_split=dataset_split,
    )
