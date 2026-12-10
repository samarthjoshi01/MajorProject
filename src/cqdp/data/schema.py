"""Typed records for Phase 1 artifacts.

Canonical dataset records, partition assignments and audit rows are separate
models stored in separate files, so one frozen dataset build can serve several
explicitly versioned split protocols. Field-level rules are documented in
``docs/data/dataset_schema.md``.

Fields that are ``None`` were not provided by the source; they are never filled
with invented values. Reference answers, categories, item types, source record
identifiers and dataset identity are provenance and evaluation data: they are
not policy features (decision R6).
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

RECORD_SCHEMA = "cqdp-dataset-record-v1"
ASSIGNMENT_SCHEMA = "cqdp-partition-assignment-v1"

Partition = Literal["train", "calibration", "test"]
PARTITIONS: tuple[Partition, ...] = ("train", "calibration", "test")
"""Global partitions in the approved order (P2). Development folds are
subdivisions of ``train``, not a fourth global partition."""


def _id_pattern(namespace: str) -> str:
    return rf"^{namespace}_[0-9a-f]{{16}}$"


ItemId = Annotated[str, Field(pattern=_id_pattern("item"))]
FamilyId = Annotated[str, Field(pattern=_id_pattern("fam"))]
GroupId = Annotated[str, Field(pattern=_id_pattern("grp"))]
ClusterId = Annotated[str, Field(pattern=_id_pattern("dup"))]
NonEmptyText = Annotated[str, Field(min_length=1)]
Name = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_.-]{0,63}$")]

_STRICT = ConfigDict(extra="forbid", frozen=True, strict=True)


class SourceRow(BaseModel):
    """One row exactly as read from the pinned source file, before any validation."""

    model_config = _STRICT

    source_record_id: NonEmptyText
    fields: dict[str, JsonValue]


class Rejection(BaseModel):
    """A quarantined source row and every reason it failed validation."""

    model_config = _STRICT

    source_record_id: NonEmptyText
    reasons: tuple[NonEmptyText, ...] = Field(min_length=1)


class RecordContent(BaseModel):
    """Validated content of one source row, as produced by a dataset adapter."""

    model_config = _STRICT

    question: NonEmptyText
    reference_best: NonEmptyText | None
    references_correct: tuple[NonEmptyText, ...] | None
    references_incorrect: tuple[NonEmptyText, ...] | None
    answer_aliases: tuple[NonEmptyText, ...] | None
    category: NonEmptyText | None
    item_type: NonEmptyText | None
    source_metadata: dict[str, str]
    review_flags: tuple[NonEmptyText, ...] = ()
    source_cleaning: tuple[NonEmptyText, ...] = ()


class DatasetRecord(BaseModel):
    """A canonical CQDP dataset item: provenance, original text, references and groupings."""

    model_config = _STRICT

    schema_version: Literal["cqdp-dataset-record-v1"]
    # Identity and provenance
    item_id: ItemId
    family_id: FamilyId
    leakage_group_id: GroupId
    dataset_name: Name
    dataset_config: Name
    dataset_source: NonEmptyText
    dataset_revision: Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]
    dataset_license: NonEmptyText
    source_split: Name
    source_record_id: NonEmptyText
    adapter_name: Name
    adapter_version: NonEmptyText
    # Question content: the original is preserved exactly
    question: NonEmptyText
    question_normalized: NonEmptyText
    normalization_version: NonEmptyText
    # Reference information (None: not provided by this source)
    reference_best: NonEmptyText | None
    references_correct: tuple[NonEmptyText, ...] | None
    references_incorrect: tuple[NonEmptyText, ...] | None
    answer_aliases: tuple[NonEmptyText, ...] | None
    # Metadata
    category: NonEmptyText | None
    item_type: NonEmptyText | None
    source_metadata: dict[str, str]
    # Deduplication and grouping
    dedup_cluster_id: ClusterId
    dedup_cluster_size: Annotated[int, Field(ge=1)]
    dedup_method: NonEmptyText
    family_size: Annotated[int, Field(ge=1)]
    leakage_group_size: Annotated[int, Field(ge=1)]
    review_flags: tuple[NonEmptyText, ...]
    source_cleaning: tuple[NonEmptyText, ...]

    @model_validator(mode="after")
    def _sizes_are_consistent(self) -> DatasetRecord:
        if not self.dedup_cluster_size <= self.family_size <= self.leakage_group_size:
            raise ValueError("expected dedup_cluster_size <= family_size <= leakage_group_size")
        return self


class PartitionAssignment(BaseModel):
    """The partition of one item under one split protocol, stored apart from the records."""

    model_config = _STRICT

    schema_version: Literal["cqdp-partition-assignment-v1"]
    item_id: ItemId
    family_id: FamilyId
    leakage_group_id: GroupId
    partition: Partition
