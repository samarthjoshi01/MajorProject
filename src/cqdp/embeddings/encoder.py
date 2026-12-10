"""Frozen sentence-embedding encoder (``all-MiniLM-L6-v2`` at a pinned revision).

The encoder is used for inference only: CPU, evaluation mode, no gradients,
``trust_remote_code`` off, local files only (the files are fetched and
checksum-verified beforehand by ``cqdp resources fetch``). Nothing is trained
or fine-tuned. ``torch`` and ``sentence-transformers`` are imported lazily, so
the core package and the ``nlp`` extra never load them.

Pooling and normalisation follow the pinned model's own configuration
(``1_Pooling/config.json``: mean over tokens; ``modules.json``: a Normalize
module, so vectors have unit L2 norm). Inputs longer than ``max_seq_length``
word pieces (including the two special tokens) are truncated by the model; the
encoder reports, for every query, its untruncated length and whether it was cut.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from cqdp.hashing import hash_json
from cqdp.ids import stable_id
from cqdp.resources.config import HubModelResource

ENCODER_SCHEME = "cqdp-sentence-encoder-v1"
DEFAULT_BATCH_SIZE = 32
DEFAULT_THREADS = 1


class EncoderUnavailableError(RuntimeError):
    """CPU PyTorch and sentence-transformers are not installed."""


@dataclass(frozen=True)
class EncodedBatch:
    vectors: list[list[float]]
    token_lengths: list[int]
    truncated: list[bool]


class Encoder(Protocol):
    @property
    def encoder_id(self) -> str: ...

    @property
    def dimension(self) -> int: ...

    @property
    def settings(self) -> dict[str, Any]: ...

    def encode(self, texts: Sequence[str]) -> EncodedBatch: ...


def model_settings(model_dir: Path, resource: HubModelResource) -> dict[str, Any]:
    """Pooling, normalisation and length settings read from the pinned files."""
    pooling = json.loads((model_dir / "1_Pooling" / "config.json").read_bytes())
    modules = json.loads((model_dir / "modules.json").read_bytes())
    bert = json.loads((model_dir / "sentence_bert_config.json").read_bytes())
    modes = sorted(
        k.removeprefix("pooling_mode_")
        for k, v in pooling.items()
        if k.startswith("pooling_mode_") and v
    )
    normalize = any(m.get("type", "").endswith(".Normalize") for m in modules)
    return {
        "repo_id": resource.repo_id,
        "revision": resource.revision,
        "dimension": int(pooling["word_embedding_dimension"]),
        "pooling": modes,
        "normalize_l2": normalize,
        "max_seq_length": int(bert["max_seq_length"]),
        "do_lower_case": bool(bert.get("do_lower_case", False)),
        "device": "cpu",
        "precision": "float32",
    }


def encoder_identity(
    settings: dict[str, Any], batch_size: int, threads: int, versions: dict[str, str | None]
) -> str:
    return stable_id("enc", ENCODER_SCHEME, hash_json([settings, batch_size, threads, versions]))


def check_vectors(
    vectors: Sequence[Sequence[float]], dimension: int, normalized: bool
) -> list[str]:
    """Problems with a batch of vectors: wrong dimension, non-finite values, bad norms."""
    problems = []
    for row, vector in enumerate(vectors):
        if len(vector) != dimension:
            problems.append(f"row {row}: dimension {len(vector)} != {dimension}")
            continue
        if not all(math.isfinite(x) for x in vector):
            problems.append(f"row {row}: non-finite value")
            continue
        if normalized and abs(math.sqrt(sum(x * x for x in vector)) - 1.0) > 1e-3:
            problems.append(f"row {row}: L2 norm is not 1")
    return problems


class SentenceTransformerEncoder:
    """The real frozen encoder; needs CPU torch, sentence-transformers and the fetched model."""

    def __init__(
        self,
        model_dir: Path,
        resource: HubModelResource,
        versions: dict[str, str | None],
        batch_size: int = DEFAULT_BATCH_SIZE,
        threads: int = DEFAULT_THREADS,
    ) -> None:
        try:
            import torch
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise EncoderUnavailableError(
                "CPU-only torch and sentence-transformers are not installed (no "
                "embeddings extra is locked yet); see docs/research/phase2_resources.md"
            ) from exc
        from cqdp.phase2.context import offline_environment

        offline_environment()
        torch.set_num_threads(threads)
        self._torch: Any = torch
        self._settings = model_settings(model_dir, resource)
        self._model: Any = SentenceTransformer(
            str(model_dir),
            device="cpu",
            trust_remote_code=False,
            local_files_only=True,
        )
        self._model.eval()
        for parameter in self._model.parameters():
            parameter.requires_grad_(False)
        dimension = getattr(self._model, "get_embedding_dimension", None) or (
            self._model.get_sentence_embedding_dimension
        )
        if dimension() != resource.embedding_dimension:
            raise EncoderUnavailableError("the loaded encoder has an unexpected dimension")
        self._model.max_seq_length = self._settings["max_seq_length"]
        self._batch_size = batch_size
        self._threads = threads
        self._id = encoder_identity(self._settings, batch_size, threads, versions)

    @property
    def encoder_id(self) -> str:
        return self._id

    @property
    def dimension(self) -> int:
        return int(self._settings["dimension"])

    @property
    def settings(self) -> dict[str, Any]:
        return {**self._settings, "batch_size": self._batch_size, "torch_threads": self._threads}

    def encode(self, texts: Sequence[str]) -> EncodedBatch:
        tokenizer = self._model.tokenizer
        lengths = [
            len(ids)
            for ids in tokenizer(list(texts), add_special_tokens=True, truncation=False)[
                "input_ids"
            ]
        ]
        limit = self._settings["max_seq_length"]
        with self._torch.inference_mode():
            array = self._model.encode(
                list(texts),
                batch_size=self._batch_size,
                convert_to_numpy=True,
                normalize_embeddings=False,  # the pinned pipeline already normalises
                show_progress_bar=False,
                device="cpu",
            )
        return EncodedBatch(
            vectors=[[float(x) for x in row] for row in array],
            token_lengths=lengths,
            truncated=[n > limit for n in lengths],
        )
