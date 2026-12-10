"""Canonical serialisation and hashing shared by configs, identifiers and seeds.

Two encodings are provided:

* ``canonical_json`` for structured data such as validated configurations:
  sorted keys, no insignificant whitespace, UTF-8 text and no NaN or infinity.
* ``encode_parts`` for short ordered tuples such as identifier parts: every
  part is type-tagged and length-prefixed, so ``("ab", "c")`` and
  ``("a", "bc")``, or ``("1",)`` and ``(1,)``, can never encode the same bytes.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from typing import Any

Part = str | int
"""A single identifier or seed-key component."""


def canonical_json(value: Any) -> str:
    """Serialise JSON-compatible data deterministically.

    Raises ``ValueError`` for NaN or infinite floats and ``TypeError`` for
    values that are not JSON-serialisable.
    """
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def sha256_hex(data: bytes) -> str:
    """Return the lowercase hexadecimal SHA-256 digest of ``data``."""
    return hashlib.sha256(data).hexdigest()


def hash_json(value: Any) -> str:
    """Return the SHA-256 digest of the canonical JSON form of ``value``."""
    return sha256_hex(canonical_json(value).encode("utf-8"))


def encode_parts(parts: Sequence[Part]) -> bytes:
    """Encode an ordered sequence of str/int parts without ambiguity.

    Each part becomes ``tag (1 byte) + length (8 bytes, big-endian) + payload``.
    Booleans are rejected because ``True == 1`` would silently alias an integer.
    """
    out = bytearray()
    for part in parts:
        if isinstance(part, bool) or not isinstance(part, str | int):
            raise TypeError(f"parts must be str or int, not {type(part).__name__}")
        if isinstance(part, str):
            tag, payload = b"s", part.encode("utf-8")
        else:
            tag, payload = b"i", str(part).encode("ascii")
        out += tag + len(payload).to_bytes(8, "big") + payload
    return bytes(out)
