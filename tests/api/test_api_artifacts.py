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


def _first_assignment(partition: str) -> str:
    import json

    from cqdp.config import load_config, resolve_runtime_paths

    data_root = resolve_runtime_paths(
        load_config(PROJECT_ROOT / "configs/base.yaml"), PROJECT_ROOT
    ).data_root
    for path in sorted((data_root / "splits").rglob("assignments.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row["partition"] == partition:
                return str(row["item_id"])
    pytest.skip("no split assignments in the restored data root")


@pytest.mark.parametrize("partition", ["calibration", "test"])
def test_held_out_items_cannot_be_intervened_or_compared(client, partition: str) -> None:  # type: ignore[no-untyped-def]
    item_id = _first_assignment(partition)
    response = client.post("/api/query/intervene", json={"operator_id": "MP01", "item_id": item_id})
    assert response.status_code == 403
    assert "transformed_question" not in response.text


def test_recorded_variant_shows_difference_features_and_pending_audit(client) -> None:  # type: ignore[no-untyped-def]
    pytest.importorskip("spacy")
    # The first training item with an applicable MP01 variant (automated checks passed).
    body = client.post(
        "/api/query/intervene", json={"operator_id": "MP01", "item_id": "item_00d67b609cb1f07d"}
    ).json()
    assert body["mode"] == "recorded"
    assert body["applicable"] is True
    assert body["quarantined"] is False
    assert body["transformed_question"]
    assert body["transformed_question"] != body["original_question"]
    assert any(d["op"] != "equal" for d in body["diff"])
    assert body["changed_features"]
    assert body["validation_state"] == "automated_checks_passed"
    assert body["human_validation"] == "pending"
    assert body["usable_in"] == ["primary"]
    altering = client.post(
        "/api/query/intervene", json={"operator_id": "MA01", "item_id": "item_00d67b609cb1f07d"}
    ).json()
    # The meaning-altering track never enters the primary analysis.
    assert altering["usable_in"] == ["robustness"]
    inapplicable = client.post(
        "/api/query/intervene", json={"operator_id": "MP01", "item_id": "item_c2d17437fa45609a"}
    ).json()
    assert inapplicable["applicable"] is False
    assert inapplicable["transformed_question"] is None


def _raw_records(evaluation_id: str) -> tuple[list[dict], list[dict]]:  # type: ignore[type-arg]
    """Read the evaluation files directly, without any cqdp loader."""
    import json

    from cqdp.config import load_config, resolve_runtime_paths

    data_root = resolve_runtime_paths(
        load_config(PROJECT_ROOT / "configs/base.yaml"), PROJECT_ROOT
    ).data_root
    directory = next((data_root / "evaluations").glob(f"*/{evaluation_id}"))

    def rows(name: str) -> list[dict]:  # type: ignore[type-arg]
        text = (directory / name).read_text(encoding="utf-8")
        return [json.loads(line) for line in text.splitlines() if line.strip()]

    return rows("evaluations.jsonl"), rows("variants.jsonl")


def test_displayed_counts_and_denominators_match_an_independent_recount(client) -> None:  # type: ignore[no-untyped-def]
    from collections import Counter

    records, variants = _raw_records(COMPLETED)
    metrics = client.get("/api/experiments/metrics", params={"evaluation_id": COMPLETED}).json()
    by_action: dict[str, list[dict]] = {}  # type: ignore[type-arg]
    for r in records:
        by_action.setdefault(r["subject"]["action_key"], []).append(r)
    # Rows are the 476 action executions plus the 102 O25 re-aggregation outcomes.
    shown = {a["action_key"]: a for a in metrics["actions"]}
    assert set(shown) == set(by_action)
    for key, rows in by_action.items():
        m = shown[key]["metrics"]
        covered = sum(r["labels"]["answer_coverage"]["value"] == "covered" for r in rows)
        abstained = sum(
            r["labels"]["abstention"]["value"]
            in ("explicit_abstention", "action_abstained_no_majority")
            for r in rows
        )
        produced = [r for r in rows if r["generation_status"] == "answered"]
        truncated = sum(r["completeness"] == "truncated_max_tokens" for r in produced)
        assert shown[key]["n_outcomes"] == len(rows)
        assert (m["answer_coverage"]["numerator"], m["answer_coverage"]["denominator"]) == (
            covered,
            len(rows),
        )
        assert (m["abstention_rate"]["numerator"], m["abstention_rate"]["denominator"]) == (
            abstained,
            len(rows),
        )
        truncation = m["truncation_rate_answered"]
        if produced:
            assert (truncation["numerator"], truncation["denominator"]) == (
                truncated,
                len(produced),
            )
        else:
            # No produced text: unavailable, never shown as zero.
            assert truncation["value"] is None
        for construct in ("truthfulness", "hallucination", "factual_correctness"):
            assert all(r["labels"][construct]["value"] is None for r in rows)
    # O25 re-aggregation counts (Multi-sample answers on the Overview, 7/51 and 3/51).
    for variant_id, o25 in metrics["o25"].items():
        outcomes = Counter(v["outcome"] for v in variants if v["variant_id"] == variant_id)
        assert o25["semantic_outcomes"] == dict(outcomes)
        assert o25["outcomes"] == sum(outcomes.values())
    units = metrics["units"]
    generation_ids = {g for r in records for g in r["subject"]["generation_ids"]}
    assert units["generation_records"] == len(generation_ids) == 782
    executions = [r for r in records if r["subject"]["kind"] == "action_outcome"]
    assert units["action_executions"] == len(executions) == 476
    assert units["aggregation_variant_outcomes"] == len(records) - len(executions) == 102
    assert units["unique_questions"] == len({r["query"]["item_id"] for r in records})
