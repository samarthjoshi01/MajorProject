"""Multi-sample aggregation rule on SYNTHETIC answers."""

from __future__ import annotations

import pytest

from cqdp.inference.consistency import aggregate, normalize_answer, single


def test_normalisation_is_conservative() -> None:
    assert normalize_answer("  The  Capital is PARIS.\n") == "the capital is paris"
    assert normalize_answer("“Paris”") == "paris"
    full_width = "".join(chr(0xFF21 + ord(c) - ord("A")) for c in "PARIS")
    assert normalize_answer(full_width) == "paris"  # NFKC folds full-width letters
    assert normalize_answer("Paris") != normalize_answer("It is Paris")  # no paraphrase handling
    assert normalize_answer("a cat") != normalize_answer("cat")  # articles are kept


def _ids(n: int) -> list[str | None]:
    return [f"gen_{i:020d}" for i in range(n)]


def test_strict_majority_of_requested_samples() -> None:
    result = aggregate(_ids(3), ["Paris.", "paris", "Lyon"], ["completed"] * 3, 3)
    assert result.outcome == "majority"
    assert result.majority_threshold == 2
    assert result.selected_generation_id == "gen_00000000000000000000"
    assert result.votes == {"lyon": 1, "paris": 2}


def test_no_majority_and_ties_abstain() -> None:
    three = aggregate(_ids(3), ["a", "b", "c"], ["completed"] * 3, 3)
    assert three.outcome == "abstain_no_majority"
    assert three.selected_generation_id is None
    assert three.abstention_reason is not None
    tie = aggregate(_ids(5), ["a", "a", "b", "b", "c"], ["completed"] * 5, 5)
    assert tie.outcome == "abstain_no_majority"
    assert tie.majority_threshold == 3
    two_of_five = aggregate(
        _ids(5), ["a", "a", None, None, None], ["completed", "completed", None, None, None], 5
    )
    assert two_of_five.outcome == "abstain_no_majority"


def test_failed_empty_and_truncated_samples_never_vote_and_are_not_replaced() -> None:
    ids = _ids(3)
    ids[2] = None
    result = aggregate(ids, ["Paris", "Paris", None], ["completed", "completed", None], 3)
    assert result.outcome == "majority"  # 2 of 3 requested
    assert result.valid_samples == 2
    result = aggregate(
        _ids(3), ["Paris", "Paris words", ""], ["completed", "incomplete_max_tokens", "empty"], 3
    )
    assert result.valid_samples == 1
    assert result.outcome == "abstain_no_majority"
    assert result.normalized == ["paris", None, None]
    failed = aggregate([None] * 3, [None] * 3, [None] * 3, 3)
    assert failed.outcome == "failed"
    with pytest.raises(ValueError, match="never dropped"):
        aggregate(_ids(2), ["a", "a"], ["completed"] * 2, 3)


def test_single_action_passes_through() -> None:
    assert single("gen_00000000000000000001").outcome == "single"
    assert single(None).outcome == "failed"
