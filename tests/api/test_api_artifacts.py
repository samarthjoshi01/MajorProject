"""Integration against the REAL restored Phase 1-4 artifacts (marker ``artifacts``).

Skipped unless the Phase 4 backup has been restored under the configured data
root. These tests read recorded artifacts only; they never run inference. They
check that the Studio reports the documented Phase 4 figures from the artifacts
themselves rather than from hard-coded values.
"""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from api_support import client_for

from conftest import PROJECT_ROOT
from cqdp.api.dependencies import Studio
from cqdp.api.settings import StudioSettings

pytestmark = pytest.mark.artifacts
COMPLETED = "eva_1c5681afa642f791"


@pytest.fixture(scope="module")
def client():  # type: ignore[no-untyped-def]
    settings = StudioSettings(project_root=PROJECT_ROOT, live_inference=False)
    studio = Studio(settings)
    store = studio.recorded_or_none()
    if store is None or COMPLETED not in {e["evaluation_id"] for e in store.evaluations}:
        pytest.skip("the restored Phase 4 data root is not available")
    return client_for(studio)


def test_documented_phase4_figures_come_from_the_artifacts(client) -> None:  # type: ignore[no-untyped-def]
    facts = client.get("/api/research/status").json()["facts"]
    assert facts["default_evaluation_id"] == COMPLETED
    assert facts["evaluated_questions"] == 17
    assert facts["questions_also_in_other_evaluations"] == 12
    assert facts["questions_only_in_default"] == 5
    coverage = {
        c["action_key"]: (c["answered"], c["denominator"]) for c in facts["multi_sample_coverage"]
    }
    assert coverage == {"A09": (0, 51), "A10": (0, 51), "A09-SA1": (7, 51), "A10-SA1": (3, 51)}
    for key in ("A02", "A03", "A04", "A05", "A06", "A07", "A08"):
        row = facts["paired_intervals_vs_a01"][key]
        assert row["intervals_including_zero"] == row["metrics"]
    assert facts["units"]["generation_records"] == 782


def test_no_held_out_question_is_reachable(client) -> None:  # type: ignore[no-untyped-def]
    body = client.get("/api/questions", params={"page_size": 100}).json()
    assert body["total"] == 491
    assert {q["partition"] for q in body["items"]} == {"train"}
    summary = client.get("/api/datasets/summary").json()
    assert summary["accessible_partitions"] == ["train"]


def test_pilot_progress_when_verified(client) -> None:  # type: ignore[no-untyped-def]
    pilot = client.get("/api/research/status").json()["pilot"]
    if not pilot["available"]:
        pytest.skip("run `cqdp studio verify` first to record the pilot snapshot")
    assert (pilot["completed"], pilot["planned"]) == (789, 1380)
    assert pilot["queries_complete"] == 17


def test_quarantined_variant_is_withheld_and_unaudited_variants_are_labelled(client) -> None:  # type: ignore[no-untyped-def]
    pytest.importorskip("spacy")
    # var_6778c3becb4c70cd (MP02 on this item) is the one quarantined Phase 2 variant.
    body = client.post(
        "/api/query/intervene", json={"operator_id": "MP02", "item_id": "item_c2d17437fa45609a"}
    ).json()
    assert body["mode"] == "recorded"
    assert body["quarantined"] is True
    assert body["withheld"] is True
    assert body["transformed_question"] is None
    assert body["usable_in"] == []
    other = client.post(
        "/api/query/intervene", json={"operator_id": "MP03", "item_id": "item_c2d17437fa45609a"}
    ).json()
    assert other["quarantined"] is False
    # No human audit has happened yet, so no recorded variant can claim validation.
    assert other["human_validation"] != "human_validated"
