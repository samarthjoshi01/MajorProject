"""Acquisition and offline verification of pinned model resources.

``fetch_resources`` is the only Phase 2 function that uses the network. It
downloads each pinned file through the Phase 1 verified-download routine
(streamed, size-capped, accepted only on a SHA-256 match) into a staging
directory and publishes the resource directory atomically, so an interrupted
fetch leaves nothing behind. The spaCy wheel is unpacked with path-traversal
protection and every unpacked file is checked against the wheel's own RECORD.

Everything else works offline: :func:`verify_spacy_model` and
:func:`verify_sentence_encoder` recompute every checksum of the local copy and
return its path only if all of them match.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import os
import urllib.request
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from cqdp.data.artifacts import (
    ArtifactError,
    describe_bytes,
    file_sha256,
    make_manifest,
    manifest_bytes,
    staging_directory,
    utc_now,
)
from cqdp.data.fetch import Opener, download_verified
from cqdp.data.leakage import Check
from cqdp.resources.config import HubModelResource, ResourcesConfig, SpacyModelResource

RESOURCE_MANIFEST = "resource_manifest.json"
RESOURCE_KIND = "model_resource"
OFFLINE_FLAGS = ("CQDP_OFFLINE", "HF_HUB_OFFLINE")
_TRUE = frozenset({"1", "true", "yes", "on"})
RESOURCE_NAMES = ("spacy", "encoder")


class ResourceError(ArtifactError):
    """A model resource is missing, cannot be fetched or fails verification."""


@dataclass(frozen=True)
class FetchOutcome:
    name: str
    directory: Path
    status: str  # "downloaded" or "verified-existing"
    files: int
    bytes: int


def spacy_resource_dir(resource: SpacyModelResource, data_root: Path) -> Path:
    return data_root / "resources" / "spacy" / f"{resource.label}-{resource.sha256[:12]}"


def spacy_model_data_dir(resource: SpacyModelResource, data_root: Path) -> Path:
    """The unpacked model directory that ``spacy.load`` reads."""
    return spacy_resource_dir(resource, data_root) / "unpacked" / resource.package_data_path


def encoder_resource_dir(resource: HubModelResource, data_root: Path) -> Path:
    return data_root / "resources" / "huggingface" / resource.directory_name / resource.revision


def offline_requested(environ: Mapping[str, str] | None = None) -> bool:
    env = os.environ if environ is None else environ
    return any(env.get(flag, "").strip().lower() in _TRUE for flag in OFFLINE_FLAGS)


# --- wheel handling -----------------------------------------------------------------


def _safe_member(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if name.startswith("/") or "\\" in name or ".." in path.parts or not path.parts:
        raise ResourceError(f"wheel member has an unsafe path: {name!r}")
    return path


def _record_digest(data: bytes, spec: str) -> bool:
    algorithm, _, expected = spec.partition("=")
    if algorithm != "sha256" or not expected:
        return False
    actual = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
    return actual == expected


def verify_wheel_record(archive: zipfile.ZipFile) -> int:
    """Check every member against the wheel's RECORD; return the number checked."""
    records = [n for n in archive.namelist() if n.endswith(".dist-info/RECORD")]
    if len(records) != 1:
        raise ResourceError("the wheel must contain exactly one RECORD file")
    listed: dict[str, tuple[str, str]] = {}
    for row in csv.reader(io.StringIO(archive.read(records[0]).decode("utf-8"))):
        if len(row) != 3:
            raise ResourceError("malformed RECORD row in the wheel")
        listed[row[0]] = (row[1], row[2])
    members = [n for n in archive.namelist() if not n.endswith("/")]
    checked = 0
    for name in members:
        _safe_member(name)
        if name == records[0]:
            continue
        if name not in listed:
            raise ResourceError(f"wheel member {name} is not listed in RECORD")
        spec, size = listed[name]
        data = archive.read(name)
        if not _record_digest(data, spec) or str(len(data)) != size:
            raise ResourceError(f"wheel member {name} does not match its RECORD entry")
        checked += 1
    missing = sorted(set(listed) - set(members))
    if missing:
        raise ResourceError(f"{len(missing)} RECORD entries are missing from the wheel")
    return checked


def _unpack(wheel: Path, target: Path) -> dict[str, dict[str, Any]]:
    described: dict[str, dict[str, Any]] = {}
    with zipfile.ZipFile(wheel) as archive:
        verify_wheel_record(archive)
        for name in archive.namelist():
            if name.endswith("/"):
                continue
            relative = _safe_member(name)
            data = archive.read(name)
            out = target / Path(*relative.parts)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
            described[f"unpacked/{relative.as_posix()}"] = describe_bytes(data)
    return described


# --- fetching -----------------------------------------------------------------------


def _resource_manifest(
    name: str, artifact_id: str, deterministic: Mapping[str, Any], *, downloaded: bool
) -> dict[str, Any]:
    volatile = {"retrieved_at": utc_now()} if downloaded else {"recorded_at": utc_now()}
    return make_manifest(RESOURCE_KIND, artifact_id, {"resource": name, **deterministic}, volatile)


def _fetch_spacy(
    resource: SpacyModelResource, data_root: Path, opener: Opener, offline: bool
) -> FetchOutcome:
    final_dir = spacy_resource_dir(resource, data_root)
    if final_dir.exists():
        verify_spacy_model(resource, data_root)
        return FetchOutcome("spacy", final_dir, "verified-existing", 0, 0)
    if offline:
        raise ResourceError("offline mode is set (CQDP_OFFLINE or HF_HUB_OFFLINE); not downloading")
    with staging_directory(final_dir) as staging:
        wheel = staging / resource.wheel_name
        sha256, size = download_verified(
            resource.url, wheel, resource.size_bytes, resource.sha256, opener
        )
        if (sha256, size) != (resource.sha256, resource.size_bytes) or not wheel.is_file():
            raise ResourceError(
                f"spaCy model wheel failed verification: expected {resource.size_bytes} bytes "
                f"with SHA-256 {resource.sha256}, got {size} bytes with SHA-256 {sha256}"
            )
        files = {resource.wheel_name: {"sha256": sha256, "bytes": size}}
        unpacked = _unpack(wheel, staging / "unpacked")
        meta = _model_meta(staging / "unpacked" / resource.package_data_path)
        _check_meta(resource, meta)
        deterministic = {
            "spacy_model": resource.model_dump(mode="json"),
            "wheel": files[resource.wheel_name],
            "unpacked_files": unpacked,
            "model_meta": {k: meta.get(k) for k in ("lang", "name", "version", "spacy_version")},
        }
        artifact_id = f"res_spacy_{resource.sha256[:16]}"
        manifest = _resource_manifest("spacy", artifact_id, deterministic, downloaded=True)
        (staging / RESOURCE_MANIFEST).write_bytes(manifest_bytes(manifest))
        staging.rename(final_dir)
    return FetchOutcome("spacy", final_dir, "downloaded", len(unpacked) + 1, size)


def _fetch_encoder(
    resource: HubModelResource, data_root: Path, opener: Opener, offline: bool
) -> FetchOutcome:
    final_dir = encoder_resource_dir(resource, data_root)
    if final_dir.exists():
        verify_sentence_encoder(resource, data_root)
        return FetchOutcome("encoder", final_dir, "verified-existing", 0, 0)
    if offline:
        raise ResourceError("offline mode is set (CQDP_OFFLINE or HF_HUB_OFFLINE); not downloading")
    total = 0
    with staging_directory(final_dir) as staging:
        for pinned in resource.files:
            target = staging / Path(*PurePosixPath(pinned.path).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            sha256, size = download_verified(
                resource.url(pinned.path), target, pinned.size_bytes, pinned.sha256, opener
            )
            if (sha256, size) != (pinned.sha256, pinned.size_bytes) or not target.is_file():
                raise ResourceError(
                    f"{pinned.path} failed verification: expected {pinned.size_bytes} bytes with "
                    f"SHA-256 {pinned.sha256}, got {size} bytes with SHA-256 {sha256}"
                )
            if pinned.git_blob_sha1 is not None:
                data = target.read_bytes()
                blob = hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False)
                if blob.hexdigest() != pinned.git_blob_sha1:
                    raise ResourceError(f"{pinned.path} does not match its Git blob identifier")
            total += size
        deterministic = {"sentence_encoder": resource.model_dump(mode="json")}
        artifact_id = f"res_encoder_{resource.revision[:16]}"
        manifest = _resource_manifest("encoder", artifact_id, deterministic, downloaded=True)
        (staging / RESOURCE_MANIFEST).write_bytes(manifest_bytes(manifest))
        staging.rename(final_dir)
    return FetchOutcome("encoder", final_dir, "downloaded", len(resource.files), total)


def fetch_resources(
    config: ResourcesConfig,
    data_root: Path,
    names: tuple[str, ...] = RESOURCE_NAMES,
    *,
    opener: Opener = urllib.request.urlopen,
    environ: Mapping[str, str] | None = None,
) -> list[FetchOutcome]:
    """Download and verify the named resources (``spacy``, ``encoder``)."""
    unknown = sorted(set(names) - set(RESOURCE_NAMES))
    if unknown:
        raise ValueError(f"unknown resources {unknown}; choose from {RESOURCE_NAMES}")
    offline = offline_requested(environ)
    outcomes = []
    if "spacy" in names:
        outcomes.append(_fetch_spacy(config.spacy_model, data_root, opener, offline))
    if "encoder" in names:
        outcomes.append(_fetch_encoder(config.sentence_encoder, data_root, opener, offline))
    return outcomes


# --- offline verification -----------------------------------------------------------


def _model_meta(model_dir: Path) -> dict[str, Any]:
    path = model_dir / "meta.json"
    if not path.is_file():
        raise ResourceError("the spaCy model directory has no meta.json")
    meta = json.loads(path.read_bytes())
    if not isinstance(meta, dict):
        raise ResourceError("the spaCy model meta.json is not an object")
    return meta


def _check_meta(resource: SpacyModelResource, meta: Mapping[str, Any]) -> None:
    expected_name = resource.name.split("_", 1)[1] if "_" in resource.name else resource.name
    if meta.get("lang") != "en" or meta.get("name") != expected_name:
        raise ResourceError("the spaCy model metadata names a different model")
    if meta.get("version") != resource.version:
        raise ResourceError("the spaCy model metadata names a different version")
    if meta.get("spacy_version") != resource.spacy_requirement:
        raise ResourceError("the spaCy model declares a different spaCy requirement")
    components = set(meta.get("components") or [])
    missing = sorted(set(resource.required_components) - components)
    if missing:
        raise ResourceError(f"the spaCy model lacks required components {missing}")


def _load_resource_manifest(directory: Path) -> dict[str, Any]:
    path = directory / RESOURCE_MANIFEST
    if not path.is_file():
        raise ResourceError(
            f"{directory}: resource is missing or incomplete; run `cqdp resources fetch`"
        )
    manifest = json.loads(path.read_bytes())
    if not isinstance(manifest, dict) or manifest.get("kind") != RESOURCE_KIND:
        raise ResourceError(f"{path}: not a resource manifest")
    return manifest


def verify_spacy_model(resource: SpacyModelResource, data_root: Path) -> Path:
    """Recompute every checksum of the local spaCy model; return the model data directory."""
    directory = spacy_resource_dir(resource, data_root)
    manifest = _load_resource_manifest(directory)
    deterministic = manifest["deterministic"]
    if deterministic.get("spacy_model") != resource.model_dump(mode="json"):
        raise ResourceError(f"{directory}: manifest describes a different spaCy model pin")
    wheel = directory / resource.wheel_name
    if not wheel.is_file() or file_sha256(wheel) != resource.sha256:
        raise ResourceError(f"{directory}: the model wheel is missing or does not match its pin")
    for name, expected in sorted(deterministic["unpacked_files"].items()):
        path = directory / Path(*PurePosixPath(name).parts)
        if not path.is_file() or describe_bytes(path.read_bytes()) != expected:
            raise ResourceError(f"{directory}: {name} is missing or modified")
    model_dir = spacy_model_data_dir(resource, data_root)
    _check_meta(resource, _model_meta(model_dir))
    return model_dir


def verify_sentence_encoder(resource: HubModelResource, data_root: Path) -> Path:
    """Recompute every checksum of the local encoder files; return their directory."""
    directory = encoder_resource_dir(resource, data_root)
    manifest = _load_resource_manifest(directory)
    if manifest["deterministic"].get("sentence_encoder") != resource.model_dump(mode="json"):
        raise ResourceError(f"{directory}: manifest describes a different encoder pin")
    for pinned in resource.files:
        path = directory / Path(*PurePosixPath(pinned.path).parts)
        if not path.is_file():
            raise ResourceError(f"{directory}: {pinned.path} is missing")
        if path.stat().st_size != pinned.size_bytes or file_sha256(path) != pinned.sha256:
            raise ResourceError(f"{directory}: {pinned.path} does not match its pin")
    config = json.loads((directory / "config.json").read_bytes())
    if config.get("hidden_size") != resource.embedding_dimension:
        raise ResourceError(f"{directory}: config.json hidden size differs from the pin")
    return directory


def _version_tuple(text: str) -> tuple[int, ...]:
    digits = []
    for part in text.split("."):
        number = "".join(ch for ch in part if ch.isdigit())
        if not number:
            break
        digits.append(int(number))
    return tuple(digits)


def version_satisfies(version: str, requirement: str) -> bool:
    """Whether ``version`` satisfies a ``>=A.B.C,<X.Y[.Z]`` requirement."""
    lower, upper = (part.strip() for part in requirement.split(","))
    return _version_tuple(lower[2:]) <= _version_tuple(version) < _version_tuple(upper[1:])


def validate_resources(
    config: ResourcesConfig, data_root: Path, versions: Mapping[str, str | None]
) -> list[Check]:
    """Offline checks of both resources and of the installed libraries that read them."""
    checks: list[Check] = []
    spacy_version = versions.get("spacy")
    try:
        verify_spacy_model(config.spacy_model, data_root)
        checks.append(Check("spacy_model_checksums", True, config.spacy_model.label))
    except ResourceError as exc:
        checks.append(Check("spacy_model_checksums", False, str(exc)))
    if spacy_version is None:
        checks.append(Check("spacy_installed", False, "install the nlp extra: uv sync --extra nlp"))
    else:
        ok = version_satisfies(spacy_version, config.spacy_model.spacy_requirement)
        checks.append(
            Check(
                "spacy_version_compatible",
                ok,
                f"spaCy {spacy_version}; model needs {config.spacy_model.spacy_requirement}",
            )
        )
    try:
        verify_sentence_encoder(config.sentence_encoder, data_root)
        checks.append(Check("encoder_checksums", True, config.sentence_encoder.repo_id))
    except ResourceError as exc:
        checks.append(Check("encoder_checksums", False, str(exc)))
    for package in ("sentence-transformers", "torch"):
        installed = versions.get(package)
        checks.append(
            Check(
                f"{package}_installed",
                installed is not None,
                installed
                or "not installed; CPU PyTorch is not locked yet, so no embeddings extra "
                "exists (see docs/research/phase2_resources.md)",
            )
        )
    return checks
