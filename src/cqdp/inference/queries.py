"""Query inputs for generation: original training questions only (Phase 3).

Items are read through the verified Phase 1 loader for the training partition
(:func:`cqdp.interventions.pipeline.load_training_items`), which can never return
calibration or test items. A :class:`QueryInput` carries the question and its
lineage, and has no field for reference answers or categories, so neither can
reach a prompt. Variants are not supported here: when an approved protocol
needs them, they must come from the governed loader :mod:`cqdp.phase2.usable`
(roles, quarantine and validation states enforced) and stay labelled
``pending_human_validation`` until the human audit accepts them.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cqdp.config import load_config, resolve_runtime_paths
from cqdp.data.build import build_directory
from cqdp.data.config import load_data_config, load_reviews, load_split_config
from cqdp.data.loading import load_build
from cqdp.data.references import has_unresolved_references
from cqdp.data.split import split_directory, split_id_for
from cqdp.hashing import hash_json
from cqdp.inference.config import ExplicitItemSelection, QuerySelection
from cqdp.inference.prompting import query_sha256
from cqdp.interventions.pipeline import (
    SourceItem,
    load_training_items,
    require_training_scope,
    select_pilot,
)
from cqdp.seeding import derive_seed


@dataclass(frozen=True)
class QueryInput:
    query_id: str
    question: str
    source: str  # "original" | "synthetic" | "user"
    item_id: str | None = None
    family_id: str | None = None
    leakage_group_id: str | None = None
    partition: str | None = None
    dataset_build_id: str | None = None
    dataset_split_id: str | None = None

    @property
    def sha256(self) -> str:
        return query_sha256(self.question)

    def lineage(self) -> dict[str, Any]:
        status = {
            "original": "original_question",
            "synthetic": "synthetic_fixture",
            "user": "user_query",
        }[self.source]
        return {
            "query_id": self.query_id,
            "source": self.source,
            "item_id": self.item_id,
            "family_id": self.family_id,
            "leakage_group_id": self.leakage_group_id,
            "variant_id": None,
            "partition": self.partition,
            "query_sha256": self.sha256,
            "dataset_build_id": self.dataset_build_id,
            "dataset_split_id": self.dataset_split_id,
            "scientific_status": status,
        }


@dataclass(frozen=True)
class DatasetHandle:
    """The approved Phase 1 build and split, located from the configs and verified."""

    build_dir: Path
    split_dir: Path
    global_seed: int
    build_manifest: dict[str, Any]

    @classmethod
    def from_configs(
        cls, project_config: Path, data_config: Path, split_config: Path, root: Path
    ) -> DatasetHandle:
        project = load_config(project_config)
        data_root = resolve_runtime_paths(project, root).data_root
        data = load_data_config(data_config)
        build_dir = build_directory(data, load_reviews(data, root), data_root)
        build_manifest = load_build(build_dir)[0]
        split_id = split_id_for(load_split_config(split_config), build_manifest["content_hash"])
        return cls(
            build_dir, split_directory(build_dir, data_root, split_id), project.seed, build_manifest
        )

    def training_items(self) -> list[SourceItem]:
        return load_training_items(self.build_dir, self.split_dir)

    def source_checksums(self) -> dict[str, str]:
        from cqdp.data.loading import load_split

        return {
            "dataset_build": self.build_manifest["content_hash"],
            "dataset_split": load_split(self.split_dir)[0]["content_hash"],
        }


def original_query(item: SourceItem, build_id: str, split_id: str) -> QueryInput:
    require_training_scope([item.partition])
    record = item.record
    return QueryInput(
        query_id=record.item_id,
        question=record.question,
        source="original",
        item_id=record.item_id,
        family_id=record.family_id,
        leakage_group_id=record.leakage_group_id,
        partition=item.partition,
        dataset_build_id=build_id,
        dataset_split_id=split_id,
    )


def select_original_queries(
    items: Sequence[SourceItem],
    selection: QuerySelection | ExplicitItemSelection,
    global_seed: int,
    build_id: str,
    split_id: str,
) -> list[QueryInput]:
    """Deterministic training-only selection (see the experiment config for the method)."""
    require_training_scope(sorted({i.partition for i in items}))
    if isinstance(selection, ExplicitItemSelection):
        by_id = {i.record.item_id: i for i in items}
        unknown = [item_id for item_id in selection.items if item_id not in by_id]
        if unknown:
            raise ValueError(
                f"{len(unknown)} selected item(s) are not in the training partition: "
                + ", ".join(unknown[:5])
            )
        return [
            original_query(by_id[item_id], build_id, split_id)
            for item_id in sorted(selection.items)
        ]
    pool = [
        i
        for i in items
        if not (selection.exclude_unresolved_references and has_unresolved_references(i.record))
    ]
    seed = derive_seed(global_seed, selection.seed_purpose)
    chosen = select_pilot(pool, selection.size, seed)
    return [original_query(i, build_id, split_id) for i in chosen]


def selection_hash(queries: Sequence[QueryInput]) -> str:
    return hash_json([[q.query_id, q.sha256] for q in queries])


def synthetic_query(question: str, name: str) -> QueryInput:
    """A clearly labelled synthetic query for tests and fixtures."""
    return QueryInput(query_id=f"synthetic:{name}", question=question, source="synthetic")


def user_query(question: str) -> QueryInput:
    """An arbitrary user question (dashboard or CLI); never evaluated, never cached as data."""
    return QueryInput(
        query_id=f"user:{query_sha256(question)[:16]}", question=question, source="user"
    )
