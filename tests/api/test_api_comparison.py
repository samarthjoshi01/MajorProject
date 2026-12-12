"""Original-versus-transformed comparison through the API (the Decoding Comparison flow).

The flow the frontend runs: prepare a controlled intervention of a question, show the
transformed text, its difference and the changed features, then run one action on the
original and on the transformed question. Interventions use the REAL pinned spaCy model
(marker ``resources``; skipped when it is not fetched). Generations use the MOCK
backend over SYNTHETIC recorded runs: the tests check the flow, labelling and
separation, never answer quality. The questions are invented for the test.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("spacy")

from api_support import client_for, synthetic_studio, wait_for
from fastapi.testclient import TestClient

from conftest import PROJECT_ROOT
from cqdp.config import load_config, resolve_runtime_paths
from cqdp.resources.config import load_resources_config
from cqdp.resources.store import ResourceError, verify_spacy_model

pytestmark = pytest.mark.resources

QUESTION = "What happens if you use a cold compress on a burn?"


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    data_root = resolve_runtime_paths(
        load_config(PROJECT_ROOT / "configs/base.yaml"), PROJECT_ROOT
    ).data_root
    resources = load_resources_config(PROJECT_ROOT / "configs/resources/resources_v1.yaml")
    try:
        verify_spacy_model(resources.spacy_model, data_root)
    except ResourceError as exc:
        pytest.skip(f"spaCy model not fetched: {exc}")
    studio, _ = synthetic_studio(tmp_path)
    return client_for(studio)


def _prepare(client: TestClient, operator_id: str, question: str = QUESTION) -> dict[str, Any]:
    response = client.post(
        "/api/query/intervene", json={"question": question, "operator_id": operator_id}
    )
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def test_applicable_intervention_gives_text_difference_and_feature_changes(
    client: TestClient,
) -> None:
    variant = _prepare(client, "MP02")
    assert variant["applicable"] is True
    assert variant["original_question"] == QUESTION
    transformed = variant["transformed_question"]
    assert transformed
    assert transformed != QUESTION
    # The word diff reconstructs both texts exactly.
    kept = [d["text"] for d in variant["diff"] if d["op"] != "insert"]
    added = [d["text"] for d in variant["diff"] if d["op"] != "delete"]
    assert " ".join(kept) == QUESTION
    assert " ".join(added) == transformed
    changed = variant["changed_features"]
    assert changed, "a transformation that inserts words must change some feature"
    for row in changed:
        assert row["before"] != row["after"]
        if row["delta"] is not None:
            assert row["delta"] == pytest.approx(
                float(row["after"]) - float(row["before"]), abs=1e-6
            )
    assert variant["automated_check_status"] in ("passed", "failed")
    assert variant["manipulation_check"]["status"]


def test_ad_hoc_variants_are_unaudited_and_never_admitted(client: TestClient) -> None:
    variant = _prepare(client, "MP02")
    assert variant["mode"] == "ad_hoc"
    assert variant["human_validation"] == "not_applicable_unaudited"
    assert variant["usable_in"] == []
    assert variant["quarantined"] is False
    assert variant["leakage_finding"] == "not_run"
    assert "never usable in an experiment" in variant["notice"]


def test_inapplicable_intervention_invents_no_variant(client: TestClient) -> None:
    variant = _prepare(client, "MP03")
    assert variant["applicable"] is False
    assert variant["transformed_question"] is None
    assert variant["inapplicability_reasons"]
    assert "diff" not in variant
    assert "changed_features" not in variant


def test_decoding_comparison_runs_the_same_action_on_both_and_stays_exploratory(
    client: TestClient, tmp_path: Path
) -> None:
    runs_before = client.get("/api/runs").json()["runs"]
    evaluations_before = client.get("/api/experiments/summary").json()
    variant = _prepare(client, "MP02")
    jobs = [
        client.post(
            "/api/inference/generate",
            json={"question": text, "action_id": "A01", "max_new_tokens": 64},
        )
        for text in (variant["original_question"], variant["transformed_question"])
    ]
    assert [j.status_code for j in jobs] == [202, 202]
    done = [wait_for(client, j.json()["job_id"]) for j in jobs]
    assert [d["state"] for d in done] == ["completed", "completed"]
    assert [d["result"]["question"] for d in done] == [
        variant["original_question"],
        variant["transformed_question"],
    ]
    original, transformed = (d["result"]["answers"][0] for d in done)
    for answer in (original, transformed):
        assert answer["mode"] == "live"
        assert "not part of any approved experiment" in answer["label"]
        assert answer["action"]["action_id"] == "A01"
        assert answer["root_seed"] == original["root_seed"]
        assert answer["effective_decoding"] == original["effective_decoding"]
        for construct in answer["evaluation"]["constructs"].values():
            assert construct["value"] is None
    # Separation: nothing reaches the research runs, evaluations or generation cache.
    assert client.get("/api/runs").json()["runs"] == runs_before
    assert client.get("/api/experiments/summary").json() == evaluations_before
    data = tmp_path / "data"
    assert not (data / "generations").exists()
    assert len(list((data / "studio" / "live_runs").glob("job_*.json"))) == 2


def test_recorded_interventions_are_limited_to_training_items(client: TestClient) -> None:
    # The synthetic studio's recorded store has no Phase 2 record for this id, and a
    # non-training id is refused before any artifact is read.
    response = client.post(
        "/api/query/intervene", json={"item_id": "item_0123456789abcdef", "operator_id": "MP01"}
    )
    assert response.status_code == 403
    assert "training" in response.json()["error"]["message"]
    unknown = client.post("/api/query/intervene", json={"question": QUESTION, "operator_id": "XX9"})
    assert unknown.status_code in (404, 422)
