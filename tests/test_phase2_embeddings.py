"""Embedding stage and encoder interface.

``HashEncoder`` below is a MOCK: a deterministic stand-in that turns text into
unit vectors. Tests using it check the stage's bookkeeping (shape, order,
truncation records, repeatability checks, artifacts); they are not evidence
that the real encoder works. Real-encoder tests are in test_phase2_live.py and
run only when CPU torch, sentence-transformers and the verified model files are present.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from conftest import PROJECT_ROOT, SyntheticProject
from cqdp.cli import main
from cqdp.embeddings.encoder import (
    EncodedBatch,
    EncoderUnavailableError,
    SentenceTransformerEncoder,
    check_vectors,
    encoder_identity,
    model_settings,
)
from cqdp.resources.config import load_resources_config
from phase2_support import make_phase2_project, phase2_args

RESOURCES = load_resources_config(PROJECT_ROOT / "configs" / "resources" / "resources_v1.yaml")


class HashEncoder:
    """MOCK encoder (see module docstring)."""

    def __init__(self, dimension: int = 8, max_tokens: int = 8, noise: float = 0.0) -> None:
        self.dimension = dimension
        self._max = max_tokens
        self._noise = noise
        self._calls = 0

    @property
    def encoder_id(self) -> str:
        return "enc_mock000000000000"

    @property
    def settings(self) -> dict[str, Any]:
        return {
            "mock": True,
            "normalize_l2": True,
            "max_seq_length": self._max,
            "dimension": self.dimension,
        }

    def _vector(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode()).digest()
        raw = [digest[i] - 127.5 + (self._noise * self._calls) for i in range(self.dimension)]
        norm = math.sqrt(sum(x * x for x in raw))
        return [x / norm for x in raw]

    def encode(self, texts: Sequence[str]) -> EncodedBatch:
        self._calls += 1
        lengths = [len(t.split()) + 2 for t in texts]
        return EncodedBatch(
            [self._vector(t) for t in texts], lengths, [n > self._max for n in lengths]
        )


def test_vector_checks() -> None:
    good = [[1.0, 0.0], [0.6, 0.8]]
    assert check_vectors(good, 2, normalized=True) == []
    assert check_vectors([[1.0]], 2, normalized=True) == ["row 0: dimension 1 != 2"]
    assert check_vectors([[float("nan"), 0.0]], 2, normalized=False) == ["row 0: non-finite value"]
    assert check_vectors([[2.0, 0.0]], 2, normalized=True) == ["row 0: L2 norm is not 1"]
    assert check_vectors([[2.0, 0.0]], 2, normalized=False) == []


def test_settings_come_from_the_pinned_files(tmp_path: Path) -> None:
    (tmp_path / "1_Pooling").mkdir()
    (tmp_path / "1_Pooling" / "config.json").write_text(
        json.dumps(
            {
                "word_embedding_dimension": 384,
                "pooling_mode_mean_tokens": True,
                "pooling_mode_cls_token": False,
            }
        )
    )
    (tmp_path / "modules.json").write_text(
        json.dumps([{"type": "sentence_transformers.models.Normalize"}])
    )
    (tmp_path / "sentence_bert_config.json").write_text(
        json.dumps({"max_seq_length": 256, "do_lower_case": False})
    )
    settings = model_settings(tmp_path, RESOURCES.sentence_encoder)
    assert settings["pooling"] == ["mean_tokens"]
    assert settings["normalize_l2"] is True
    assert settings["max_seq_length"] == 256
    assert settings["dimension"] == 384
    assert settings["device"] == "cpu"
    a = encoder_identity(settings, 32, 1, {"torch": "2.0"})
    assert a == encoder_identity(settings, 32, 1, {"torch": "2.0"})
    assert a != encoder_identity(settings, 32, 1, {"torch": "2.1"})


def test_missing_extra_gives_a_clear_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "torch", None)
    with pytest.raises(EncoderUnavailableError, match="sentence-transformers are not installed"):
        SentenceTransformerEncoder(tmp_path, RESOURCES.sentence_encoder, {})


def test_offline_environment_disables_hub_access(monkeypatch: pytest.MonkeyPatch) -> None:
    from cqdp.phase2.context import offline_environment

    for flag in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE"):
        monkeypatch.delenv(flag, raising=False)
    offline_environment()
    import os

    assert os.environ["HF_HUB_OFFLINE"] == "1"
    assert os.environ["TRANSFORMERS_OFFLINE"] == "1"


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SyntheticProject:
    pytest.importorskip("wordfreq")
    pytest.importorskip("numpy")
    p = make_phase2_project(tmp_path, monkeypatch)
    assert main(phase2_args("interventions", "generate")) == 0
    return p


def _context() -> Any:
    from cqdp.phase2.context import Phase2Args, Phase2Context

    return Phase2Context(
        Phase2Args(
            project_config=Path("configs/base.yaml"),
            data_config=Path("configs/data/synthetic.yaml"),
            split_config=Path("configs/data/split.yaml"),
            resources_config=Path("configs/resources/resources_v1.yaml"),
            operators_config=Path("configs/interventions/operators_v1.yaml"),
        )
    )


def test_encode_stage_writes_a_verified_keyed_artifact(project: SyntheticProject) -> None:
    from cqdp.phase2.embed import load_embeddings, run_encode, validate_embeddings

    ctx = _context()
    encoder = HashEncoder()
    directory, manifest, status = run_encode(ctx, "pilot", encoder)
    assert status == "created"
    _, index, array = load_embeddings(directory)
    assert array.shape == (len(index), encoder.dimension)
    assert array.dtype.name == "float32"
    assert [row["query_key"] for row in index] == sorted(row["query_key"] for row in index)
    assert (
        manifest["deterministic"]["counts"]["truncated"]
        == sum(row["truncated"] for row in index)
        > 0
    )
    assert all(c.passed for c in validate_embeddings(ctx, "pilot", encoder))
    assert run_encode(ctx, "pilot", encoder)[2] == "unchanged"


def test_unrepeatable_encoders_are_rejected(project: SyntheticProject) -> None:
    from cqdp.data.artifacts import ArtifactError
    from cqdp.phase2.embed import run_encode

    with pytest.raises(ArtifactError, match="re-encoding differs"):
        run_encode(_context(), "pilot", HashEncoder(noise=0.5))


def test_input_order_is_preserved() -> None:
    encoder = HashEncoder()
    texts = ["alpha?", "beta?", "gamma?"]
    forward = encoder.encode(texts).vectors
    backward = encoder.encode(list(reversed(texts))).vectors
    assert forward == list(reversed(backward))


def test_cli_reports_a_missing_encoder_resource(
    project: SyntheticProject, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(phase2_args("embeddings", "encode")) == 2
    assert "error" in capsys.readouterr().err
