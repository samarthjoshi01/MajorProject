"""Exact and near-duplicate detection, query families and leakage-prevention groups.

Workflow (see docs/data/deduplication.md):

1. **Exact duplicates.** Items with the same normalised question form one
   deduplication cluster. Clusters are confirmed duplicates and always share a
   family. Reference and metadata conflicts inside a cluster are flagged.
2. **Candidate discovery.** Every pair of clusters is compared by character
   n-gram Jaccard similarity of the normalised question; pairs at or above the
   configured threshold become near-duplicate candidates.
3. **Candidate validation.** Each candidate is checked for differences in
   meaning-bearing tokens (negation, quantity, date, entity, comparison,
   quantifier, mathematical symbol, question mark). This can show that two
   questions differ; it can never show that they are the same.
4. **Confirmed family assignment.** Only exact duplicates and pairs a reviewer
   marked ``same_question`` are merged into one family. Nothing is merged
   automatically on similarity, so A~B and B~C never imply A=C. Reviewed
   ``same_question`` decisions do compose (A=B and B=C put A, B and C in one
   family), so a ``distinct`` decision between any two items that such a chain
   would join is a contradiction and stops the build.
5. **Leakage groups.** Every candidate pair, resolved or not, is kept in the
   same partition: families linked by candidate edges form one leakage group.
   Unlike family merging, this closure is transitive on purpose, because
   co-location constraints compose. Group size is capped by configuration.
"""

from __future__ import annotations

import itertools
from collections import defaultdict, deque
from collections.abc import Iterable, Mapping, MutableMapping, Sequence
from dataclasses import dataclass, field, replace

from cqdp.data.config import NearDuplicateConfig, ReviewFile
from cqdp.data.normalize import (
    char_ngrams,
    jaccard,
    meaning_differences,
    meaning_features,
    normalize_question,
    tokenize,
)
from cqdp.ids import stable_id

DEDUP_VERSION = "cqdp-dedup-v1"
CLUSTER_ID_SCHEME = "cqdp-dedup-cluster-v1"
FAMILY_ID_SCHEME = "cqdp-family-v1"
GROUP_ID_SCHEME = "cqdp-leakage-group-v1"
PAIR_ID_SCHEME = "cqdp-near-duplicate-pair-v1"


class DeduplicationError(ValueError):
    """Deduplication inputs or review decisions are inconsistent, or limits are exceeded."""


def _insert_unique(
    mapping: MutableMapping[str, tuple[str, ...]], key: str, members: tuple[str, ...], kind: str
) -> None:
    """Insert ``key`` only if it is new, so an identifier collision can never overwrite an entry.

    Identifiers are 64-bit truncations of SHA-256, so a collision is very
    unlikely, but a silent overwrite would merge or lose groupings without trace.
    """
    existing = mapping.get(key)
    if existing is not None and existing != members:
        raise DeduplicationError(
            f"{kind} identifier collision: {key} was derived for two different member sets "
            f"({len(existing)} and {len(members)} members); change the identifier scheme"
        )
    if existing is not None:
        raise DeduplicationError(f"{kind} identifier {key} was derived twice for one member set")
    mapping[key] = members


@dataclass(frozen=True)
class DedupItem:
    """The fields of one validated item that deduplication looks at."""

    item_id: str
    question: str
    question_normalized: str
    references: tuple[object, ...]
    metadata: tuple[object, ...]


@dataclass(frozen=True)
class ExactCluster:
    cluster_id: str
    item_ids: tuple[str, ...]
    question_normalized: str
    representative: str  # original question of the first item by item_id
    tier: str  # "singleton", "identical_original" or "normalization_equivalent"
    reference_conflict: bool
    metadata_conflict: bool


@dataclass(frozen=True)
class Candidate:
    pair_id: str
    cluster_a: str
    cluster_b: str
    char_ngram_jaccard: float
    token_jaccard: float
    meaning_differences: tuple[str, ...]
    tokens_only_a: tuple[str, ...]
    tokens_only_b: tuple[str, ...]
    review_decision: str | None = None
    review_rationale: str | None = None

    @property
    def auto_status(self) -> str:
        if self.meaning_differences:
            return "meaning_difference_detected"
        return "no_meaning_difference_detected"

    @property
    def resolution(self) -> str:
        if self.review_decision == "same_question":
            return "confirmed_same_question"
        if self.review_decision == "distinct":
            return "confirmed_distinct"
        return "unresolved"


@dataclass(frozen=True)
class DedupResult:
    clusters: tuple[ExactCluster, ...]
    candidates: tuple[Candidate, ...]
    family_of_item: Mapping[str, str]
    group_of_item: Mapping[str, str]
    family_members: Mapping[str, tuple[str, ...]]
    group_members: Mapping[str, tuple[str, ...]]
    cluster_of_item: Mapping[str, str]
    manual_decisions: tuple[tuple[str, str, str], ...]
    sensitivity: Mapping[str, int] = field(default_factory=dict)


class _UnionFind:
    """Union-find whose representatives are the smallest key, so results are order-free."""

    def __init__(self, keys: Iterable[str]) -> None:
        self._parent = {key: key for key in keys}

    def find(self, key: str) -> str:
        root = key
        while self._parent[root] != root:
            root = self._parent[root]
        while self._parent[key] != root:
            self._parent[key], key = root, self._parent[key]
        return root

    def union(self, first: str, second: str) -> None:
        a, b = self.find(first), self.find(second)
        if a != b:
            self._parent[max(a, b)] = min(a, b)

    def groups(self) -> list[tuple[str, ...]]:
        members: dict[str, list[str]] = defaultdict(list)
        for key in self._parent:
            members[self.find(key)].append(key)
        return sorted(tuple(sorted(group)) for group in members.values())


def answer_signature(answers: Sequence[str] | None) -> tuple[str, ...] | None:
    """Order-free signature of an answer list for conflict checks."""
    if answers is None:
        return None
    return tuple(sorted({normalize_question(answer) for answer in answers}))


def exact_clusters(items: Sequence[DedupItem]) -> list[ExactCluster]:
    """Group items by normalised question and flag conflicts inside each group."""
    by_key: dict[str, list[DedupItem]] = defaultdict(list)
    for item in items:
        by_key[item.question_normalized].append(item)
    clusters = []
    seen: dict[str, tuple[str, ...]] = {}
    for key, members in by_key.items():
        members = sorted(members, key=lambda member: member.item_id)
        ids = tuple(member.item_id for member in members)
        cluster_id = stable_id("dup", CLUSTER_ID_SCHEME, *ids)
        _insert_unique(seen, cluster_id, ids, "deduplication cluster")
        if len(members) == 1:
            tier = "singleton"
        elif len({member.question for member in members}) == 1:
            tier = "identical_original"
        else:
            tier = "normalization_equivalent"
        clusters.append(
            ExactCluster(
                cluster_id=cluster_id,
                item_ids=ids,
                question_normalized=key,
                representative=members[0].question,
                tier=tier,
                reference_conflict=len({member.references for member in members}) > 1,
                metadata_conflict=len({member.metadata for member in members}) > 1,
            )
        )
    return sorted(clusters, key=lambda cluster: cluster.item_ids[0])


def _pair_id(cluster_a: str, cluster_b: str) -> str:
    return stable_id("pair", PAIR_ID_SCHEME, *sorted((cluster_a, cluster_b)))


def find_candidates(
    clusters: Sequence[ExactCluster], settings: NearDuplicateConfig
) -> tuple[list[Candidate], dict[str, int]]:
    """Compare every pair of clusters; return candidates and pair counts per threshold.

    All-pairs comparison is quadratic. It is bounded by ``max_questions``; larger
    benchmarks need a blocking index, which is not implemented in Phase 1.
    """
    if len(clusters) > settings.max_questions:
        raise DeduplicationError(
            f"{len(clusters)} distinct questions exceed max_questions={settings.max_questions}; "
            "all-pairs near-duplicate search would be too slow and blocking is not implemented"
        )
    ordered = sorted(clusters, key=lambda cluster: cluster.cluster_id)
    grams = [char_ngrams(c.question_normalized, settings.char_ngram_size) for c in ordered]
    thresholds = sorted({settings.candidate_threshold, *settings.sensitivity_thresholds})
    counts = dict.fromkeys(thresholds, 0)
    candidates = []
    for i, j in itertools.combinations(range(len(ordered)), 2):
        score = jaccard(grams[i], grams[j])
        for threshold in thresholds:
            if score >= threshold:
                counts[threshold] += 1
        if score >= settings.candidate_threshold:
            candidates.append(_validate_pair(ordered[i], ordered[j], score))
    sensitivity = {f"{threshold:.2f}": count for threshold, count in counts.items()}
    pair_ids: dict[str, tuple[str, ...]] = {}
    for candidate in candidates:
        _insert_unique(
            pair_ids, candidate.pair_id, (candidate.cluster_a, candidate.cluster_b), "pair"
        )
    return sorted(candidates, key=lambda c: (c.cluster_a, c.cluster_b)), sensitivity


def _validate_pair(first: ExactCluster, second: ExactCluster, score: float) -> Candidate:
    tokens_a = set(tokenize(first.question_normalized))
    tokens_b = set(tokenize(second.question_normalized))
    differences = meaning_differences(
        meaning_features(first.representative), meaning_features(second.representative)
    )
    return Candidate(
        pair_id=_pair_id(first.cluster_id, second.cluster_id),
        cluster_a=first.cluster_id,
        cluster_b=second.cluster_id,
        char_ngram_jaccard=round(score, 6),
        token_jaccard=round(jaccard(frozenset(tokens_a), frozenset(tokens_b)), 6),
        meaning_differences=tuple(differences),
        tokens_only_a=tuple(sorted(tokens_a - tokens_b)),
        tokens_only_b=tuple(sorted(tokens_b - tokens_a)),
    )


def _same_question_chain(
    decisions: Mapping[tuple[str, str], tuple[str, str]], start: str, goal: str
) -> list[str]:
    """Shortest chain of same_question decisions linking two clusters (cluster IDs)."""
    neighbours: dict[str, set[str]] = defaultdict(set)
    for (a, b), (verdict, _) in decisions.items():
        if verdict == "same_question":
            neighbours[a].add(b)
            neighbours[b].add(a)
    previous: dict[str, str | None] = {start: None}
    queue = deque([start])
    while queue:
        node = queue.popleft()
        if node == goal:
            break
        for nxt in sorted(neighbours[node]):
            if nxt not in previous:
                previous[nxt] = node
                queue.append(nxt)
    chain: list[str] = []
    step: str | None = goal
    while step is not None:
        chain.append(step)
        step = previous[step]
    return chain[::-1]


def _check_distinct_decisions(
    decisions: Mapping[tuple[str, str], tuple[str, str]],
    reviewed_items: Mapping[tuple[str, str], tuple[str, str]],
    families: _UnionFind,
) -> None:
    """Reject a distinct decision between clusters that same_question decisions join."""
    problems = []
    for (a, b), (verdict, _) in sorted(decisions.items()):
        if verdict == "distinct" and families.find(a) == families.find(b):
            chain = _same_question_chain(decisions, a, b)
            links = [
                "=".join(reviewed_items[(min(x, y), max(x, y))])
                for x, y in itertools.pairwise(chain)
            ]
            first, second = reviewed_items[(a, b)]
            problems.append(
                f"{first} and {second} are marked distinct, but same_question decisions "
                f"join them ({'; '.join(links)})"
            )
    if problems:
        raise DeduplicationError(
            "inconsistent review decisions: " + " | ".join(problems) + ". Change one of the "
            "decisions; same_question decisions combine, so they cannot coexist with this "
            "distinct decision"
        )


def deduplicate(
    items: Sequence[DedupItem], settings: NearDuplicateConfig, reviews: ReviewFile
) -> DedupResult:
    """Run the full workflow and return clusters, candidates, families and groups."""
    clusters = exact_clusters(items)
    cluster_of_item = {item_id: c.cluster_id for c in clusters for item_id in c.item_ids}
    if len(cluster_of_item) != len(items):
        raise DeduplicationError("item identifiers are not unique")
    candidates, sensitivity = find_candidates(clusters, settings)

    # Review decisions, keyed by the cluster pair they concern.
    decisions: dict[tuple[str, str], tuple[str, str]] = {}
    reviewed_items: dict[tuple[str, str], tuple[str, str]] = {}
    manual: list[tuple[str, str, str]] = []
    candidate_pairs = {(c.cluster_a, c.cluster_b) for c in candidates}
    for review in reviews.decisions:
        unknown = [item_id for item_id in review.items if item_id not in cluster_of_item]
        if unknown:
            raise DeduplicationError(f"review decision names unknown items {unknown}")
        a, b = sorted(cluster_of_item[item_id] for item_id in review.items)
        if a == b:
            if review.decision == "distinct":
                raise DeduplicationError(
                    f"review marks exact duplicates {list(review.pair)} as distinct; exact "
                    "duplicates always share a family"
                )
            continue
        if review.pair_id is not None and review.pair_id != _pair_id(a, b):
            raise DeduplicationError(
                f"review decision for {list(review.pair)} names {review.pair_id}, but these "
                f"items form pair {_pair_id(a, b)}"
            )
        previous = decisions.get((a, b))
        if previous is not None and previous[0] != review.decision:
            raise DeduplicationError(f"conflicting review decisions for clusters {a} and {b}")
        decisions[(a, b)] = (review.decision, review.rationale)
        reviewed_items.setdefault((a, b), review.pair)
        if (a, b) not in candidate_pairs:
            manual.append((a, b, review.decision))
    for index, c in enumerate(candidates):
        if (c.cluster_a, c.cluster_b) in decisions:
            verdict, rationale = decisions[(c.cluster_a, c.cluster_b)]
            candidates[index] = replace(c, review_decision=verdict, review_rationale=rationale)

    # Families: exact clusters merged only by explicit same_question decisions.
    families = _UnionFind(c.cluster_id for c in clusters)
    for (a, b), (verdict, _) in decisions.items():
        if verdict == "same_question":
            families.union(a, b)
    _check_distinct_decisions(decisions, reviewed_items, families)
    members_of_cluster = {c.cluster_id: c.item_ids for c in clusters}
    family_members: dict[str, tuple[str, ...]] = {}
    family_of_cluster: dict[str, str] = {}
    for cluster_ids in families.groups():
        item_ids = tuple(sorted(i for cid in cluster_ids for i in members_of_cluster[cid]))
        family_id = stable_id("fam", FAMILY_ID_SCHEME, *item_ids)
        _insert_unique(family_members, family_id, item_ids, "family")
        family_of_cluster.update(dict.fromkeys(cluster_ids, family_id))

    # Leakage groups: families linked by any candidate edge share a partition.
    groups = _UnionFind(family_members)
    for c in candidates:
        groups.union(family_of_cluster[c.cluster_a], family_of_cluster[c.cluster_b])
    group_members: dict[str, tuple[str, ...]] = {}
    group_of_family: dict[str, str] = {}
    for family_ids in groups.groups():
        group_id = stable_id("grp", GROUP_ID_SCHEME, *family_ids)
        members = tuple(sorted(i for fid in family_ids for i in family_members[fid]))
        _insert_unique(group_members, group_id, members, "leakage group")
        group_of_family.update(dict.fromkeys(family_ids, group_id))
    largest = max((len(m) for m in group_members.values()), default=0)
    if largest > settings.max_leakage_group_items:
        raise DeduplicationError(
            f"the largest leakage group has {largest} items, above max_leakage_group_items="
            f"{settings.max_leakage_group_items}; review the candidate threshold before splitting"
        )

    family_of_item = {i: fid for fid, ids in family_members.items() for i in ids}
    group_of_item = {i: group_of_family[family_of_item[i]] for i in family_of_item}
    return DedupResult(
        clusters=tuple(clusters),
        candidates=tuple(candidates),
        family_of_item=family_of_item,
        group_of_item=group_of_item,
        family_members=family_members,
        group_members=group_members,
        cluster_of_item=cluster_of_item,
        manual_decisions=tuple(sorted(manual)),
        sensitivity=sensitivity,
    )
