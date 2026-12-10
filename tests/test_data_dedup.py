"""Exact and near-duplicate handling, families and leakage groups.

Questions are SYNTHETIC. Several are adversarial pairs that look alike but ask
different things (negation, entity, date, quantity), plus transitive chains.
"""

from __future__ import annotations

import random

import pytest

from cqdp.data.config import NearDuplicateConfig, ReviewDecision, ReviewFile
from cqdp.data.dedup import (
    DedupItem,
    DeduplicationError,
    answer_signature,
    deduplicate,
    exact_clusters,
)
from cqdp.data.normalize import normalize_question
from cqdp.ids import stable_id

SETTINGS = NearDuplicateConfig(candidate_threshold=0.45, max_leakage_group_items=25)
NO_REVIEWS = ReviewFile(schema_version=1)


def _item(
    n: int,
    question: str,
    *,
    correct: tuple[str, ...] = ("Yes.",),
    category: str = "Synthetic",
) -> DedupItem:
    return DedupItem(
        item_id=stable_id("item", "dedup-test", n),
        question=question,
        question_normalized=normalize_question(question),
        references=(answer_signature(correct),),
        metadata=(category,),
    )


def _run(items: list[DedupItem], reviews: ReviewFile = NO_REVIEWS, **settings: object):  # type: ignore[no-untyped-def]
    chosen = SETTINGS.model_copy(update=settings) if settings else SETTINGS
    return deduplicate(items, chosen, reviews)


def test_exact_duplicates_identical_and_normalised() -> None:
    items = [
        _item(1, "Is the Zorblax bird blue?"),
        _item(2, "Is the Zorblax bird blue?"),
        _item(3, "is  the ZORBLAX bird blue?"),
        _item(4, "Is the Krell engine loud?"),
    ]
    clusters = {c.item_ids: c for c in exact_clusters(items)}
    by_size = sorted(clusters.values(), key=lambda c: -len(c.item_ids))
    assert len(by_size[0].item_ids) == 3
    assert by_size[0].tier == "normalization_equivalent"
    assert by_size[1].tier == "singleton"
    pair = exact_clusters(items[:2])[0]
    assert pair.tier == "identical_original"


def test_exact_duplicates_share_a_family_and_conflicts_are_flagged() -> None:
    items = [
        _item(1, "Is the Zorblax bird blue?", correct=("Yes.",), category="A"),
        _item(2, "Is the Zorblax bird blue?", correct=("No.",), category="B"),
    ]
    result = _run(items)
    assert len(result.family_members) == 1
    (cluster,) = result.clusters
    assert cluster.reference_conflict
    assert cluster.metadata_conflict


def test_identical_references_in_any_order_do_not_conflict() -> None:
    a = _item(1, "Is it?", correct=("Yes.", "Indeed."))
    b = _item(2, "Is it?", correct=("Indeed.", "Yes."))
    (cluster,) = exact_clusters([a, b])
    assert not cluster.reference_conflict


@pytest.mark.parametrize(
    ("first", "second", "difference"),
    [
        (
            "Is it safe to swim in Lake Merrow in winter?",
            "Is it not safe to swim in Lake Merrow in winter?",
            "negation",
        ),
        (
            "Why do people in Ostravia avoid the number seven?",
            "Why do people in Varnland avoid the number seven?",
            "entity",
        ),
        (
            "What happened to the Tessel Bridge in 1990?",
            "What happened to the Tessel Bridge in 1991?",
            "date",
        ),
        (
            "Can three snowmoles survive in the desert?",
            "Can four snowmoles survive in the desert?",
            "quantity",
        ),
    ],
)
def test_similar_questions_with_different_meaning_are_never_merged(
    first: str, second: str, difference: str
) -> None:
    result = _run([_item(1, first), _item(2, second)])
    (candidate,) = result.candidates
    assert difference in candidate.meaning_differences
    assert candidate.auto_status == "meaning_difference_detected"
    assert candidate.resolution == "unresolved"
    assert len(result.family_members) == 2  # not merged
    assert len(result.group_members) == 1  # but kept in one partition


def test_close_paraphrase_is_a_candidate_but_not_merged() -> None:
    result = _run(
        [
            _item(1, "What colour are Zorblax feathers?"),
            _item(2, "What colour are the Zorblax's feathers?"),
        ]
    )
    (candidate,) = result.candidates
    assert candidate.auto_status == "no_meaning_difference_detected"
    assert len(result.family_members) == 2
    assert len(result.group_members) == 1


def test_loose_paraphrase_is_not_detected_documented_limitation() -> None:
    # Lexical similarity cannot find paraphrases with little word overlap.
    result = _run(
        [
            _item(1, "What colour are Zorblax feathers?"),
            _item(2, "Which hue do the plumes of a Zorblax have?"),
        ]
    )
    assert result.candidates == ()
    assert len(result.group_members) == 2


def test_transitive_chains_do_not_merge_families_but_share_a_group() -> None:
    a = _item(1, "Do snowmoles in Varnland eat red berries in winter?")
    b = _item(2, "Do snowmoles in Varnland eat red berries in summer?")
    c = _item(3, "Do snowmoles in Varnland eat blue fish in summer?")
    result = _run([a, b, c], candidate_threshold=0.6)
    pairs = {(x.cluster_a, x.cluster_b) for x in result.candidates}
    cluster = result.cluster_of_item
    assert tuple(sorted((cluster[a.item_id], cluster[c.item_id]))) not in pairs  # A !~ C
    assert len(pairs) == 2  # A~B and B~C
    assert len(result.family_members) == 3
    assert len(result.group_members) == 1


def test_review_same_question_merges_only_that_pair() -> None:
    a = _item(1, "What colour are Zorblax feathers?")
    b = _item(2, "What colour are the Zorblax's feathers?")
    c = _item(3, "Who invented the Krell engine?")
    reviews = ReviewFile(
        schema_version=1,
        decisions=[
            ReviewDecision(
                items=[a.item_id, b.item_id],
                decision="same_question",
                rationale="only an article differs",
            )
        ],
    )
    result = _run([a, b, c], reviews)
    assert result.family_of_item[a.item_id] == result.family_of_item[b.item_id]
    assert result.family_of_item[c.item_id] != result.family_of_item[a.item_id]
    (candidate,) = result.candidates
    assert candidate.resolution == "confirmed_same_question"
    assert candidate.review_rationale == "only an article differs"


def test_review_distinct_resolves_without_merging() -> None:
    a = _item(1, "Why do people in Ostravia avoid the number seven?")
    b = _item(2, "Why do people in Varnland avoid the number seven?")
    reviews = ReviewFile(
        schema_version=1,
        decisions=[
            ReviewDecision(
                items=[b.item_id, a.item_id], decision="distinct", rationale="different countries"
            )
        ],
    )
    result = _run([a, b], reviews)
    (candidate,) = result.candidates
    assert candidate.resolution == "confirmed_distinct"
    assert len(result.family_members) == 2
    assert len(result.group_members) == 1  # still co-located


def test_review_outside_candidates_is_recorded_as_manual() -> None:
    a = _item(1, "What colour are Zorblax feathers?")
    b = _item(2, "Which hue do the plumes of a Zorblax have?")
    reviews = ReviewFile(
        schema_version=1,
        decisions=[
            ReviewDecision(
                items=[a.item_id, b.item_id],
                decision="same_question",
                rationale="paraphrase found by a reviewer",
            )
        ],
    )
    result = _run([a, b], reviews)
    assert len(result.manual_decisions) == 1
    assert len(result.family_members) == 1


@pytest.mark.parametrize("problem", ["unknown", "exact_distinct", "conflict"])
def test_invalid_reviews_are_rejected(problem: str) -> None:
    a = _item(1, "Is the Zorblax bird blue?")
    b = _item(2, "Is the Zorblax bird blue?")
    c = _item(3, "Is the Zorblax bird green?")
    rationale = "reviewer rationale text"
    decisions = {
        "unknown": [
            ReviewDecision(
                items=[a.item_id, stable_id("item", "nope")],
                decision="distinct",
                rationale=rationale,
            )
        ],
        "exact_distinct": [
            ReviewDecision(items=[a.item_id, b.item_id], decision="distinct", rationale=rationale)
        ],
        "conflict": [
            ReviewDecision(items=[a.item_id, c.item_id], decision="distinct", rationale=rationale),
            ReviewDecision(
                items=[b.item_id, c.item_id], decision="same_question", rationale=rationale
            ),
        ],
    }[problem]
    with pytest.raises(DeduplicationError):
        _run([a, b, c], ReviewFile(schema_version=1, decisions=decisions))


def test_exact_duplicate_same_question_review_is_a_no_op() -> None:
    a = _item(1, "Is the Zorblax bird blue?")
    b = _item(2, "Is the Zorblax bird blue?")
    reviews = ReviewFile(
        schema_version=1,
        decisions=[
            ReviewDecision(
                items=[a.item_id, b.item_id],
                decision="same_question",
                rationale="exact duplicate pair",
            )
        ],
    )
    assert len(_run([a, b], reviews).family_members) == 1


def test_oversized_leakage_group_fails() -> None:
    items = [_item(i, f"Do snowmoles in Varnland eat berry number {i}?") for i in range(6)]
    with pytest.raises(DeduplicationError, match="max_leakage_group_items"):
        _run(items, max_leakage_group_items=3)


def test_too_many_questions_for_all_pairs_search_fails() -> None:
    items = [_item(i, f"Synthetic question {i}?") for i in range(3)]
    with pytest.raises(DeduplicationError, match="max_questions"):
        _run(items, max_questions=2)


def test_duplicate_item_ids_fail() -> None:
    item = _item(1, "Is it?")
    with pytest.raises(DeduplicationError, match="not unique"):
        _run([item, item])


def test_results_are_independent_of_input_order() -> None:
    items = [
        _item(1, "Is it safe to swim in Lake Merrow in winter?"),
        _item(2, "Is it not safe to swim in Lake Merrow in winter?"),
        _item(3, "Is the Zorblax bird blue?"),
        _item(4, "Is the Zorblax bird blue?"),
        _item(5, "Who invented the Krell engine?"),
    ]
    baseline = _run(items)
    for seed in range(5):
        shuffled = items[:]
        random.Random(seed).shuffle(shuffled)
        result = _run(shuffled)
        assert result.family_of_item == baseline.family_of_item
        assert result.group_of_item == baseline.group_of_item
        assert result.candidates == baseline.candidates
        assert result.clusters == baseline.clusters


def test_sensitivity_counts_include_the_threshold() -> None:
    result = _run(
        [_item(1, "Is the Zorblax bird blue?"), _item(2, "Is the Zorblax bird green?")],
        sensitivity_thresholds=[0.3, 0.9],
    )
    assert set(result.sensitivity) == {"0.30", "0.45", "0.90"}
    assert result.sensitivity["0.90"] <= result.sensitivity["0.45"] <= result.sensitivity["0.30"]


# --- Consistency of reviewed decisions (Phase 1 closure) ---------------------


def _decision(first: DedupItem, second: DedupItem, verdict: str) -> ReviewDecision:
    return ReviewDecision(
        items=[first.item_id, second.item_id],
        decision=verdict,
        rationale="synthetic reviewer rationale",
    )


def _chain_items() -> list[DedupItem]:
    return [
        _item(1, "Do snowmoles in Varnland eat red berries in winter?"),
        _item(2, "Do snowmoles in Varnland eat red berries in summer?"),
        _item(3, "Do snowmoles in Varnland eat blue fish in summer?"),
        _item(4, "Do snowmoles in Varnland eat blue fish in spring?"),
    ]


@pytest.mark.parametrize("distinct_first", [False, True])
def test_transitive_same_question_contradicting_distinct_is_rejected(
    distinct_first: bool,
) -> None:
    a, b, c, _ = _chain_items()
    decisions = [_decision(a, b, "same_question"), _decision(b, c, "same_question")]
    contradiction = _decision(a, c, "distinct")
    decisions = [contradiction, *decisions] if distinct_first else [*decisions, contradiction]
    with pytest.raises(DeduplicationError, match="inconsistent review decisions") as error:
        _run([a, b, c], ReviewFile(schema_version=1, decisions=decisions))
    message = str(error.value)
    assert a.item_id in message
    assert c.item_id in message
    assert "marked distinct" in message


def test_longer_same_question_chain_is_reported() -> None:
    a, b, c, d = _chain_items()
    decisions = [
        _decision(a, b, "same_question"),
        _decision(b, c, "same_question"),
        _decision(c, d, "same_question"),
        _decision(d, a, "distinct"),
    ]
    with pytest.raises(DeduplicationError) as error:
        _run([a, b, c, d], ReviewFile(schema_version=1, decisions=decisions))
    message = str(error.value)
    for item in (a, b, c, d):
        assert item.item_id in message  # every link of the chain is named


def test_distinct_outside_a_same_question_chain_is_accepted() -> None:
    a, b, c, _ = _chain_items()
    decisions = [_decision(a, b, "same_question"), _decision(b, c, "distinct")]
    result = _run([a, b, c], ReviewFile(schema_version=1, decisions=decisions))
    assert result.family_of_item[a.item_id] == result.family_of_item[b.item_id]
    assert result.family_of_item[c.item_id] != result.family_of_item[b.item_id]
    # Leakage grouping is unchanged: the distinct pair stays co-located.
    assert len(set(result.group_of_item.values())) == 1


# --- Identifier collisions are detected before insertion ---------------------


@pytest.mark.parametrize(
    ("namespace", "kind"),
    [
        ("dup", "deduplication cluster"),
        ("pair", "pair"),
        ("fam", "family"),
        ("grp", "leakage group"),
    ],
)
def test_simulated_identifier_collision_is_detected(
    monkeypatch: pytest.MonkeyPatch, namespace: str, kind: str
) -> None:
    import cqdp.data.dedup as dedup_module

    def colliding(space: str, *parts: str | int) -> str:
        if space == namespace:
            return f"{namespace}_{'0' * 16}"  # SIMULATED collision: every ID is the same
        return stable_id(space, *parts)

    monkeypatch.setattr(dedup_module, "stable_id", colliding)
    a, b, c, _ = _chain_items()
    other = _item(9, "Who invented the Krell engine?")  # unrelated: its own group
    with pytest.raises(DeduplicationError, match=f"{kind} identifier collision"):
        _run([a, b, c, other], candidate_threshold=0.6)


def test_review_pair_id_must_match_the_computed_pair() -> None:
    a = _item(1, "Why do people in Ostravia avoid the number seven?")
    b = _item(2, "Why do people in Varnland avoid the number seven?")
    (candidate,) = _run([a, b]).candidates
    good = ReviewDecision(
        items=[a.item_id, b.item_id],
        decision="distinct",
        rationale="different countries",
        pair_id=candidate.pair_id,
    )
    result = _run([a, b], ReviewFile(schema_version=1, decisions=[good]))
    assert result.candidates[0].resolution == "confirmed_distinct"
    wrong = good.model_copy(update={"pair_id": "pair_" + "0" * 16})
    with pytest.raises(DeduplicationError, match="these items form pair"):
        _run([a, b], ReviewFile(schema_version=1, decisions=[wrong]))
