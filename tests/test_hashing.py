from __future__ import annotations

import math

import pytest

from cqdp.hashing import canonical_json, encode_parts, hash_json, sha256_hex


def test_canonical_json_sorts_keys_and_strips_whitespace() -> None:
    assert canonical_json({"b": [1, 2.5, "é"], "a": None}) == '{"a":null,"b":[1,2.5,"é"]}'


def test_canonical_json_is_independent_of_insertion_order() -> None:
    assert canonical_json({"x": 1, "y": {"b": 2, "a": 3}}) == canonical_json(
        {"y": {"a": 3, "b": 2}, "x": 1}
    )


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_canonical_json_rejects_non_finite_floats(bad: float) -> None:
    with pytest.raises(ValueError, match="not JSON compliant"):
        canonical_json({"value": bad})


def test_hash_json_known_answer() -> None:
    expected = "21fddaeebc6c84f1b55624c41336b0e521adecf3e414f2eaa12789afd6167428"
    assert hash_json({"b": [1, 2.5, "é"], "a": None}) == expected


def test_sha256_hex_known_answer() -> None:
    expected = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    assert sha256_hex(b"") == expected


def test_encode_parts_known_answer() -> None:
    assert encode_parts(("ab", 7)).hex() == "730000000000000002616269000000000000000137"


def test_encode_parts_is_unambiguous() -> None:
    assert encode_parts(("ab", "c")) != encode_parts(("a", "bc"))
    assert encode_parts(("1",)) != encode_parts((1,))
    assert encode_parts(("",)) != encode_parts(())


@pytest.mark.parametrize("bad", [True, 1.5, None, b"bytes"])
def test_encode_parts_rejects_other_types(bad: object) -> None:
    with pytest.raises(TypeError):
        encode_parts((bad,))  # type: ignore[arg-type]
