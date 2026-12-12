"""Model acquisition, verification and estimates with SYNTHETIC files (no network)."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from conftest import PROJECT_ROOT
from cqdp.inference.config import ModelSpec, load_model_spec
from cqdp.inference.measurement import _proc_status_bytes, process_memory, timed
from cqdp.inference.models import (
    DownloadNotApprovedError,
    describe_spec,
    estimate_memory,
    fetch_model,
    model_dir,
    validate_model_resources,
    verify_model,
)
from cqdp.resources.store import ResourceError

FACTS = {
    "architecture": "Qwen2ForCausalLM",
    "model_type": "qwen2",
    "parameters": 1000,
    "num_hidden_layers": 2,
    "hidden_size": 32,
    "num_attention_heads": 4,
    "num_key_value_heads": 2,
    "vocab_size": 64,
    "max_position_embeddings": 256,
    "native_dtype": "bfloat16",
    "tie_word_embeddings": True,
}


_NOT_IN_CONFIG = ("architecture", "parameters", "native_dtype")


def _config_json(**overrides: Any) -> bytes:
    config = {
        "architectures": [FACTS["architecture"]],
        **{k: v for k, v in FACTS.items() if k not in _NOT_IN_CONFIG},
        **overrides,
    }  # fmt: skip
    return json.dumps(config).encode()


def _spec(files: dict[str, bytes], *, approved: bool = True) -> ModelSpec:
    return ModelSpec.model_validate(
        {
            "schema_version": 1,
            "key": "synthetic-tiny",
            "role": "engineering_smoke",
            "download_approved": approved,
            "repo_id": "synthetic/tiny",
            "revision": "a" * 40,
            "license": "apache-2.0",
            "gated": False,
            "context_window": 256,
            "facts": FACTS,
            "supported_dtypes": {"cpu": ["float32"]},
            "files": [
                {"path": name, "size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                for name, data in files.items()
            ],
        }
    )


FILES = {
    "config.json": _config_json(),
    "tokenizer.json": b'{"synthetic": true}',
    "tokenizer_config.json": b'{"chat_template": "x"}',
    "model.safetensors": b"SYNTHETIC-WEIGHTS",
}


def _serve(spec: ModelSpec, files: dict[str, bytes]) -> Any:
    payloads = {spec.url(name): data for name, data in files.items()}

    def opener(request: Any, timeout: int) -> Any:
        return io.BytesIO(payloads[request.full_url])

    return opener


def test_fetch_verifies_and_publishes_atomically(tmp_path: Path) -> None:
    spec = _spec(FILES)
    outcome = fetch_model(spec, tmp_path, opener=_serve(spec, FILES), environ={})
    assert outcome.status == "downloaded"
    assert outcome.files == 4
    assert verify_model(spec, tmp_path) == model_dir(spec, tmp_path)
    again = fetch_model(spec, tmp_path, opener=_serve(spec, {}), environ={})
    assert again.status == "verified-existing"
    (model_dir(spec, tmp_path) / "model.safetensors").write_bytes(b"TAMPERED-WEIGHTS!")
    with pytest.raises(ResourceError, match="does not match"):
        verify_model(spec, tmp_path)


def test_fetch_refuses_unapproved_offline_and_corrupt_downloads(tmp_path: Path) -> None:
    spec = _spec(FILES, approved=False)
    with pytest.raises(DownloadNotApprovedError, match="not approved"):
        fetch_model(spec, tmp_path, opener=_serve(spec, FILES), environ={})
    spec = _spec(FILES)
    with pytest.raises(ResourceError, match="offline"):
        fetch_model(spec, tmp_path, opener=_serve(spec, FILES), environ={"HF_HUB_OFFLINE": "1"})
    corrupt = dict(FILES, **{"model.safetensors": b"SYNTHETIC-WEIGHTX"})
    with pytest.raises(ResourceError, match="failed verification"):
        fetch_model(spec, tmp_path, opener=_serve(spec, corrupt), environ={})
    assert not model_dir(spec, tmp_path).exists()


@pytest.mark.parametrize(
    ("config", "message"),
    [
        (_config_json(num_hidden_layers=3), "num_hidden_layers"),
        (_config_json(auto_map={"x": "y"}), "remote code"),
    ],
)
def test_config_must_match_pinned_facts_and_request_no_remote_code(
    tmp_path: Path, config: bytes, message: str
) -> None:
    files = dict(FILES, **{"config.json": config})
    spec = _spec(files)
    with pytest.raises(ResourceError, match=message):
        fetch_model(spec, tmp_path, opener=_serve(spec, files), environ={})


def test_missing_model_is_reported_by_validation(tmp_path: Path) -> None:
    spec = _spec(FILES)
    checks = validate_model_resources(
        spec, tmp_path, {"torch": None, "transformers": "5", "safetensors": "1"}
    )
    by_name = {c.name: c for c in checks}
    assert not by_name["model_checksums"].passed
    assert "models fetch" in by_name["model_checksums"].detail
    assert not by_name["torch_installed"].passed
    assert by_name["transformers_installed"].passed


def test_memory_estimates_are_theoretical_and_scale_with_precision() -> None:
    spec = load_model_spec(PROJECT_ROOT / "configs/models/qwen2.5-7b-instruct.yaml")
    bf16 = estimate_memory(spec, "bfloat16", 512)
    fp32 = estimate_memory(spec, "float32", 512)
    int4 = estimate_memory(spec, "int4", 512)
    assert bf16["kind"] == "theoretical_estimate"
    assert bf16["weights_gib"] == round(7615616512 * 2 / 1024**3, 2)
    assert fp32["weights_gib"] == pytest.approx(2 * bf16["weights_gib"], abs=0.02)
    assert int4["weights_gib"] < bf16["weights_gib"] / 3
    # 2 x 28 layers x 4 KV heads x 128 dims x 2 bytes per token
    assert bf16["kv_cache_bytes_per_token"] == 2 * 28 * 4 * 128 * 2
    mistral = load_model_spec(PROJECT_ROOT / "configs/models/mistral-7b-instruct-v0.3.yaml")
    assert (
        estimate_memory(mistral, "bfloat16", 1)["kv_cache_bytes_per_token"] == 2 * 32 * 8 * 128 * 2
    )
    with pytest.raises(ValueError, match="precision"):
        estimate_memory(spec, "int2", 512)
    assert describe_spec(spec)["download_approved"] is False


def test_spec_round_trips_through_yaml(tmp_path: Path) -> None:
    spec = _spec(FILES)
    path = tmp_path / "m.yaml"
    path.write_text(yaml.safe_dump(spec.model_dump(mode="json")), encoding="utf-8")
    assert load_model_spec(path) == spec


def test_process_memory_and_timer(tmp_path: Path) -> None:
    rss, peak = process_memory()
    if Path("/proc/self/status").is_file():
        assert rss is not None
        assert peak is not None
        assert peak >= rss > 0
    fake = tmp_path / "status"
    fake.write_text("Name:\tx\nVmRSS:\t  1024 kB\n", encoding="ascii")
    assert _proc_status_bytes("VmRSS", fake) == 1024 * 1024
    assert _proc_status_bytes("VmHWM", fake) is None
    assert _proc_status_bytes("VmRSS", tmp_path / "missing") is None
    with timed() as watch:
        sum(range(1000))
    assert watch.elapsed >= 0
