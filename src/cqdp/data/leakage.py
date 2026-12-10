"""Leakage and integrity checks for a dataset build and its split assignments.

Each check is independent and recomputes what it needs from the records rather
than trusting earlier stages; for example normalised duplicates are regrouped
from the question text. Any failed check makes the split unusable.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from cqdp.data.normalize import normalize_question
from cqdp.data.schema import PARTITIONS, DatasetRecord, PartitionAssignment


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    detail: str


class LeakageError(RuntimeError):
    """One or more leakage or integrity checks failed."""

    def __init__(self, failed: Sequence[Check]) -> None:
        names = ", ".join(check.name for check in failed)
        super().__init__(f"{len(failed)} leakage or integrity check(s) failed: {names}")
        self.failed = tuple(failed)


def _check(name: str, problems: Sequence[str], ok_detail: str) -> Check:
    if problems:
        shown = "; ".join(problems[:5]) + (
            f"; and {len(problems) - 5} more" if len(problems) > 5 else ""
        )
        return Check(name, False, f"{len(problems)} problem(s): {shown}")
    return Check(name, True, ok_detail)


def _crossing(keys_by_item: Mapping[str, str], partition_of: Mapping[str, str]) -> list[str]:
    """Keys (families, groups, ...) whose items appear in more than one partition."""
    partitions: dict[str, set[str]] = defaultdict(set)
    for item_id, key in keys_by_item.items():
        if item_id in partition_of:
            partitions[key].add(partition_of[item_id])
    return sorted(key for key, found in partitions.items() if len(found) > 1)


def check_split(
    records: Sequence[DatasetRecord],
    assignments: Sequence[PartitionAssignment],
    candidate_pairs: Iterable[tuple[Sequence[str], Sequence[str]]] = (),
) -> list[Check]:
    """Run every structural leakage check; return all results (passed or not)."""
    checks: list[Check] = []
    record_ids = [r.item_id for r in records]
    known = set(record_ids)
    duplicates_in_records = sorted({i for i in record_ids if record_ids.count(i) > 1})
    checks.append(_check("record_item_ids_unique", duplicates_in_records, f"{len(known)} unique"))

    assigned_ids = [a.item_id for a in assignments]
    seen: set[str] = set()
    repeated = sorted({i for i in assigned_ids if i in seen or seen.add(i)})  # type: ignore[func-returns-value]
    checks.append(
        _check("no_duplicate_item_assignments", repeated, f"{len(assigned_ids)} assignments")
    )
    unknown = sorted(set(assigned_ids) - known)
    checks.append(_check("no_unknown_items_assigned", unknown, "all assigned items exist"))
    missing = sorted(known - set(assigned_ids))
    checks.append(_check("every_item_assigned", missing, "every record has an assignment"))
    invalid = sorted(a.item_id for a in assignments if a.partition not in PARTITIONS)
    checks.append(_check("partitions_valid", invalid, f"partitions are {', '.join(PARTITIONS)}"))

    by_id = {r.item_id: r for r in records}
    mismatched = sorted(
        a.item_id
        for a in assignments
        if a.item_id in by_id
        and (a.family_id, a.leakage_group_id)
        != (by_id[a.item_id].family_id, by_id[a.item_id].leakage_group_id)
    )
    checks.append(
        _check("assignment_groupings_match_records", mismatched, "family and group IDs agree")
    )

    partition_of = {a.item_id: a.partition for a in assignments}
    family_of = {r.item_id: r.family_id for r in records}
    group_of = {r.item_id: r.leakage_group_id for r in records}
    checks.append(
        _check("families_in_one_partition", _crossing(family_of, partition_of), "no family crosses")
    )
    checks.append(
        _check(
            "leakage_groups_in_one_partition", _crossing(group_of, partition_of), "no group crosses"
        )
    )
    groups_per_family: dict[str, set[str]] = defaultdict(set)
    for r in records:
        groups_per_family[r.family_id].add(r.leakage_group_id)
    split_families = sorted(f for f, g in groups_per_family.items() if len(g) > 1)
    checks.append(_check("families_within_one_group", split_families, "each family has one group"))

    stale = sorted(
        r.item_id for r in records if normalize_question(r.question) != r.question_normalized
    )
    checks.append(_check("normalization_current", stale, "stored normalised text is current"))
    normalized_of = {r.item_id: normalize_question(r.question) for r in records}
    checks.append(
        _check(
            "normalized_duplicates_in_one_partition",
            _crossing(normalized_of, partition_of),
            "no normalised question crosses partitions",
        )
    )

    crossing_pairs = []
    pair_count = 0
    for side_a, side_b in candidate_pairs:
        pair_count += 1
        found = {partition_of.get(i) for i in (*side_a, *side_b)}
        if len(found) > 1:
            crossing_pairs.append(f"{side_a[0]}~{side_b[0]}")
    checks.append(
        _check(
            "near_duplicate_candidates_in_one_partition",
            sorted(crossing_pairs),
            f"{pair_count} candidate pair(s) co-located",
        )
    )
    return checks


def require_passed(checks: Sequence[Check]) -> None:
    failed = [check for check in checks if not check.passed]
    if failed:
        raise LeakageError(failed)
