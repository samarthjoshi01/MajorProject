"""Deterministic seed derivation.

Every random draw in the pipeline gets its own seed derived from the global
seed and keys that name its purpose, for example
``derive_seed(global_seed, "generation", variant_id, action_id, draw_index)``.
A draw is then reproducible regardless of run order, batching or which other
draws were executed, as far as the inference backend itself is deterministic.
"""

from __future__ import annotations

import hashlib

from cqdp.hashing import Part, encode_parts

SEED_SCHEME = "cqdp-seed-v1"
MAX_SEED = 2**32 - 1
"""Upper bound accepted by both NumPy and PyTorch seeding functions."""


def derive_seed(global_seed: int, *keys: Part) -> int:
    """Derive a seed in ``[0, 2**32 - 1]`` from the global seed and ordered keys.

    At least one key is required so that every derived seed names its purpose.
    """
    if isinstance(global_seed, bool) or not isinstance(global_seed, int):
        raise TypeError(f"global_seed must be an int, not {type(global_seed).__name__}")
    if not 0 <= global_seed <= MAX_SEED:
        raise ValueError(f"global_seed must be between 0 and {MAX_SEED}, got {global_seed}")
    if not keys:
        raise ValueError("derive_seed needs at least one key naming the purpose of the seed")
    digest = hashlib.sha256(encode_parts((SEED_SCHEME, global_seed, *keys))).digest()
    return int.from_bytes(digest[:4], "big")
