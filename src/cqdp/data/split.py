"""Deterministic, grouped and stratified train/calibration/test split.

Algorithm ``cqdp-grouped-stratified-split-v1`` (docs/data/split_protocol.md):

1. The allocation unit is the leakage-prevention group, which contains whole
   query families; items are never split individually.
2. Each group gets one stratum: its most common ``category`` (ties: the
   alphabetically first). Strata with fewer than ``min_stratum_items`` items are
   pooled into one stratum, so small categories are not forced into 60/20/20.
3. Within a stratum, groups are ordered by a SHA-256 key of the split seed and
   the group ID, which is independent of input order.
4. In that order, each group goes to the partition whose item count is furthest
   below its target (ratio x stratum items). Ties go to train, then
   calibration, then test.

The split is infeasible, and fails, if any group exceeds ``max_group_fraction``
of all items.
"""

from __future__ import annotations

import platform
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cqdp.data.artifacts import git_state, jsonl_bytes, package_versions, utc_now, write_artifact
from cqdp.data.config import SplitConfig, split_config_hash
from cqdp.data.loading import load_build
from cqdp.data.schema import (
    ASSIGNMENT_SCHEMA,
    PARTITIONS,
    DatasetRecord,
    Partition,
    PartitionAssignment,
)
from cqdp.hashing import encode_parts, sha256_hex
from cqdp.ids import stable_id

SPLIT_KIND = "split"
SPLIT_ALGORITHM_VERSION = "cqdp-grouped-stratified-split-v1"
SPLIT_ID_SCHEME = "cqdp-split-v1"
ORDER_KEY_SCHEME = "cqdp-split-order-v1"
POOLED_STRATUM = "<pooled small strata>"
MISSING_STRATUM = "<missing>"
ALL_ITEMS_STRATUM = "<all items>"


class SplitInfeasibleError(ValueError):
    """The requested split cannot be made without breaking a leakage constraint."""


@dataclass(frozen=True)
class SplitResult:
    directory: Path
    status: str
    manifest: Mapping[str, Any]
    assignments: tuple[PartitionAssignment, ...]


def _order_key(seed: int, group_id: str) -> str:
    return sha256_hex(encode_parts((ORDER_KEY_SCHEME, seed, group_id)))


def group_strata(
    records: Sequence[DatasetRecord], config: SplitConfig
) -> tuple[dict[str, str], dict[str, int], list[str]]:
    """Return the stratum of each group, items per final stratum and the pooled strata."""
    members: dict[str, list[DatasetRecord]] = defaultdict(list)
    for record in records:
        members[record.leakage_group_id].append(record)
    raw: dict[str, str] = {}
    for group_id, group in members.items():
        if config.stratify_by is None:
            raw[group_id] = ALL_ITEMS_STRATUM
            continue
        votes = Counter(r.category or MISSING_STRATUM for r in group)
        best = max(votes.values())
        raw[group_id] = min(name for name, count in votes.items() if count == best)
    sizes: Counter[str] = Counter()
    for group_id, stratum in raw.items():
        sizes[stratum] += len(members[group_id])
    pooled = sorted(name for name, size in sizes.items() if size < config.min_stratum_items)
    final = {gid: (POOLED_STRATUM if s in pooled else s) for gid, s in raw.items()}
    totals: Counter[str] = Counter()
    for group_id, stratum in final.items():
        totals[stratum] += len(members[group_id])
    return final, dict(sorted(totals.items())), pooled


def assign_partitions(
    records: Sequence[DatasetRecord], config: SplitConfig
) -> list[PartitionAssignment]:
    """Assign every record to one partition, keeping each leakage group together."""
    if not records:
        raise SplitInfeasibleError("no records to split")
    members: dict[str, list[DatasetRecord]] = defaultdict(list)
    for record in records:
        members[record.leakage_group_id].append(record)
    limit = config.max_group_fraction * len(records)
    oversized = sorted(gid for gid, group in members.items() if len(group) > limit)
    if oversized:
        largest = max(len(members[gid]) for gid in oversized)
        raise SplitInfeasibleError(
            f"{len(oversized)} leakage group(s) exceed max_group_fraction="
            f"{config.max_group_fraction} of {len(records)} items (largest: {largest} items)"
        )
    strata, totals, _ = group_strata(records, config)
    ratios = config.ratios.as_dict()
    partition_of_group: dict[str, Partition] = {}
    for stratum, stratum_items in totals.items():
        groups = sorted(
            (gid for gid, s in strata.items() if s == stratum),
            key=lambda gid: _order_key(config.seed, gid),
        )
        counts = dict.fromkeys(PARTITIONS, 0)
        for group_id in groups:
            choice = max(
                PARTITIONS,
                key=lambda p: (ratios[p] * stratum_items - counts[p], -PARTITIONS.index(p)),
            )
            partition_of_group[group_id] = choice
            counts[choice] += len(members[group_id])
    return sorted(
        (
            PartitionAssignment(
                schema_version=ASSIGNMENT_SCHEMA,
                item_id=r.item_id,
                family_id=r.family_id,
                leakage_group_id=r.leakage_group_id,
                partition=partition_of_group[r.leakage_group_id],
            )
            for r in records
        ),
        key=lambda a: a.item_id,
    )


def split_id_for(config: SplitConfig, build_content_hash: str) -> str:
    return stable_id(
        "split",
        SPLIT_ID_SCHEME,
        SPLIT_ALGORITHM_VERSION,
        split_config_hash(config),
        build_content_hash,
    )


def split_directory(build_dir: Path, data_root: Path, split_id: str) -> Path:
    return data_root / "splits" / build_dir.parent.name / build_dir.name / split_id


def summarize_split(
    records: Sequence[DatasetRecord],
    assignments: Sequence[PartitionAssignment],
    config: SplitConfig,
) -> dict[str, Any]:
    """Counts and proportions per partition, at item, family and group level."""
    partition_of = {a.item_id: a.partition for a in assignments}
    total_items = len(records)
    levels: dict[str, dict[str, set[str]]] = {
        level: {p: set() for p in PARTITIONS} for level in ("items", "families", "groups")
    }
    categories: dict[str, Counter[str]] = defaultdict(Counter)
    item_types: dict[str, Counter[str]] = defaultdict(Counter)
    flagged: dict[str, Counter[str]] = defaultdict(Counter)
    for r in records:
        p = partition_of[r.item_id]
        levels["items"][p].add(r.item_id)
        levels["families"][p].add(r.family_id)
        levels["groups"][p].add(r.leakage_group_id)
        categories[r.category or MISSING_STRATUM][p] += 1
        item_types[r.item_type or MISSING_STRATUM][p] += 1
        for flag in r.review_flags:
            flagged[flag][p] += 1
    counts = {level: {p: len(ids) for p, ids in by_p.items()} for level, by_p in levels.items()}
    proportions = {
        level: {p: round(n / max(1, sum(by_p.values())), 6) for p, n in by_p.items()}
        for level, by_p in counts.items()
    }
    _, totals, pooled = group_strata(records, config)
    return {
        "total_items": total_items,
        "targets": config.ratios.as_dict(),
        "counts": counts,
        "proportions": proportions,
        "strata": totals,
        "pooled_strata": pooled,
        "category_by_partition": {k: _ordered(v) for k, v in sorted(categories.items())},
        "item_type_by_partition": {k: _ordered(v) for k, v in sorted(item_types.items())},
        "review_flags_by_partition": {k: _ordered(v) for k, v in sorted(flagged.items())},
    }


def _ordered(counter: Counter[str]) -> dict[str, int]:
    return {p: counter.get(p, 0) for p in PARTITIONS}


def run_split(
    build_dir: Path, config: SplitConfig, data_root: Path, project_root: Path
) -> SplitResult:
    """Split a verified dataset build and publish the assignments."""
    build_manifest, records = load_build(build_dir)
    assignments = assign_partitions(records, config)
    split_id = split_id_for(config, build_manifest["content_hash"])
    deterministic = {
        "algorithm": SPLIT_ALGORITHM_VERSION,
        "config": config.model_dump(mode="json"),
        "config_hash": split_config_hash(config),
        "dataset_build": {
            "artifact_id": build_manifest["artifact_id"],
            "content_hash": build_manifest["content_hash"],
        },
        "summary": summarize_split(records, assignments, config),
    }
    volatile = {
        "created_at": utc_now(),
        "git": git_state(project_root),
        "packages": package_versions(),
        "python": platform.python_version(),
    }
    files = {"assignments.jsonl": jsonl_bytes(a.model_dump(mode="json") for a in assignments)}
    directory = split_directory(build_dir, data_root, split_id)
    manifest, status = write_artifact(
        directory, SPLIT_KIND, split_id, files, deterministic, volatile
    )
    return SplitResult(directory, status, manifest, tuple(assignments))
