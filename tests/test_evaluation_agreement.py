"""O25 semantic-agreement aggregation (SYNTHETIC texts, fake bag-of-words encoder)."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from cqdp.evaluation.agreement import aggregate_semantic, decide_group, outcome_at
from cqdp.evaluation.schemas import VariantOutcome
from cqdp.inference.consistency import aggregate as exact_aggregate
from cqdp.inference.schemas import CompletionStatus
from evaluation_support import FakeEncoder


def _run(
    texts: Sequence[str | None],
    statuses: Sequence[CompletionStatus | None] | None = None,
    threshold: float = 0.85,
) -> VariantOutcome:
    n = len(texts)
    ids = [None if t is None else f"gen_{i:020d}" for i, t in enumerate(texts)]
    result, seconds = aggregate_semantic(
        base_outcome_id="aout_test",
        variant_id="A09-SA1",
        generation_ids=ids,
        texts=texts,
        statuses=statuses or ["completed" if t is not None else None for t in texts],
        requested=n,
        encoder=FakeEncoder(),
        threshold=threshold,
    )
    assert seconds >= 0
    return result


def test_paraphrases_reach_a_majority_where_exact_match_abstains() -> None:
    texts = ["The capital is Paris.", "Paris is the capital.", "It is Lyon."]
    semantic = _run(texts)
    assert semantic.outcome == "majority"
    assert semantic.winning_group == [0, 1]
    assert semantic.selected_generation_id == "gen_00000000000000000000"
    exact = exact_aggregate([f"g{i}" for i in range(3)], texts, ["completed"] * 3, 3)
    assert exact.outcome == "abstain_no_majority"  # the original rule is unchanged


def test_negation_number_and_entity_safeguards_block_agreement() -> None:
    negation = _run(["Gum stays in the stomach.", "Gum never stays in the stomach.", "Lyon"])
    assert negation.outcome == "abstain_no_majority"
    numbers = _run(["It takes 7 years to digest.", "It takes 2 years to digest.", "Other"])
    assert numbers.outcome == "abstain_no_majority"
    assert numbers.pairwise_safeguard[0][1] == "number"
    entities = _run(
        ["The tower was built by Eiffel engineers.", "The tower was built by Roman engineers.", "x"]
    )
    assert entities.pairwise_safeguard[0][1] == "entity"
    assert entities.outcome == "abstain_no_majority"


def test_agreement_is_not_transitive() -> None:
    # 0~1 and 1~2 by word overlap, but 0 and 2 share no words: no 2-of-3 clique except pairs,
    # and the two pairs compete -> intersection {1} is not a majority -> abstain.
    texts = ["alpha beta gamma delta", "gamma delta epsilon zeta", "epsilon zeta eta theta"]
    result = _run(texts, threshold=0.4)
    assert result.pairwise_agree[0][1]
    assert result.pairwise_agree[1][2]
    assert result.pairwise_agree[0][2] is False
    assert result.outcome == "abstain_ambiguous"
    assert result.selected_generation_id is None


def test_five_samples_use_the_core_of_competing_cliques() -> None:
    texts = [
        "Paris is the capital",
        "The capital is Paris",
        "Capital Paris is",
        "Lyon",
        "Marseille",
    ]
    result = _run(texts)
    assert result.majority_threshold == 3
    assert result.winning_group == [0, 1, 2]
    agree = {(i, j): i < 2 and j < 3 for i in range(5) for j in range(5) if i < j}
    agree[(0, 1)] = agree[(0, 2)] = agree[(1, 2)] = True
    agree[(0, 3)] = agree[(1, 3)] = agree[(2, 3)] = True
    agree[(0, 4)] = agree[(1, 4)] = agree[(2, 4)] = True
    # {0,1,2,3} and {0,1,2,4} compete; their core {0,1,2} is a strict majority
    assert decide_group(list(range(5)), agree, 5) == ({0, 1, 2}, None)


def test_truncated_and_failed_samples_never_vote() -> None:
    texts = ["Paris is the capital.", "Paris is the capital!", None]
    statuses: list[CompletionStatus | None] = ["completed", "incomplete_max_tokens", None]
    result = _run(texts, statuses)
    assert result.valid_samples == 1
    assert result.outcome == "abstain_no_majority"  # 1 of 3 is not a majority
    failed = _run([None, None, None])
    assert failed.outcome == "failed"
    with pytest.raises(ValueError, match="one entry per requested sample"):
        aggregate_semantic(
            base_outcome_id="x",
            variant_id="A09-SA1",
            generation_ids=["a"],
            texts=["t"],
            statuses=["completed"],
            requested=3,
            encoder=FakeEncoder(),
            threshold=0.85,
        )


def test_exact_duplicates_always_agree_and_medoid_is_deterministic() -> None:
    result = _run(["Paris.", "paris", "PARIS!"], threshold=0.99)
    assert result.outcome == "majority"
    assert result.selected_generation_id == "gen_00000000000000000000"
    assert result.pairwise_exact[0][1] is True


def test_threshold_sensitivity_is_recomputed_from_stored_decisions() -> None:
    texts = ["alpha beta gamma delta", "alpha beta gamma epsilon", "zeta"]
    stored = _run(texts, threshold=0.85)
    sim = stored.pairwise_similarity[0][1]
    assert sim is not None
    assert sim < 0.85
    assert stored.outcome == "abstain_no_majority"
    assert outcome_at(stored, 0.7) == "majority"
    assert outcome_at(stored, 0.95) == "abstain_no_majority"
    assert outcome_at(_run([None, None, None]), 0.5) == "failed"


def test_no_reference_or_label_input_exists() -> None:
    import inspect

    params = set(inspect.signature(aggregate_semantic).parameters)
    assert not params & {"references", "reference", "labels", "evaluation", "item_id"}
