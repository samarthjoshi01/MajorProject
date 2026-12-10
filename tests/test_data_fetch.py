"""Acquisition: pinned checksum verification, resumability and no partial files.

Network access is blocked in the test suite; a fake opener serves SYNTHETIC bytes.
"""

from __future__ import annotations

import hashlib
import io
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from conftest import SyntheticProject
from cqdp.data.artifacts import ArtifactConflictError
from cqdp.data.fetch import FETCH_MANIFEST, FetchError, fetch_source, raw_file_path


class _Response(io.BytesIO):
    pass


def _opener(payload: bytes, calls: list[str]) -> Callable[..., Any]:
    def open_(request: Any, timeout: float) -> _Response:
        calls.append(request.full_url)
        assert request.get_header("User-agent", "").startswith("cqdp/")
        return _Response(payload)

    return open_


@pytest.fixture
def project(synthetic_project: Callable[..., SyntheticProject]) -> SyntheticProject:
    p = synthetic_project()
    p.raw_path.rename(p.root / "served.parquet")  # the "server" copy; nothing on disk yet
    return p


def _payload(project: SyntheticProject) -> bytes:
    return (project.root / "served.parquet").read_bytes()


def test_download_verifies_and_records_provenance(project: SyntheticProject) -> None:
    calls: list[str] = []
    result = fetch_source(
        project.data_config, project.data_root, opener=_opener(_payload(project), calls), environ={}
    )
    assert result.status == "downloaded"
    assert calls == [project.data_config.dataset.file.url]
    assert result.path.read_bytes() == _payload(project)
    manifest = json.loads((result.path.parent / FETCH_MANIFEST).read_bytes())
    assert (
        manifest["deterministic"]["source"]["revision"] == project.data_config.dataset.file.revision
    )
    assert "retrieved_at" in manifest["volatile"]
    assert [p.name for p in result.path.parent.iterdir() if p.name.endswith(".part")] == []


def test_existing_verified_file_is_reused_without_network(project: SyntheticProject) -> None:
    calls: list[str] = []
    fetch_source(
        project.data_config, project.data_root, opener=_opener(_payload(project), calls), environ={}
    )
    manifest_before = (
        raw_file_path(project.data_config, project.data_root).parent / FETCH_MANIFEST
    ).read_bytes()
    result = fetch_source(
        project.data_config,
        project.data_root,
        opener=_opener(b"", calls),
        environ={"HF_HUB_OFFLINE": "1"},
    )
    assert result.status == "verified-existing"
    assert len(calls) == 1
    manifest_after = (result.path.parent / FETCH_MANIFEST).read_bytes()
    assert manifest_after == manifest_before  # first retrieval time is kept


def test_corrupted_download_leaves_no_file(project: SyntheticProject) -> None:
    payload = bytearray(_payload(project))
    payload[10] ^= 0xFF
    with pytest.raises(FetchError, match="failed verification"):
        fetch_source(
            project.data_config, project.data_root, opener=_opener(bytes(payload), []), environ={}
        )
    target = raw_file_path(project.data_config, project.data_root)
    assert not target.exists()
    assert list(target.parent.iterdir()) == []


def test_oversized_download_is_aborted(project: SyntheticProject) -> None:
    with pytest.raises(FetchError, match="exceeded the pinned size"):
        fetch_source(
            project.data_config,
            project.data_root,
            opener=_opener(_payload(project) + b"x" * 100_000, []),
            environ={},
        )
    assert not raw_file_path(project.data_config, project.data_root).exists()


def test_network_errors_are_reported_without_details(project: SyntheticProject) -> None:
    def failing(request: Any, timeout: float) -> Any:
        raise OSError("https://cdn.example/x?X-Signature=SECRET-TOKEN")

    with pytest.raises(FetchError) as excinfo:
        fetch_source(project.data_config, project.data_root, opener=failing, environ={})
    assert "SECRET-TOKEN" not in str(excinfo.value)
    assert not raw_file_path(project.data_config, project.data_root).exists()


def test_offline_mode_refuses_to_download(project: SyntheticProject) -> None:
    with pytest.raises(FetchError, match="offline mode"):
        fetch_source(
            project.data_config,
            project.data_root,
            opener=_opener(b"", []),
            environ={"HF_HUB_OFFLINE": "1"},
        )


def test_mismatching_existing_file_is_never_overwritten(project: SyntheticProject) -> None:
    target = raw_file_path(project.data_config, project.data_root)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"someone else's file")
    with pytest.raises(ArtifactConflictError, match="not overwritten"):
        fetch_source(
            project.data_config,
            project.data_root,
            opener=_opener(_payload(project), []),
            environ={},
        )
    assert target.read_bytes() == b"someone else's file"


def test_descriptive_metadata_edit_does_not_conflict(project: SyntheticProject) -> None:
    fetch_source(
        project.data_config, project.data_root, opener=_opener(_payload(project), []), environ={}
    )
    source = project.data_config.dataset.model_copy(update={"paper": "Corrected citation text"})
    edited = project.data_config.model_copy(update={"dataset": source})
    result = fetch_source(edited, project.data_root, opener=_opener(b"", []), environ={})
    assert result.status == "verified-existing"
    manifest = json.loads((result.path.parent / FETCH_MANIFEST).read_bytes())
    assert "paper" not in manifest["deterministic"]["dataset"]


def test_conflicting_fetch_manifest_is_never_overwritten(project: SyntheticProject) -> None:
    fetch_source(
        project.data_config, project.data_root, opener=_opener(_payload(project), []), environ={}
    )
    manifest = raw_file_path(project.data_config, project.data_root).parent / FETCH_MANIFEST
    data = json.loads(manifest.read_bytes())
    data["content_hash"] = hashlib.sha256(b"other").hexdigest()
    manifest.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ArtifactConflictError, match="different source"):
        fetch_source(project.data_config, project.data_root, opener=_opener(b"", []), environ={})


def test_default_environment_is_read(
    project: SyntheticProject, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HF_DATASETS_OFFLINE", "true")
    with pytest.raises(FetchError, match="offline mode"):
        fetch_source(project.data_config, project.data_root, opener=_opener(b"", []))


def test_raw_path_layout(project: SyntheticProject) -> None:
    path = raw_file_path(project.data_config, Path("root"))
    revision = project.data_config.dataset.file.revision
    assert path.as_posix() == f"root/raw/synthetic/generation/{revision}/validation.parquet"
