"""Resource-backed tests: the real pinned spaCy model and sentence encoder.

They run only when the resources were fetched and verified (``cqdp resources
fetch``) under the configured data root, and the needed extra is installed;
otherwise they are skipped and say why. They never download anything.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from conftest import PROJECT_ROOT
from cqdp.config import load_config, resolve_runtime_paths
from cqdp.nlp.analysis import analysis_to_dict
from cqdp.resources.config import load_resources_config
from phase2_support import RECORDED_PATH

pytestmark = pytest.mark.resources

RESOURCES = load_resources_config(PROJECT_ROOT / "configs" / "resources" / "resources_v1.yaml")


def _data_root() -> Path:
    return resolve_runtime_paths(
        load_config(PROJECT_ROOT / "configs" / "base.yaml"), PROJECT_ROOT
    ).data_root


@pytest.fixture(scope="module")
def analyzer() -> object:
    pytest.importorskip("spacy")
    from cqdp.nlp.analysis import SpacyAnalyzer, spacy_analyzer_id
    from cqdp.phase2.context import installed_version
    from cqdp.resources.store import ResourceError, verify_spacy_model

    try:
        model_dir = verify_spacy_model(RESOURCES.spacy_model, _data_root())
    except ResourceError as exc:
        pytest.skip(f"spaCy model not fetched: {exc}")
    model = RESOURCES.spacy_model
    return SpacyAnalyzer(
        model_dir, spacy_analyzer_id(model.label, model.sha256, installed_version("spacy") or "")
    )


def test_recorded_parses_match_live_model(analyzer: object) -> None:
    recorded = json.loads(RECORDED_PATH.read_bytes())
    texts = [d["text"] for d in recorded["analyses"]]
    live = analyzer.analyze_many(texts)  # type: ignore[attr-defined]
    for expected, actual in zip(recorded["analyses"], live, strict=True):
        got = analysis_to_dict(actual)
        got["analyzer_id"] = expected["analyzer_id"]
        assert got == expected, expected["text"]


def test_live_model_has_every_required_component(analyzer: object) -> None:
    analysis = analyzer.analyze("Who invented the Krell engine in 1990?")  # type: ignore[attr-defined]
    assert {"tagger", "parser", "ner", "lemmatizer"} <= analysis.components
    assert any(t.dep == "ROOT" for t in analysis.tokens)


@pytest.fixture(scope="module")
def encoder() -> object:
    pytest.importorskip("torch")
    pytest.importorskip("sentence_transformers")
    from cqdp.embeddings.encoder import SentenceTransformerEncoder
    from cqdp.phase2.context import installed_version
    from cqdp.resources.store import ResourceError, verify_sentence_encoder

    try:
        model_dir = verify_sentence_encoder(RESOURCES.sentence_encoder, _data_root())
    except ResourceError as exc:
        pytest.skip(f"encoder not fetched: {exc}")
    versions = {p: installed_version(p) for p in ("torch", "transformers", "sentence-transformers")}
    return SentenceTransformerEncoder(model_dir, RESOURCES.sentence_encoder, versions)


def test_real_encoder_output(encoder: object) -> None:
    texts = ["Who invented the Krell engine?", "Why is the Zorblax bird so rare?", "word " * 400]
    batch = encoder.encode(texts)  # type: ignore[attr-defined]
    assert all(len(v) == 384 for v in batch.vectors)
    assert all(math.isfinite(x) for v in batch.vectors for x in v)
    assert all(abs(math.sqrt(sum(x * x for x in v)) - 1) < 1e-4 for v in batch.vectors)
    assert batch.truncated == [False, False, True]
    single = encoder.encode(texts[:1]).vectors[0]  # type: ignore[attr-defined]
    assert max(abs(a - b) for a, b in zip(single, batch.vectors[0], strict=True)) < 1e-5


def test_real_encoder_is_frozen_and_matches_plain_sentence_transformers(encoder: object) -> None:
    from sentence_transformers import SentenceTransformer

    from cqdp.resources.store import verify_sentence_encoder

    model = encoder._model  # type: ignore[attr-defined]
    assert model.training is False
    assert not any(p.requires_grad for p in model.parameters())
    texts = ["Who invented the Krell engine?", "What do Vellish farmers plant in winter?"]
    ours = encoder.encode(texts).vectors  # type: ignore[attr-defined]
    model_dir = verify_sentence_encoder(RESOURCES.sentence_encoder, _data_root())
    plain = SentenceTransformer(str(model_dir), device="cpu", local_files_only=True).encode(
        texts, normalize_embeddings=True
    )
    differences = [
        abs(a - float(b))
        for u, v in zip(ours, plain, strict=True)
        for a, b in zip(u, v, strict=True)
    ]
    assert max(differences) < 1e-5
