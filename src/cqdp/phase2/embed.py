"""Phase 2C embedding stage: encode every original and variant query of a sample.

Embeddings are stored apart from the explicit features (``embeddings.npy``,
float32, one row per query, plus ``index.jsonl`` mapping ``query_key`` to its
row, untruncated length and truncation flag). They are joined to features or
lineage by ``query_key`` only. Repeatability is checked by re-encoding a
deterministic subsample and comparing within a tolerance, because floating-point
results can differ in the last bits across thread counts and CPUs.
"""

from __future__ import annotations

import io
import json
import time
from pathlib import Path
from typing import Any

from cqdp.data.artifacts import ArtifactError, jsonl_bytes, load_manifest, write_artifact
from cqdp.data.leakage import Check
from cqdp.embeddings.encoder import Encoder, check_vectors
from cqdp.ids import stable_id
from cqdp.phase2.context import Phase2Context, phase2_volatile
from cqdp.phase2.stages import SCOPE_NOTE, SET_KIND, load_variants, query_texts, set_dir_for
from cqdp.phase2.verify import recompute_sample

EMBEDDINGS_KIND = "query_embeddings"
TOLERANCE = 1e-5
REPEAT_SAMPLE = 16


def embeddings_dir_for(ctx: Phase2Context, sample: str, encoder: Encoder) -> Path:
    set_dir = set_dir_for(ctx, sample)
    content = load_manifest(set_dir, SET_KIND)["content_hash"]
    return set_dir / "embeddings" / stable_id("emb", content, encoder.encoder_id)


def _npy_bytes(vectors: list[list[float]], dimension: int) -> bytes:
    import numpy as np

    array = np.asarray(vectors, dtype=np.float32).reshape(len(vectors), dimension)
    buffer = io.BytesIO()
    np.save(buffer, array, allow_pickle=False)
    return buffer.getvalue()


def load_embeddings(directory: Path) -> tuple[dict[str, Any], list[dict[str, Any]], Any]:
    import numpy as np

    manifest = load_manifest(directory, EMBEDDINGS_KIND)
    index = [json.loads(line) for line in (directory / "index.jsonl").read_bytes().splitlines()]
    array = np.load(directory / "embeddings.npy", allow_pickle=False)
    return manifest, index, array


def _max_abs_difference(a: list[list[float]], b: list[list[float]]) -> float:
    return max(
        (abs(x - y) for ra, rb in zip(a, b, strict=True) for x, y in zip(ra, rb, strict=True)),
        default=0.0,
    )


def run_encode(
    ctx: Phase2Context, sample: str, encoder: Encoder
) -> tuple[Path, dict[str, Any], str]:
    records = load_variants(set_dir_for(ctx, sample))
    texts, _ = query_texts(records)
    keys = sorted(texts)
    started = time.perf_counter()
    batch = encoder.encode([texts[k] for k in keys])
    elapsed = time.perf_counter() - started
    settings = encoder.settings
    problems = check_vectors(batch.vectors, encoder.dimension, bool(settings.get("normalize_l2")))
    if problems:
        raise ArtifactError(f"encoder output failed checks: {problems[:3]}")
    repeat_keys = recompute_sample(keys, REPEAT_SAMPLE)
    again = encoder.encode([texts[k] for k in repeat_keys]).vectors
    rows = {k: i for i, k in enumerate(keys)}
    difference = _max_abs_difference([batch.vectors[rows[k]] for k in repeat_keys], again)
    if difference > TOLERANCE:
        raise ArtifactError(f"re-encoding differs by {difference:.2e} (> {TOLERANCE})")
    index = [
        {"row": i, "query_key": k, "token_length": n, "truncated": t}
        for i, (k, n, t) in enumerate(zip(keys, batch.token_lengths, batch.truncated, strict=True))
    ]
    set_dir = set_dir_for(ctx, sample)
    files = {
        "embeddings.npy": _npy_bytes(batch.vectors, encoder.dimension),
        "index.jsonl": jsonl_bytes(index),
    }
    deterministic = {
        "scope": SCOPE_NOTE,
        "intervention_set": {
            "set_id": set_dir.name,
            "content_hash": load_manifest(set_dir, SET_KIND)["content_hash"],
        },
        "encoder": {"encoder_id": encoder.encoder_id, **settings},
        "storage": {"format": "npy", "dtype": "float32", "shape": [len(keys), encoder.dimension]},
        "counts": {
            "queries": len(keys),
            "truncated": sum(batch.truncated),
            "max_token_length": max(batch.token_lengths, default=0),
        },
        "separation": "embeddings are keyed by query_key only; no lineage or labels are "
        "stored here",
    }
    volatile = phase2_volatile(
        ctx.root,
        {
            "timing_seconds": {"encode": round(elapsed, 3)},
            "repeatability_max_abs_difference": difference,
        },
    )
    directory = embeddings_dir_for(ctx, sample, encoder)
    manifest, status = write_artifact(
        directory, EMBEDDINGS_KIND, directory.name, files, deterministic, volatile
    )
    return directory, manifest, status


def validate_embeddings(ctx: Phase2Context, sample: str, encoder: Encoder) -> list[Check]:
    directory = embeddings_dir_for(ctx, sample, encoder)
    try:
        manifest, index, array = load_embeddings(directory)
    except (ArtifactError, FileNotFoundError, ValueError) as exc:
        return [Check("embeddings_artifact", False, str(exc))]
    records = load_variants(set_dir_for(ctx, sample))
    texts, _ = query_texts(records)
    expected = sorted(texts)
    shape = list(array.shape)
    vectors = array.tolist()
    problems = check_vectors(
        vectors, encoder.dimension, bool(manifest["deterministic"]["encoder"].get("normalize_l2"))
    )
    keys = [row["query_key"] for row in index]
    # Validation re-encodes every stored query (not a sample) in a fresh pass.
    chosen = [k for k in keys if k in texts]
    fresh = encoder.encode([texts[k] for k in chosen]).vectors
    position = {k: i for i, k in enumerate(keys)}
    difference = _max_abs_difference([vectors[position[k]] for k in chosen], fresh)
    return [
        Check("embeddings_artifact", True, f"{directory.name} verified"),
        Check("embeddings_shape", shape == [len(expected), encoder.dimension], f"shape {shape}"),
        Check(
            "embeddings_cover_queries",
            keys == expected,
            f"{len(keys)} rows for {len(expected)} queries",
        ),
        Check("embeddings_finite_and_normalised", not problems, f"{len(problems)} problem rows"),
        Check(
            "embeddings_repeatable",
            difference <= TOLERANCE,
            f"max |difference| {difference:.2e} on {len(chosen)} rows",
        ),
        Check(
            "embeddings_truncation_recorded",
            sum(1 for row in index if row["truncated"])
            == manifest["deterministic"]["counts"]["truncated"],
            f"{manifest['deterministic']['counts']['truncated']} truncated queries",
        ),
    ]
