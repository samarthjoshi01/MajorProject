"""Resource pins, wheel verification, offline fetching rules and statistics.

Downloads are simulated with an in-memory opener built from SYNTHETIC bytes;
no network is used and no real model file is involved.
"""

from __future__ import annotations

import base64
import hashlib
import io
import zipfile
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from conftest import PROJECT_ROOT
from cqdp.resources.config import HubModelResource, load_resources_config
from cqdp.resources.store import (
    ResourceError,
    fetch_resources,
    offline_requested,
    validate_resources,
    verify_wheel_record,
    version_satisfies,
)
from cqdp.stats import cluster_bootstrap_mean, cohen_kappa, paired_summary, wilson_interval

CONFIG = load_resources_config(PROJECT_ROOT / "configs" / "resources" / "resources_v1.yaml")


def test_pinned_resources_are_what_was_approved() -> None:
    assert CONFIG.spacy_model.version == "3.8.0"
    assert (
        CONFIG.spacy_model.sha256
        == "1932429db727d4bff3deed6b34cfc05df17794f4a52eeb26cf8928f7c1a0fb85"
    )
    enc = CONFIG.sentence_encoder
    assert enc.repo_id == "sentence-transformers/all-MiniLM-L6-v2"
    assert enc.embedding_dimension == 384
    assert len(enc.revision) == 40
    assert [f.path for f in enc.files if f.path.endswith(".safetensors")] == ["model.safetensors"]
    assert not [f.path for f in enc.files if f.path.endswith((".bin", ".h5", ".onnx", ".ot"))]


def _hub(files: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "repo_id": "a/b",
        "revision": "0" * 40,
        "license": "apache-2.0",
        "embedding_dimension": 4,
        "max_seq_length": 8,
        "files": files,
    }


def _file(path: str) -> dict[str, Any]:
    return {"path": path, "size_bytes": 1, "sha256": "0" * 64}


@pytest.mark.parametrize(
    "files",
    [
        [_file("pytorch_model.bin"), _file("model.safetensors")],
        [_file("config.json")],
        [_file("model.safetensors"), _file("model.safetensors")],
    ],
)
def test_unsafe_or_incomplete_encoder_pins_are_rejected(files: list[dict[str, Any]]) -> None:
    with pytest.raises(ValidationError):
        HubModelResource.model_validate(_hub(files))


def _wheel(
    members: dict[str, bytes], *, tamper: str | None = None, extra: str | None = None
) -> zipfile.ZipFile:
    buffer = io.BytesIO()
    record_lines = []
    for name, data in members.items():
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
        record_lines.append(f"{name},sha256={digest},{len(data)}")
    record_lines.append("pkg-1.0.dist-info/RECORD,,")
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, b"tampered" if name == tamper else data)
        if extra:
            archive.writestr(extra, b"x")
        archive.writestr("pkg-1.0.dist-info/RECORD", "\n".join(record_lines) + "\n")
    buffer.seek(0)
    return zipfile.ZipFile(buffer)


SYNTHETIC_MEMBERS = {"pkg/__init__.py": b"# synthetic\n", "pkg/data.txt": b"synthetic data\n"}


def test_wheel_record_verification() -> None:
    assert verify_wheel_record(_wheel(SYNTHETIC_MEMBERS)) == 2
    with pytest.raises(ResourceError, match="does not match"):
        verify_wheel_record(_wheel(SYNTHETIC_MEMBERS, tamper="pkg/data.txt"))
    with pytest.raises(ResourceError, match="not listed"):
        verify_wheel_record(_wheel(SYNTHETIC_MEMBERS, extra="pkg/extra.txt"))
    with pytest.raises(ResourceError, match="unsafe"):
        verify_wheel_record(_wheel({"../evil.py": b"x"}))


def test_offline_flags_block_fetching(tmp_path: Path) -> None:
    assert offline_requested({"CQDP_OFFLINE": "1"})
    assert offline_requested({"HF_HUB_OFFLINE": "true"})
    assert not offline_requested({})

    def opener(*args: object, **kwargs: object) -> Any:
        raise AssertionError("no download may be attempted offline")

    with pytest.raises(ResourceError, match="offline"):
        fetch_resources(CONFIG, tmp_path, ("spacy",), opener=opener, environ={"CQDP_OFFLINE": "1"})
    with pytest.raises(ResourceError, match="offline"):
        fetch_resources(
            CONFIG, tmp_path, ("encoder",), opener=opener, environ={"HF_HUB_OFFLINE": "1"}
        )
    with pytest.raises(ValueError, match="unknown resources"):
        fetch_resources(CONFIG, tmp_path, ("bert",), opener=opener, environ={})


def test_corrupted_download_is_refused_and_leaves_nothing(tmp_path: Path) -> None:
    from cqdp.data.fetch import FetchError

    def opener(request: Any, timeout: int) -> Any:
        return io.BytesIO(b"SYNTHETIC wrong bytes")

    with pytest.raises((ResourceError, FetchError)):
        fetch_resources(CONFIG, tmp_path, ("spacy",), opener=opener, environ={})
    assert not list((tmp_path / "resources").rglob("*.whl"))


def test_missing_resources_fail_validation(tmp_path: Path) -> None:
    checks = {c.name: c.passed for c in validate_resources(CONFIG, tmp_path, {"spacy": "3.8.21"})}
    assert checks["spacy_model_checksums"] is False
    assert checks["encoder_checksums"] is False
    assert checks["spacy_version_compatible"] is True
    assert checks["torch_installed"] is False


def test_version_ranges() -> None:
    assert version_satisfies("3.8.21", ">=3.8.0,<3.9.0")
    assert not version_satisfies("3.9.0", ">=3.8.0,<3.9.0")
    assert not version_satisfies("3.7.5", ">=3.8.0,<3.9.0")


def test_wilson_interval() -> None:
    low, high = wilson_interval(126, 140)
    assert 0.83 < low < 0.85 < 0.9 < high < 0.95
    assert wilson_interval(10, 10)[0] < 0.85
    with pytest.raises(ValueError, match="positive"):
        wilson_interval(1, 0)
    with pytest.raises(ValueError, match="between"):
        wilson_interval(3, 2)


def test_cluster_bootstrap_resamples_groups() -> None:
    pytest.importorskip("numpy")
    values = [1.0, 1.0, 0.0, 0.0, 1.0, 0.0]
    clusters = ["a", "a", "b", "b", "c", "c"]
    interval = cluster_bootstrap_mean(values, clusters, seed=1)
    assert interval is not None
    assert interval[0] <= 0.5 <= interval[1]
    assert interval == cluster_bootstrap_mean(values, clusters, seed=1)
    assert cluster_bootstrap_mean([1.0, 2.0], ["a", "a"], seed=1) is None
    summary = paired_summary([1.0, 1.0, 2.0], ["a", "b", "c"], seed=2)
    assert summary["n"] == 3
    assert summary["share_increase"] == 1.0
    assert paired_summary([], [], seed=2) == {"n": 0}


def test_cohen_kappa() -> None:
    assert cohen_kappa(["a", "b", "a", "b"], ["a", "b", "a", "b"]) == 1.0
    assert cohen_kappa([], []) is None
    assert cohen_kappa(["a", "a"], ["a", "a"]) is None
    with pytest.raises(ValueError, match="same items"):
        cohen_kappa(["a"], ["a", "b"])


# --- successful fetch and offline re-verification, with SYNTHETIC files -------------


def _synthetic_spacy_wheel() -> bytes:
    meta = (
        b'{"lang": "en", "name": "core_web_sm", "version": "3.8.0", '
        b'"spacy_version": ">=3.8.0,<3.9.0", "components": ["tok2vec", "tagger", "parser", '
        b'"attribute_ruler", "lemmatizer", "ner"]}'
    )
    members = {
        "en_core_web_sm/en_core_web_sm-3.8.0/meta.json": meta,
        "en_core_web_sm/__init__.py": b"# SYNTHETIC\n",
    }
    archive = _wheel(members)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as out:
        for name in archive.namelist():
            out.writestr(name, archive.read(name))
    return buffer.getvalue()


def _serve(payloads: dict[str, bytes]) -> Any:
    def opener(request: Any, timeout: int) -> Any:
        return io.BytesIO(payloads[request.full_url])

    return opener


def test_synthetic_spacy_wheel_is_fetched_verified_and_tamper_checked(tmp_path: Path) -> None:
    from cqdp.resources.store import verify_spacy_model

    data = _synthetic_spacy_wheel()
    pin = CONFIG.spacy_model.model_copy(
        update={"sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}
    )
    config = CONFIG.model_copy(update={"spacy_model": pin})
    (outcome,) = fetch_resources(
        config, tmp_path, ("spacy",), opener=_serve({pin.url: data}), environ={}
    )
    assert outcome.status == "downloaded"
    model_dir = verify_spacy_model(pin, tmp_path)
    assert (model_dir / "meta.json").is_file()
    (again,) = fetch_resources(
        config, tmp_path, ("spacy",), opener=_serve({}), environ={"CQDP_OFFLINE": "1"}
    )
    assert again.status == "verified-existing"
    (model_dir / "meta.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ResourceError, match="modified"):
        verify_spacy_model(pin, tmp_path)


def test_synthetic_encoder_files_are_fetched_and_verified(tmp_path: Path) -> None:
    from cqdp.resources.store import verify_sentence_encoder

    files = {"config.json": b'{"hidden_size": 4}', "model.safetensors": b"SYNTHETIC-weights"}
    pins = []
    for path, data in files.items():
        blob = hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()
        pins.append(
            {
                "path": path,
                "size_bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "git_blob_sha1": blob,
            }
        )
    resource = HubModelResource.model_validate(_hub(pins))
    config = CONFIG.model_copy(update={"sentence_encoder": resource})
    payloads = {resource.url(p): d for p, d in files.items()}
    (outcome,) = fetch_resources(
        config, tmp_path, ("encoder",), opener=_serve(payloads), environ={}
    )
    assert outcome.status == "downloaded"
    assert outcome.files == 2
    directory = verify_sentence_encoder(resource, tmp_path)
    (directory / "model.safetensors").write_bytes(b"SYNTHETIC-other!!")
    with pytest.raises(ResourceError, match="does not match"):
        verify_sentence_encoder(resource, tmp_path)


def test_wrong_model_metadata_is_refused(tmp_path: Path) -> None:
    from cqdp.resources.store import _check_meta

    good = {
        "lang": "en",
        "name": "core_web_sm",
        "version": "3.8.0",
        "spacy_version": ">=3.8.0,<3.9.0",
        "components": CONFIG.spacy_model.required_components,
    }
    _check_meta(CONFIG.spacy_model, good)
    for change in (
        {"lang": "de"},
        {"version": "3.7.1"},
        {"spacy_version": ">=3.7.0,<3.8.0"},
        {"components": ["ner"]},
    ):
        with pytest.raises(ResourceError):
            _check_meta(CONFIG.spacy_model, {**good, **change})
