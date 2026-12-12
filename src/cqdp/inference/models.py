"""Acquisition, offline verification and resource estimates for pinned generative models.

``fetch_model`` is the only Phase 3 function that uses the network, and it
refuses models whose configuration does not carry ``download_approved: true``.
Every file is streamed, size-capped and accepted only on a SHA-256 match (and a
Git blob match where pinned); the directory is published atomically. Offline
use goes through :func:`verify_model`, which recomputes every checksum and
checks config.json against the pinned architecture facts.
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from cqdp.data.artifacts import (
    file_sha256,
    make_manifest,
    manifest_bytes,
    staging_directory,
    utc_now,
)
from cqdp.data.fetch import Opener, download_verified
from cqdp.data.leakage import Check
from cqdp.hashing import hash_json
from cqdp.inference.config import ModelSpec, model_spec_hash
from cqdp.resources.store import RESOURCE_KIND, RESOURCE_MANIFEST, ResourceError, offline_requested

BYTES_PER_PARAM = {"float32": 4.0, "float16": 2.0, "bfloat16": 2.0, "int8": 1.0, "int4": 0.5}


class DownloadNotApprovedError(ResourceError):
    """The model configuration does not approve downloading this checkpoint."""


@dataclass(frozen=True)
class ModelFetchOutcome:
    directory: Path
    status: str  # "downloaded" or "verified-existing"
    files: int
    bytes: int


def model_dir(spec: ModelSpec, data_root: Path) -> Path:
    return data_root / "resources" / "llm" / spec.directory_name / spec.revision


def files_sha256(spec: ModelSpec) -> str:
    return hash_json([f.model_dump(mode="json") for f in spec.files])


def _check_blob(path: Path, expected: str | None) -> None:
    if expected is None:
        return
    data = path.read_bytes()
    blob = hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False)
    if blob.hexdigest() != expected:
        raise ResourceError(f"{path.name} does not match its Git blob identifier")


def fetch_model(
    spec: ModelSpec,
    data_root: Path,
    *,
    opener: Opener = urllib.request.urlopen,
    environ: Mapping[str, str] | None = None,
) -> ModelFetchOutcome:
    final_dir = model_dir(spec, data_root)
    if final_dir.exists():
        verify_model(spec, data_root)
        return ModelFetchOutcome(final_dir, "verified-existing", 0, 0)
    if not spec.download_approved:
        raise DownloadNotApprovedError(
            f"{spec.repo_id} is a {spec.role} whose download is not approved "
            "(download_approved: false); approve the compute and resource plan first"
        )
    if offline_requested(environ):
        raise ResourceError("offline mode is set (CQDP_OFFLINE or HF_HUB_OFFLINE); not downloading")
    total = 0
    with staging_directory(final_dir) as staging:
        for pinned in spec.files:
            target = staging / Path(*PurePosixPath(pinned.path).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            sha256, size = download_verified(
                spec.url(pinned.path), target, pinned.size_bytes, pinned.sha256, opener
            )
            if (sha256, size) != (pinned.sha256, pinned.size_bytes) or not target.is_file():
                raise ResourceError(
                    f"{pinned.path} failed verification: expected {pinned.size_bytes} bytes with "
                    f"SHA-256 {pinned.sha256}, got {size} bytes with SHA-256 {sha256}"
                )
            _check_blob(target, pinned.git_blob_sha1)
            total += size
        _check_config(spec, staging)
        deterministic = {"generative_model": spec.model_dump(mode="json")}
        manifest = make_manifest(
            RESOURCE_KIND,
            f"res_llm_{spec.revision[:16]}",
            {"resource": "llm", **deterministic},
            {"retrieved_at": utc_now()},
        )
        (staging / RESOURCE_MANIFEST).write_bytes(manifest_bytes(manifest))
        staging.rename(final_dir)
    return ModelFetchOutcome(final_dir, "downloaded", len(spec.files), total)


def _check_config(spec: ModelSpec, directory: Path) -> dict[str, Any]:
    config = json.loads((directory / "config.json").read_bytes())
    facts = spec.facts
    expected = {
        "architectures": [facts.architecture],
        "model_type": facts.model_type,
        "num_hidden_layers": facts.num_hidden_layers,
        "hidden_size": facts.hidden_size,
        "num_attention_heads": facts.num_attention_heads,
        "num_key_value_heads": facts.num_key_value_heads,
        "vocab_size": facts.vocab_size,
        "max_position_embeddings": facts.max_position_embeddings,
        "tie_word_embeddings": facts.tie_word_embeddings,
    }
    wrong = sorted(k for k, v in expected.items() if config.get(k) != v)
    if wrong:
        raise ResourceError(f"config.json disagrees with the pinned facts: {wrong}")
    if config.get("auto_map"):
        raise ResourceError("config.json requests remote code (auto_map); refused")
    return dict(config)


def verify_model(spec: ModelSpec, data_root: Path) -> Path:
    """Recompute every checksum of the local copy; return its directory."""
    directory = model_dir(spec, data_root)
    path = directory / RESOURCE_MANIFEST
    if not path.is_file():
        raise ResourceError(f"{directory}: model is missing or incomplete; run `cqdp models fetch`")
    manifest = json.loads(path.read_bytes())
    if manifest.get("deterministic", {}).get("generative_model") != spec.model_dump(mode="json"):
        raise ResourceError(f"{directory}: manifest describes a different model pin")
    for pinned in spec.files:
        file = directory / Path(*PurePosixPath(pinned.path).parts)
        if not file.is_file():
            raise ResourceError(f"{directory}: {pinned.path} is missing")
        if file.stat().st_size != pinned.size_bytes or file_sha256(file) != pinned.sha256:
            raise ResourceError(f"{directory}: {pinned.path} does not match its pin")
    _check_config(spec, directory)
    return directory


def validate_model_resources(
    spec: ModelSpec, data_root: Path, versions: Mapping[str, str | None]
) -> list[Check]:
    checks: list[Check] = []
    try:
        verify_model(spec, data_root)
        checks.append(Check("model_checksums", True, f"{spec.repo_id}@{spec.revision[:12]}"))
    except ResourceError as exc:
        checks.append(Check("model_checksums", False, str(exc)))
    for package in ("torch", "transformers", "safetensors"):
        installed = versions.get(package)
        checks.append(
            Check(
                f"{package}_installed",
                installed is not None,
                installed
                or "not installed; install the inference extra (uv sync --extra inference)",
            )
        )
    return checks


# --- theoretical resource estimates ---------------------------------------------------


def estimate_memory(
    spec: ModelSpec, precision: str, context_tokens: int, batch_size: int = 1
) -> dict[str, Any]:
    """Theoretical memory for weights and KV cache; not a measurement.

    Weights: parameters x bytes per parameter. 8-bit and 4-bit add an assumed 5%
    for quantisation scales and unquantised layers. KV cache: 2 (keys and values)
    x layers x KV heads x head dimension x tokens x batch x bytes (16-bit for
    16-bit and quantised models, 32-bit for float32). The runtime overhead
    (activations, framework, allocator) is an assumed 20% of weights + cache.
    """
    if precision not in BYTES_PER_PARAM:
        raise ValueError(f"unknown precision {precision!r}")
    facts = spec.facts
    weights = facts.parameters * BYTES_PER_PARAM[precision]
    if precision in ("int8", "int4"):
        weights *= 1.05
    kv_bytes = 4.0 if precision == "float32" else 2.0
    kv = (
        2
        * facts.num_hidden_layers
        * facts.num_key_value_heads
        * facts.head_dim
        * context_tokens
        * batch_size
        * kv_bytes
    )
    overhead = 0.2 * (weights + kv)
    gib = 1024**3
    return {
        "model": spec.key,
        "precision": precision,
        "context_tokens": context_tokens,
        "batch_size": batch_size,
        "weights_gib": round(weights / gib, 2),
        "kv_cache_gib": round(kv / gib, 3),
        "kv_cache_bytes_per_token": int(kv / max(context_tokens * batch_size, 1)),
        "overhead_gib_assumed": round(overhead / gib, 2),
        "total_gib": round((weights + kv + overhead) / gib, 2),
        "download_gib": round(spec.total_bytes / gib, 2),
        "kind": "theoretical_estimate",
    }


def describe_spec(spec: ModelSpec) -> dict[str, Any]:
    return {
        "key": spec.key,
        "role": spec.role,
        "download_approved": spec.download_approved,
        "repo_id": spec.repo_id,
        "revision": spec.revision,
        "license": spec.license,
        "gated": spec.gated,
        "architecture": spec.facts.architecture,
        "parameters": spec.facts.parameters,
        "context_window": spec.context_window,
        "native_dtype": spec.facts.native_dtype,
        "files": len(spec.files),
        "download_bytes": spec.total_bytes,
        "spec_hash": model_spec_hash(spec),
    }
