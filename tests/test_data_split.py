"""Grouped, stratified splitting: determinism, integrity, proportions and feasibility.

Records are SYNTHETIC, built directly with conftest.make_record.
"""

from __future__ import annotations

import random
from collections import Counter
from typing import Any

import pytest

from conftest import make_record
from cqdp.data.config import SplitConfig
from cqdp.data.schema import DatasetRecord
from cqdp.data.split import (
    POOLED_STRATUM,
    SplitInfeasibleError,
    assign_partitions,
    group_strata,
    summarize_split,
)


def _config(**changes: Any) -> SplitConfig:
    base: dict[str, Any] = {
        "schema_version": 1,
        "name": "test",
        "seed": 11,
        "ratios": {"train": 0.6, "calibration": 0.2, "test": 0.2},
        "stratify_by": "category",
        "min_stratum_items": 10,
        "max_group_fraction": 0.05,
    }
    base.update(changes)
    return SplitConfig.model_validate(base)


def _records(n: int = 500, categories: int = 5) -> list[DatasetRecord]:
    records = []
    for i in range(n):
        family = f"f{i // 3}" if i % 7 == 0 else None  # some multi-item families
        records.append(make_record(i, category=f"cat{i % categories}", family=family, group=family))
    return records


def _partition_map(records: list[DatasetRecord], config: SplitConfig) -> dict[str, str]:
    return {a.item_id: a.partition for a in assign_partitions(records, config)}


def test_split_is_deterministic_and_order_independent() -> None:
    records = _records()
    config = _config()
    baseline = _partition_map(records, config)
    for seed in range(3):
        shuffled = records[:]
        random.Random(seed).shuffle(shuffled)
        assert _partition_map(shuffled, config) == baseline


def test_different_seeds_give_different_splits() -> None:
    records = _records()
    assert _partition_map(records, _config(seed=1)) != _partition_map(records, _config(seed=2))


def test_groups_and_families_are_never_split() -> None:
    records = []
    for i in range(300):
        records.append(make_record(i, family=f"fam{i // 4}", group=f"grp{i // 12}"))
    partition = _partition_map(records, _config(max_group_fraction=0.05))
    for key in ("family_id", "leakage_group_id"):
        seen: dict[str, set[str]] = {}
        for r in records:
            seen.setdefault(getattr(r, key), set()).add(partition[r.item_id])
        assert all(len(found) == 1 for found in seen.values())


def test_proportions_are_close_to_targets() -> None:
    records = _records(1000)
    counts = Counter(_partition_map(records, _config()).values())
    assert abs(counts["train"] / 1000 - 0.6) < 0.02
    assert abs(counts["calibration"] / 1000 - 0.2) < 0.02
    assert abs(counts["test"] / 1000 - 0.2) < 0.02


def test_category_stratification_within_large_categories() -> None:
    records = _records(1000, categories=4)
    partition = _partition_map(records, _config())
    for category in {r.category for r in records}:
        members = [r for r in records if r.category == category]
        share = sum(partition[r.item_id] == "test" for r in members) / len(members)
        assert abs(share - 0.2) < 0.03


def test_small_categories_are_pooled() -> None:
    records = _records(200, categories=2) + [
        make_record(1000 + i, category="tiny") for i in range(3)
    ]
    strata, totals, pooled = group_strata(records, _config(min_stratum_items=10))
    assert pooled == ["tiny"]
    assert totals[POOLED_STRATUM] == 3
    assert {strata[r.leakage_group_id] for r in records if r.category == "tiny"} == {POOLED_STRATUM}


def test_missing_category_and_unstratified_splits() -> None:
    records = [make_record(i, category=None) for i in range(50)]
    strata, _, _ = group_strata(records, _config(min_stratum_items=1))
    assert set(strata.values()) == {"<missing>"}
    strata, _, _ = group_strata(_records(50), _config(stratify_by=None))
    assert set(strata.values()) == {"<all items>"}
    assert len(assign_partitions(records, _config(stratify_by=None, max_group_fraction=0.5))) == 50


def test_multi_category_group_uses_majority_then_alphabetical() -> None:
    records = [
        make_record(1, category="b", group="g"),
        make_record(2, category="a", group="g"),
        make_record(3, category="b", group="h"),
        make_record(4, category="a", group="h"),
        make_record(5, category="a", group="h"),
    ]
    strata, _, _ = group_strata(records, _config(min_stratum_items=1))
    assert strata[records[0].leakage_group_id] == "a"  # tie -> alphabetical
    assert strata[records[2].leakage_group_id] == "a"  # majority


def test_oversized_group_makes_split_infeasible() -> None:
    records = [make_record(i, group="big") for i in range(10)] + _records(40)
    with pytest.raises(SplitInfeasibleError, match="max_group_fraction"):
        assign_partitions(records, _config(max_group_fraction=0.1))


def test_empty_input_is_infeasible() -> None:
    with pytest.raises(SplitInfeasibleError, match="no records"):
        assign_partitions([], _config())


def test_summary_counts_items_families_and_groups() -> None:
    records = _records(100)
    config = _config()
    assignments = assign_partitions(records, config)
    summary = summarize_split(records, assignments, config)
    assert sum(summary["counts"]["items"].values()) == 100
    assert sum(summary["counts"]["families"].values()) == len({r.family_id for r in records})
    assert sum(summary["counts"]["groups"].values()) == len({r.leakage_group_id for r in records})
    assert set(summary["category_by_partition"]) == {f"cat{i}" for i in range(5)}
    assert summary["targets"] == {"train": 0.6, "calibration": 0.2, "test": 0.2}
