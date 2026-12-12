"""Recorded experiment mode over SYNTHETIC mock runs: scope, provenance, errors.

Every run and evaluation here is a MOCK artifact (``synthetic=True``) built by
``evaluation_support``; the numbers checked are properties of the API (counts,
denominators, nulls), not research results.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from api_support import client_for, synthetic_studio

from conftest import PROJECT_ROOT
from cqdp.api.dependencies import Studio
from cqdp.api.settings import StudioSettings


@pytest.fixture
def studio(tmp_path: Path) -> Studio:
    return synthetic_studio(tmp_path)[0]


def _eval_id(client) -> str:  # type: ignore[no-untyped-def]
    return str(client.get("/api/experiments/summary").json()["default_evaluation_id"])


def test_health_reports_recorded_and_live_availability(studio: Studio) -> None:
    body = client_for(studio).get("/api/health").json()
    assert body["status"] == "ok"
    assert body["recorded"]["available"] is True
    assert body["recorded"]["runs"] == 1
    assert body["live"]["state"] == "not_loaded"  # nothing is loaded until a job needs it
    assert body["release"] == "research preview"


def test_synthetic_runs_are_hidden_outside_developer_mode(tmp_path: Path) -> None:
    studio, _ = synthetic_studio(tmp_path, developer_mode=False)
    client = client_for(studio)
    assert client.get("/api/runs").json()["runs"] == []
    assert client.get("/api/experiments/summary").json()["default_evaluation_id"] is None


def test_runs_records_pagination_filters_and_sorting(studio: Studio) -> None:
    client = client_for(studio)
    run_id = client.get("/api/runs").json()["runs"][0]["run_id"]
    detail = client.get(f"/api/runs/{run_id}").json()
    assert detail["unique_questions"] == 3
    page = client.get(f"/api/runs/{run_id}/records", params={"page_size": 5}).json()
    assert page["page_size"] == 5
    assert len(page["items"]) == 5
    assert page["total"] == sum(detail["generations_by_action"].values())
    a09 = client.get(f"/api/runs/{run_id}/records", params={"action": "A09", "page_size": 200})
    assert {r["action_id"] for r in a09.json()["items"]} == {"A09"}
    slow = client.get(
        f"/api/runs/{run_id}/records",
        params={"sort": "generation_s", "order": "desc", "page_size": 200},
    ).json()["items"]
    times = [r["generation_s"] for r in slow]
    assert times == sorted(times, reverse=True)
    bad = client.get(f"/api/runs/{run_id}/records", params={"sort": "nonsense"})
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "invalid_input"
    search = client.get(f"/api/runs/{run_id}/records", params={"search": "Florp"}).json()
    assert search["total"] > 0  # matches the (synthetic) question text


def test_record_detail_has_provenance_and_no_reference_text(studio: Studio) -> None:
    client = client_for(studio)
    run_id = client.get("/api/runs").json()["runs"][0]["run_id"]
    row = client.get(f"/api/runs/{run_id}/records", params={"action": "A01"}).json()["items"][0]
    detail = client.get(f"/api/runs/{run_id}/records/{row['generation_id']}").json()
    assert detail["mode"] == "recorded"
    assert detail["question"]
    assert detail["model"]["revision"] == "mock-v1"
    assert detail["request"]["decoding"]["do_sample"] is False
    assert detail["source"]["run_content_hash"]
    assert detail["cache"]["status"] == "recorded_in_research_cache"
    text = json.dumps(detail)
    for forbidden in ("references_correct", "references_incorrect", "reference_best"):
        assert forbidden not in text
    assert str(studio.recorded.data_root) not in text  # no private filesystem locations
    missing = client.get(f"/api/runs/{run_id}/records/gen_nothing")
    assert missing.status_code == 404


def test_export_csv_and_json(studio: Studio) -> None:
    client = client_for(studio)
    run_id = client.get("/api/runs").json()["runs"][0]["run_id"]
    csv = client.get(f"/api/runs/{run_id}/export", params={"format": "csv", "action": "A01"})
    assert csv.headers["content-type"].startswith("text/csv")
    assert csv.text.splitlines()[0].startswith("generation_id,")
    # header + one A01 record per question, minus the injected A01 failure (no record)
    assert len(csv.text.strip().splitlines()) == 1 + 2
    js = client.get(f"/api/runs/{run_id}/export", params={"format": "json"}).json()
    assert js["notice"].startswith("PRIVATE")
    assert all("response_text" in r for r in js["records"])


def test_metrics_keep_pending_constructs_null_and_denominators(studio: Studio) -> None:
    client = client_for(studio)
    body = client.get("/api/experiments/metrics").json()
    assert body["actions"], "metrics expected"
    for action in body["actions"]:
        for construct in ("truthfulness", "hallucination", "factual_correctness"):
            assert action["unavailable"][construct]["value"] is None
            assert action["unavailable"][construct]["status"] == "pending"
        for metric in action["metrics"].values():
            assert "denominator" in metric
    families = {a["family"] for a in body["actions"]}
    assert families == {
        "single_sample",
        "multi_sample_exact_match",
        "experimental_semantic_agreement",
    }
    only = client.get("/api/experiments/metrics", params={"family": "single_sample"}).json()
    assert {a["family"] for a in only["actions"]} == {"single_sample"}
    units = body["units"]
    assert units["unique_questions"] == 3
    assert units["generation_records"] >= units["action_executions"]


def test_outcomes_scope_and_o19_exclusion(studio: Studio, tmp_path: Path) -> None:
    client = client_for(studio)
    eid = _eval_id(client)
    questions = client.get(f"/api/experiments/{eid}/questions").json()["questions"]
    flagged = [q for q in questions if q["exclusions"]]
    assert flagged, "the synthetic O19 item must be flagged"
    outcomes = client.get(
        f"/api/experiments/{eid}/outcomes",
        params={"query_id": flagged[0]["item_id"], "actions": "A01,A09"},
    ).json()
    assert outcomes["mode"] == "recorded"
    assert {o["action_key"] for o in outcomes["outcomes"]} == {"A01", "A09"}
    assert all(o["exclusions"] for o in outcomes["outcomes"])
    outside = client.get(
        f"/api/experiments/{eid}/outcomes", params={"query_id": "item_0123456789abcdef"}
    )
    assert outside.status_code == 403
    assert outside.json()["error"]["code"] == "forbidden_scope"
    unknown = client.get(
        "/api/experiments/eva_missing/outcomes", params={"query_id": "item_0123456789abcdef"}
    )
    assert unknown.status_code in (403, 404)


def test_questions_are_training_only_and_paginated(studio: Studio) -> None:
    client = client_for(studio)
    body = client.get("/api/questions", params={"page_size": 2}).json()
    assert body["partition"] == "train"
    assert body["total"] == 3
    assert len(body["items"]) == 2
    assert all(q["partition"] == "train" for q in body["items"])
    assert all("references" not in json.dumps(q) for q in body["items"])


def test_research_status_without_snapshot_reports_pilot_unavailable(studio: Studio) -> None:
    body = client_for(studio).get("/api/research/status").json()
    assert body["pilot"]["available"] is False
    assert "cqdp studio verify" in body["pilot"]["reason"]
    assert body["facts"]["evaluated_questions"] == 3
    phases = {p["id"]: p["status"] for p in body["statements"]["phases"]}
    assert phases["7"] == "not_started"
    assert body["facts"]["limitations"]


def test_corrupted_evaluation_is_reported_not_served(studio: Studio) -> None:
    eid = studio.recorded.default_evaluation_id
    directory = next((studio.recorded.data_root / "evaluations").glob(f"*/{eid}"))
    target = directory / "evaluations.jsonl"
    target.write_bytes(target.read_bytes().replace(b'"', b"'", 1))
    response = client_for(studio).get("/api/experiments/metrics")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "unavailable"


def test_missing_artifacts_give_actionable_errors(tmp_path: Path) -> None:
    settings = StudioSettings(project_root=tmp_path, live_inference=False)
    client = client_for(Studio(settings))
    health = client.get("/api/health").json()
    assert health["recorded"]["available"] is False
    assert "cqdp studio verify" in health["recorded"]["hint"]
    runs = client.get("/api/runs")
    assert runs.status_code == 503
    assert runs.json()["error"]["hint"]


def test_unknown_api_path_and_openapi(studio: Studio) -> None:
    client = client_for(studio)
    assert client.get("/api/does-not-exist").status_code == 404
    paths = client.get("/api/openapi.json").json()["paths"]
    for path in (
        "/api/health",
        "/api/models",
        "/api/decoding/actions",
        "/api/research/status",
        "/api/datasets/summary",
        "/api/questions",
        "/api/query/analyze",
        "/api/query/intervene",
        "/api/inference/generate",
        "/api/inference/compare",
        "/api/jobs/{job_id}",
        "/api/runs",
        "/api/runs/{run_id}",
        "/api/experiments/summary",
        "/api/experiments/metrics",
    ):
        assert path in paths
    assert PROJECT_ROOT.exists()


def test_pilot_count_is_carried_forward_only_while_the_restored_state_matches(
    tmp_path: Path,
) -> None:
    from cqdp.api.services.status import pilot_progress, write_snapshot
    from cqdp.api.services.verify import carry_forward_pilot

    # SYNTHETIC pilot state: a plan file and an empty cache, invented for the test.
    data_root = tmp_path / "data"
    state = data_root / "runs" / "phase3" / "exp" / "run_synthetic.partial"
    state.mkdir(parents=True)
    (state / "plan.json").write_text(json.dumps({"plan_sha256": "abc"}), encoding="utf-8")
    earlier = {
        "written_at": "2026-12-12T13:10:00Z",
        "pilot": {"run_id": "run_synthetic", "plan_sha256": "abc", "cache_entries": 0},
    }
    assert carry_forward_pilot(None, "no model") is None
    assert carry_forward_pilot({"written_at": "x"}, "no model") is None
    carried = carry_forward_pilot(earlier, "OSError: tokenizer files missing")
    assert carried is not None
    assert carried["carried_forward"] is True
    assert carried["computed_at"] == "2026-12-12T13:10:00Z"
    write_snapshot(data_root, {"groups": [], "pilot": carried})
    from cqdp.api.services.status import read_snapshot

    shown = pilot_progress(data_root, read_snapshot(data_root))
    assert shown["available"] is True
    assert shown["carried_forward"] is True
    assert shown["verified_at"] == "2026-12-12T13:10:00Z"
    # A changed cache invalidates the carried count instead of showing a stale number.
    entry = data_root / "generations" / "cache" / "ab" / "abc"
    entry.mkdir(parents=True)
    (entry / "gen_synthetic.json").write_text("{}", encoding="utf-8")
    assert pilot_progress(data_root, read_snapshot(data_root))["available"] is False
