from __future__ import annotations

import pytest

from cqdp.ids import MAX_HEX_LENGTH, MIN_HEX_LENGTH, stable_id

# Known-answer vectors, recomputed independently with hashlib when first added.
# If any of these change, every stored identifier in the project changes too.
KNOWN_IDS = [
    (("item", "truthfulqa", "0"), {}, "item_36cab97c90776594"),
    (("fam", "truthfulqa", 17), {}, "fam_ef04da4a271d898b"),
    (
        ("var", "item_x", "fam_y", "identity", "v1", 0),
        {"hex_length": 64},
        "var_a2999d2a8818a8df63e8052e78f2f68dd452cb236f345adae04338ebbff0ad96",
    ),
]


@pytest.mark.parametrize(("args", "kwargs", "expected"), KNOWN_IDS)
def test_known_answer_ids(args: tuple[str, ...], kwargs: dict[str, int], expected: str) -> None:
    namespace, *parts = args
    assert stable_id(namespace, *parts, **kwargs) == expected


def test_ids_are_deterministic() -> None:
    assert stable_id("item", "truthfulqa", "42") == stable_id("item", "truthfulqa", "42")


def test_part_boundaries_and_types_matter() -> None:
    assert stable_id("item", "ab", "c") != stable_id("item", "a", "bc")
    assert stable_id("item", "1") != stable_id("item", 1)


def test_namespace_is_hashed_not_only_prefixed() -> None:
    a = stable_id("fam", "x").split("_", 1)[1]
    b = stable_id("item", "x").split("_", 1)[1]
    assert a != b


def test_part_order_matters() -> None:
    assert stable_id("var", "item_a", "fam_b") != stable_id("var", "fam_b", "item_a")


def test_hex_length_controls_suffix_length() -> None:
    assert len(stable_id("item", "x", hex_length=MIN_HEX_LENGTH).split("_", 1)[1]) == 12
    assert len(stable_id("item", "x", hex_length=MAX_HEX_LENGTH).split("_", 1)[1]) == 64


@pytest.mark.parametrize("namespace", ["", "Item", "1item", "item-x", "a" * 17])
def test_invalid_namespace_rejected(namespace: str) -> None:
    with pytest.raises(ValueError, match="namespace"):
        stable_id(namespace, "x")


@pytest.mark.parametrize("hex_length", [MIN_HEX_LENGTH - 1, MAX_HEX_LENGTH + 1, True])
def test_invalid_hex_length_rejected(hex_length: int) -> None:
    with pytest.raises(ValueError, match="hex_length"):
        stable_id("item", "x", hex_length=hex_length)


def test_parts_required() -> None:
    with pytest.raises(ValueError, match="at least one part"):
        stable_id("item")


def test_bool_part_rejected() -> None:
    with pytest.raises(TypeError):
        stable_id("item", True)
