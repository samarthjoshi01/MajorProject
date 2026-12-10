"""Stable, content-derived identifiers.

An identifier depends only on its namespace and parts, never on run order,
time, machine or Python's per-process string hashing. Later phases build
family, item and variant identifiers from this function; for example the
provisional variant design hashes ``item_id``, ``family_id``, operator
identity, operator version and variant index together
(see docs/decisions/README.md).
"""

from __future__ import annotations

import re

from cqdp.hashing import Part, encode_parts, sha256_hex

ID_SCHEME = "cqdp-id-v1"
NAMESPACE_PATTERN = re.compile(r"[a-z][a-z0-9]{0,15}")
DEFAULT_HEX_LENGTH = 16
MIN_HEX_LENGTH = 12
MAX_HEX_LENGTH = 64


def stable_id(namespace: str, *parts: Part, hex_length: int = DEFAULT_HEX_LENGTH) -> str:
    """Return ``"<namespace>_<hex>"`` derived from the namespace and ordered parts.

    The namespace is part of the hashed input, so equal parts in different
    namespaces give different identifiers. The default 16 hex characters
    (64 bits) keep the chance of any collision among one million identifiers
    below 1 in 30 million.
    """
    if not NAMESPACE_PATTERN.fullmatch(namespace):
        raise ValueError(
            "namespace must be 1-16 lowercase letters or digits, starting with a letter; "
            f"got {namespace!r}"
        )
    if not parts:
        raise ValueError("stable_id needs at least one part")
    if isinstance(hex_length, bool) or not MIN_HEX_LENGTH <= hex_length <= MAX_HEX_LENGTH:
        raise ValueError(
            f"hex_length must be between {MIN_HEX_LENGTH} and {MAX_HEX_LENGTH}, got {hex_length!r}"
        )
    digest = sha256_hex(encode_parts((ID_SCHEME, namespace, *parts)))
    return f"{namespace}_{digest[:hex_length]}"
