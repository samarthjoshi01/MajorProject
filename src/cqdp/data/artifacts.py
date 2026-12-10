"""Versioned, checksummed artifact directories with atomic publication.

Every artifact directory holds data files plus a ``manifest.json`` written last.
The manifest separates a *deterministic* section (inputs, versions, file
checksums, counts) from a *volatile* section (timestamps, Git state, package
versions). The ``content_hash`` covers the deterministic section only, so the
same inputs and protocol always give the same hash, on any machine.

A directory is built in a temporary sibling and renamed into place in one step.
An existing directory is never overwritten: if its content hash matches, the new
copy is discarded; if it differs, publication fails.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterable, Iterator, Mapping
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import Any

from cqdp import __version__
from cqdp.hashing import canonical_json, hash_json, sha256_hex

MANIFEST_NAME = "manifest.json"
MANIFEST_SCHEMA = "cqdp-artifact-manifest-v1"
_TRACKED_PACKAGES = ("pydantic", "PyYAML", "pyarrow")


class ArtifactError(RuntimeError):
    """An artifact is missing, incomplete or fails verification."""


class ArtifactConflictError(ArtifactError):
    """An artifact already exists with different content."""


def jsonl_bytes(rows: Iterable[Mapping[str, Any]]) -> bytes:
    """Serialise rows as canonical JSON Lines: one object per line, LF endings."""
    return b"".join(canonical_json(dict(row)).encode("utf-8") + b"\n" for row in rows)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read a JSON Lines file written by :func:`jsonl_bytes`."""
    rows: list[dict[str, Any]] = []
    with path.open("rb") as handle:
        for number, line in enumerate(handle, start=1):
            try:
                value = json.loads(line)
            except ValueError:
                raise ArtifactError(f"{path.name}: line {number} is not valid JSON") from None
            if not isinstance(value, dict):
                raise ArtifactError(f"{path.name}: line {number} is not a JSON object")
            rows.append(value)
    return rows


def write_bytes_atomic(path: Path, data: bytes) -> None:
    """Write a file so readers see either the old file or the complete new one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        tmp.replace(path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def file_sha256(path: Path, chunk_size: int = 1 << 20) -> str:
    """Return the SHA-256 of a file without loading it into memory at once."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def describe_bytes(data: bytes) -> dict[str, Any]:
    """Checksum entry for a file's content: SHA-256, size and line count."""
    return {"sha256": sha256_hex(data), "bytes": len(data), "lines": data.count(b"\n")}


def git_state(project_root: Path) -> dict[str, Any]:
    """Return the current commit and whether tracked or untracked files differ from it.

    Only the commit hash and a boolean are recorded, never file names. Both are
    ``None`` when Git or a repository is unavailable.
    """
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=project_root,
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        ).stdout.strip()
        status = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=project_root,
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return {"commit": None, "dirty": None}
    return {"commit": commit, "dirty": bool(status.strip())}


def package_versions() -> dict[str, str | None]:
    """Installed versions of the packages that affect Phase 1 outputs."""
    versions: dict[str, str | None] = {"cqdp": __version__}
    for name in _TRACKED_PACKAGES:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    return versions


def utc_now() -> str:
    """Current UTC time in ISO 8601 with seconds precision."""
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def make_manifest(
    kind: str,
    artifact_id: str,
    deterministic: Mapping[str, Any],
    volatile: Mapping[str, Any],
) -> dict[str, Any]:
    """Assemble a manifest whose content hash covers only the deterministic section."""
    body = {"kind": kind, "artifact_id": artifact_id, **deterministic}
    return {
        "manifest_schema": MANIFEST_SCHEMA,
        "kind": kind,
        "artifact_id": artifact_id,
        "content_hash": hash_json(body),
        "deterministic": dict(deterministic),
        "volatile": dict(volatile),
    }


def manifest_bytes(manifest: Mapping[str, Any]) -> bytes:
    """Pretty, stable JSON for manifests that people read and Git tracks."""
    return (json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()


def load_manifest(directory: Path, kind: str) -> dict[str, Any]:
    """Load a manifest and verify its kind, content hash and every listed file."""
    path = directory / MANIFEST_NAME
    if not path.is_file():
        raise ArtifactError(
            f"{directory}: no {MANIFEST_NAME}; the artifact is missing or incomplete"
        )
    try:
        manifest = json.loads(path.read_bytes())
    except ValueError:
        raise ArtifactError(f"{path}: not valid JSON") from None
    if not isinstance(manifest, dict) or manifest.get("manifest_schema") != MANIFEST_SCHEMA:
        raise ArtifactError(f"{path}: unknown manifest schema")
    if manifest.get("kind") != kind:
        raise ArtifactError(f"{path}: expected a {kind} manifest, found {manifest.get('kind')!r}")
    deterministic = manifest.get("deterministic")
    if not isinstance(deterministic, dict):
        raise ArtifactError(f"{path}: missing deterministic section")
    body = {"kind": kind, "artifact_id": manifest.get("artifact_id"), **deterministic}
    if hash_json(body) != manifest.get("content_hash"):
        raise ArtifactError(f"{path}: content hash does not match the manifest body")
    files = deterministic.get("files", {})
    for name, expected in sorted(files.items()):
        file_path = directory / name
        if not file_path.is_file():
            raise ArtifactError(f"{directory}: listed file {name} is missing")
        data = file_path.read_bytes()
        if describe_bytes(data) != expected:
            raise ArtifactError(f"{directory}: {name} does not match its manifest checksum")
    return manifest


@contextlib.contextmanager
def staging_directory(final_dir: Path) -> Iterator[Path]:
    """Yield an empty temporary sibling of ``final_dir``; remove it if an error occurs."""
    final_dir.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{final_dir.name}.", dir=final_dir.parent))
    staging.chmod(0o755)  # mkdtemp creates 0o700; published artifacts are readable by others
    try:
        yield staging
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)


def write_artifact(
    final_dir: Path,
    kind: str,
    artifact_id: str,
    files: Mapping[str, bytes],
    deterministic: Mapping[str, Any],
    volatile: Mapping[str, Any],
) -> tuple[dict[str, Any], str]:
    """Write files plus a manifest and publish them atomically.

    Returns the manifest in effect and ``"created"`` or ``"unchanged"``. Raises
    :class:`ArtifactConflictError` if ``final_dir`` exists with a different
    content hash; nothing is overwritten.
    """
    described = {name: describe_bytes(data) for name, data in sorted(files.items())}
    manifest = make_manifest(kind, artifact_id, {**deterministic, "files": described}, volatile)
    if final_dir.exists():
        return _compare_existing(final_dir, kind, manifest), "unchanged"
    with staging_directory(final_dir) as staging:
        for name, data in files.items():
            (staging / name).write_bytes(data)
        # The manifest is written last: a directory without one is incomplete.
        (staging / MANIFEST_NAME).write_bytes(manifest_bytes(manifest))
        try:
            staging.rename(final_dir)
        except OSError:
            if final_dir.exists():  # another process published first
                return _compare_existing(final_dir, kind, manifest), "unchanged"
            raise
    return manifest, "created"


def _compare_existing(final_dir: Path, kind: str, manifest: Mapping[str, Any]) -> dict[str, Any]:
    existing = load_manifest(final_dir, kind)
    if existing["content_hash"] != manifest["content_hash"]:
        raise ArtifactConflictError(
            f"{final_dir} already exists with different content "
            f"(existing {existing['content_hash'][:12]}, new {manifest['content_hash'][:12]}). "
            "Nothing was overwritten. Move the existing directory aside if it is obsolete."
        )
    return existing
