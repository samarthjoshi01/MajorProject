from __future__ import annotations

import pytest

from cqdp.seeding import MAX_SEED, derive_seed

# Known-answer vectors, recomputed independently with hashlib when first added.
KNOWN_SEEDS = [
    ((20261210, "generation", "var_abc", "greedy", 0), 2931254950),
    ((0, "split"), 554752265),
    ((MAX_SEED, "x", 1), 1293418445),
]


@pytest.mark.parametrize(("args", "expected"), KNOWN_SEEDS)
def test_known_answer_seeds(args: tuple[int | str, ...], expected: int) -> None:
    global_seed, *keys = args
    assert isinstance(global_seed, int)
    assert derive_seed(global_seed, *keys) == expected


def test_seeds_are_deterministic_and_in_range() -> None:
    seeds = [
        derive_seed(7, "generation", f"var_{i}", "t0.8", draw)
        for i in range(50)
        for draw in range(5)
    ]
    assert seeds == [
        derive_seed(7, "generation", f"var_{i}", "t0.8", draw)
        for i in range(50)
        for draw in range(5)
    ]
    assert all(0 <= seed <= MAX_SEED for seed in seeds)
    assert len(set(seeds)) == len(seeds)


def test_keys_and_order_change_the_seed() -> None:
    base = derive_seed(7, "generation", "var_a", 0)
    assert derive_seed(7, "generation", "var_a", 1) != base
    assert derive_seed(8, "generation", "var_a", 0) != base
    assert derive_seed(7, "var_a", "generation", 0) != base
    assert derive_seed(7, "ab", "c") != derive_seed(7, "a", "bc")


@pytest.mark.parametrize("bad", [-1, MAX_SEED + 1])
def test_out_of_range_global_seed_rejected(bad: int) -> None:
    with pytest.raises(ValueError, match="global_seed"):
        derive_seed(bad, "x")


@pytest.mark.parametrize("bad", [True, 1.0, "1"])
def test_non_int_global_seed_rejected(bad: object) -> None:
    with pytest.raises(TypeError, match="global_seed"):
        derive_seed(bad, "x")  # type: ignore[arg-type]


def test_purpose_key_required() -> None:
    with pytest.raises(ValueError, match="at least one key"):
        derive_seed(1)
