"""Query analysis and interventions through the API with the REAL pinned spaCy model.

Resource-backed (marker ``resources``): skipped unless ``cqdp resources fetch``
was run for the configured data root. The questions are invented for the test.
"""

from __future__ import annotations

import json

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("spacy")

from api_support import client_for

from conftest import PROJECT_ROOT
from cqdp.api.dependencies import Studio
from cqdp.api.services.presentation import FEATURES, GROUPS
from cqdp.api.settings import StudioSettings
from cqdp.config import load_config, resolve_runtime_paths
from cqdp.features.registry import REGISTRY
from cqdp.resources.config import load_resources_config
from cqdp.resources.store import ResourceError, verify_spacy_model

pytestmark = pytest.mark.resources


@pytest.fixture(scope="module")
def client():  # type: ignore[no-untyped-def]
    data_root = resolve_runtime_paths(
        load_config(PROJECT_ROOT / "configs/base.yaml"), PROJECT_ROOT
    ).data_root
    resources = load_resources_config(PROJECT_ROOT / "configs/resources/resources_v1.yaml")
    try:
        verify_spacy_model(resources.spacy_model, data_root)
    except ResourceError as exc:
        pytest.skip(f"spaCy model not fetched: {exc}")
    settings = StudioSettings(project_root=PROJECT_ROOT, live_inference=False)
    return client_for(Studio(settings))


def test_presentation_covers_the_registry_exactly() -> None:
    assert set(FEATURES) == {s.feature_id for s in REGISTRY}
    assert {s.group for s in REGISTRY} == set(GROUPS)


def test_analysis_groups_all_38_features_without_any_risk_score(client) -> None:  # type: ignore[no-untyped-def]
    body = client.post(
        "/api/query/analyze",
        json={
            "question": "Why didn't anyone here visit the tower in 1990?",
            "include_embedding": False,
        },
    ).json()
    assert body["feature_count"] == 38
    assert [g["group"] for g in body["groups"]] == list(GROUPS)
    features = {f["feature_id"]: f for g in body["groups"] for f in g["features"]}
    assert features["negation.present"]["value"] is True
    assert features["temporal.year_mention_count"]["value"] == 1
    assert features["referential.third_person_pronoun_count"]["heuristic_proxy"] is True
    cues = {t["text"]: t["cues"] for t in body["tokens"]}
    assert "negation" in cues["n't"]
    assert "spatial_deictic" in cues["here"]
    keys = json.dumps(list(body)).lower()
    assert "risk" not in keys
    assert "score" not in keys
    assert "Phase 6" in body["notice"]


def test_adhoc_interventions_and_inapplicable_operators(client) -> None:  # type: ignore[no-untyped-def]
    question = "What happens if you use a cold compress on a burn?"
    mp02 = client.post("/api/query/intervene", json={"question": question, "operator_id": "MP02"})
    body = mp02.json()
    assert body["mode"] == "ad_hoc"
    assert body["applicable"] is True
    assert body["transformed_question"] != question
    assert body["usable_in"] == []
    assert body["human_validation"] == "not_applicable_unaudited"
    assert body["leakage_finding"] == "not_run"
    assert any(d["op"] == "insert" for d in body["diff"])
    mp03 = client.post(
        "/api/query/intervene", json={"question": question, "operator_id": "MP03"}
    ).json()
    assert mp03["applicable"] is False
    assert mp03["transformed_question"] is None
    assert mp03["inapplicability_reasons"]
    both = client.post(
        "/api/query/intervene",
        json={"question": question, "item_id": "item_0123456789abcdef", "operator_id": "MP02"},
    )
    assert both.status_code == 422


def test_operator_catalog_separates_tracks(client) -> None:  # type: ignore[no-untyped-def]
    operators = client.get("/api/interventions/operators").json()["operators"]
    meaning = {o["operator_id"]: o["meaning"] for o in operators}
    assert meaning["MP01"] == "meaning_preserving"
    assert meaning["MA01"] == "meaning_altering"
    assert meaning["ORIGINAL"] == "control"


def test_empty_question_is_rejected(client) -> None:  # type: ignore[no-untyped-def]
    response = client.post("/api/query/analyze", json={"question": "   "})
    assert response.status_code == 422
