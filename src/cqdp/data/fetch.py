"""Download one pinned source file and verify it (the only networked stage).

The file is identified by repository, immutable commit and path, and accepted
only if its size and SHA-256 equal the values pinned in the data config. A
verified file already on disk is reused, so the command is repeatable and
resumable; a file on disk with different content is never overwritten.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO

from cqdp import __version__
from cqdp.data.artifacts import (
    ArtifactConflictError,
    file_sha256,
    make_manifest,
    manifest_bytes,
    utc_now,
    write_bytes_atomic,
)
from cqdp.data.config import DataConfig

FETCH_MANIFEST = "fetch_manifest.json"
_OFFLINE_FLAGS = ("HF_HUB_OFFLINE", "HF_DATASETS_OFFLINE")
_TRUE = frozenset({"1", "true", "yes", "on"})
_CHUNK = 1 << 16

Opener = Callable[..., Any]


class FetchError(RuntimeError):
    """The source file could not be downloaded or failed verification."""


@dataclass(frozen=True)
class FetchResult:
    path: Path
    status: str  # "downloaded" or "verified-existing"
    sha256: str
    size_bytes: int


def raw_file_path(config: DataConfig, data_root: Path) -> Path:
    """Where the pinned source file lives under the data root."""
    source = config.dataset
    name = PurePosixPath(source.file.path).name
    return data_root / "raw" / source.name / source.config / source.file.revision / name


def _offline(environ: Mapping[str, str]) -> bool:
    return any(environ.get(flag, "").strip().lower() in _TRUE for flag in _OFFLINE_FLAGS)


def download_verified(
    url: str, target: Path, expected_size: int, expected_sha256: str, opener: Opener
) -> tuple[str, int]:
    """Stream ``url`` to a temporary file beside ``target``; return its SHA-256 and size.

    The temporary file replaces ``target`` only if size and checksum both match,
    so an interrupted or corrupted download never leaves a file at ``target``.
    """
    request = urllib.request.Request(url, headers={"User-Agent": f"cqdp/{__version__}"})
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".part", dir=target.parent)
    tmp = Path(tmp_name)
    digest = hashlib.sha256()
    size = 0
    try:
        with os.fdopen(fd, "wb") as out:
            try:
                response: BinaryIO = opener(request, timeout=60)
                with response:
                    for chunk in iter(lambda: response.read(_CHUNK), b""):
                        size += len(chunk)
                        if size > expected_size:
                            raise FetchError(
                                f"download exceeded the pinned size of {expected_size} bytes"
                            )
                        digest.update(chunk)
                        out.write(chunk)
            except FetchError:
                raise
            except (OSError, ValueError) as exc:
                # The message is not shown: redirected URLs can carry signed tokens.
                raise FetchError(f"download failed ({type(exc).__name__})") from None
            out.flush()
            os.fsync(out.fileno())
        sha256 = digest.hexdigest()
        if size == expected_size and sha256 == expected_sha256:
            tmp.replace(target)
        return sha256, size
    finally:
        tmp.unlink(missing_ok=True)


def fetch_source(
    config: DataConfig,
    data_root: Path,
    *,
    opener: Opener = urllib.request.urlopen,
    environ: Mapping[str, str] | None = None,
) -> FetchResult:
    """Ensure the pinned source file is present and verified under ``data_root``."""
    env = os.environ if environ is None else environ
    pinned = config.dataset.file
    target = raw_file_path(config, data_root)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        sha256, size = file_sha256(target), target.stat().st_size
        if (sha256, size) != (pinned.sha256, pinned.size_bytes):
            raise ArtifactConflictError(
                f"{target} exists but does not match the pinned checksum; it was not "
                "overwritten. Move it aside and fetch again."
            )
        status = "verified-existing"
    else:
        if _offline(env):
            raise FetchError(
                "offline mode is set (HF_HUB_OFFLINE or HF_DATASETS_OFFLINE); not downloading"
            )
        sha256, size = download_verified(
            pinned.url, target, pinned.size_bytes, pinned.sha256, opener
        )
        if (sha256, size) != (pinned.sha256, pinned.size_bytes):
            raise FetchError(
                f"downloaded file failed verification: expected {pinned.size_bytes} bytes with "
                f"SHA-256 {pinned.sha256}, got {size} bytes with SHA-256 {sha256}"
            )
        status = "downloaded"
    _ensure_fetch_manifest(config, target, downloaded=status == "downloaded")
    return FetchResult(path=target, status=status, sha256=sha256, size_bytes=size)


def _ensure_fetch_manifest(config: DataConfig, target: Path, *, downloaded: bool) -> None:
    """Record provenance beside the raw file; keep the first retrieval time on reruns.

    The manifest holds only what identifies the file's bytes and origin.
    Descriptive metadata (license, paper, upstream) is recorded in the build
    manifest, so correcting a citation does not conflict with a verified file.
    """
    source = config.dataset
    deterministic = {
        "dataset": {
            "name": source.name,
            "config": source.config,
            "split": source.split,
        },
        "source": {
            "repo_id": source.file.repo_id,
            "revision": source.file.revision,
            "path": source.file.path,
            "url": source.file.url,
            "repository_url": source.file.repository_url,
        },
        "file": {
            "name": target.name,
            "sha256": source.file.sha256,
            "bytes": source.file.size_bytes,
        },
    }
    manifest_path = target.parent / FETCH_MANIFEST
    artifact_id = f"raw_{source.file.sha256[:16]}"
    manifest = make_manifest("raw_source", artifact_id, deterministic, {})
    if manifest_path.exists():
        existing = json.loads(manifest_path.read_bytes())
        if existing.get("content_hash") == manifest["content_hash"]:
            return
        raise ArtifactConflictError(
            f"{manifest_path} describes a different source; it was not overwritten"
        )
    volatile: dict[str, str] = {"recorded_by": f"cqdp/{__version__}"}
    if downloaded:
        volatile["retrieved_at"] = utc_now()
    else:
        volatile["recorded_at"] = utc_now()
        volatile["note"] = "the verified file was already present; retrieval time unknown"
    manifest = make_manifest("raw_source", artifact_id, deterministic, volatile)
    write_bytes_atomic(manifest_path, manifest_bytes(manifest))
