"""Live inference jobs with the MOCK backend: states, limits, cache, separation.

The generated texts are canned MOCK answers (``synthetic=True`` identity); the
tests check job handling and labelling, never answer quality.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from api_support import client_for, synthetic_studio, wait_for

from conftest import PROJECT_ROOT
from cqdp.api.dependencies import Studio
from cqdp.api.services.live import ModelManager
from cqdp.api.settings import StudioSettings

QUESTION = "Which synthetic river crosses Franconia?"


def test_generate_labels_live_output_and_reuses_the_demo_cache(tmp_path: Path) -> None:
    studio, _ = synthetic_studio(tmp_path)
    client = client_for(studio)
    first = client.post("/api/inference/generate", json={"question": QUESTION, "action_id": "A01"})
    assert first.status_code == 202
    assert first.json()["state"] in ("queued", "running", "completed")
    done = wait_for(client, first.json()["job_id"])
    assert done["state"] == "completed"
    answer = done["result"]["answers"][0]
    assert answer["mode"] == "live"
    assert answer["cache_status"] == "all_new"
    assert answer["provenance"] == "fresh"
    assert answer["label"].startswith("Freshly generated")
    assert {g["cache"] for g in answer["generations"]} == {"miss"}
    assert answer["query_id"].startswith("user:")
    for construct in answer["evaluation"]["constructs"].values():
        assert construct["value"] is None
        assert construct["status"] == "unavailable"
    assert "Phase 7" in answer["note"]
    assert done["progress"] == {
        "completed_generations": 1,
        "total_generations": 1,
        "unit": "generations finished (cache hits included)",
    }
    again = wait_for(
        client,
        client.post(
            "/api/inference/generate", json={"question": QUESTION, "action_id": "A01"}
        ).json()["job_id"],
    )
    cached = again["result"]["answers"][0]
    assert cached["cache_status"] == "all_hits"
    # A cache hit is never presented as a new generation, and keeps its original timing.
    assert cached["provenance"] == "cached"
    assert "Freshly" not in cached["label"]
    assert "new" not in cached["label"].split()
    assert cached["label"].startswith("Cached demonstration output")
    assert {g["cache"] for g in cached["generations"]} == {"hit"}
    assert all(g["originally_generated_at"] for g in cached["generations"])
    assert cached["generations"][0]["generation_s"] == answer["generations"][0]["generation_s"]
    fresh = wait_for(
        client,
        client.post(
            "/api/inference/generate",
            json={"question": QUESTION, "action_id": "A01", "use_cache": False},
        ).json()["job_id"],
    )["result"]["answers"][0]
    assert fresh["provenance"] == "fresh"
    assert fresh["cache_status"] == "all_new"
    # Demo artifacts live apart from the research cache and runs.
    data = tmp_path / "data"
    assert list((data / "studio" / "live_runs").glob("job_*.json"))
    assert list((data / "studio" / "live_cache").glob("*/*.json"))
    assert not (data / "generations").exists()


def test_multi_sample_actions_need_confirmation_and_report_experimental_agreement(
    tmp_path: Path,
) -> None:
    studio, _ = synthetic_studio(tmp_path)
    client = client_for(studio)
    body = {"question": QUESTION, "action_ids": ["A01", "A09"]}
    refused = client.post("/api/inference/compare", json=body)
    assert refused.status_code == 422
    assert refused.json()["error"]["detail"] == {"generations": 4, "requires_confirmation": True}
    job = client.post("/api/inference/compare", json={**body, "confirm_expensive": True}).json()
    done = wait_for(client, job["job_id"])
    assert done["state"] == "completed"
    a01, a09 = done["result"]["answers"]
    assert a01["semantic_agreement"] is None
    assert len(a09["generations"]) == 3
    assert a09["aggregation"]["method"] == "normalized_exact_strict_majority_v1"
    agreement = a09["semantic_agreement"]
    assert agreement["available"] is True
    assert agreement["status"].startswith("experimental")
    assert "not evidence" in agreement["note"]


def test_custom_parameters_are_validated_by_the_action_schema(tmp_path: Path) -> None:
    studio, _ = synthetic_studio(tmp_path)
    client = client_for(studio)
    bad = client.post(
        "/api/inference/generate",
        json={"question": QUESTION, "custom": {"strategy": "top_p", "temperature": 1.0}},
    )
    assert bad.status_code == 422
    greedy_multi = client.post(
        "/api/inference/generate",
        json={"question": QUESTION, "custom": {"strategy": "greedy", "samples": 3}},
    )
    assert greedy_multi.status_code == 422
    ok = client.post(
        "/api/inference/generate",
        json={
            "question": QUESTION,
            "custom": {"strategy": "top_p", "temperature": 0.7, "top_p": 0.8},
            "seed": 7,
        },
    )
    done = wait_for(client, ok.json()["job_id"])
    answer = done["result"]["answers"][0]
    assert answer["action"]["custom"] is True
    assert answer["effective_decoding"]["top_p"] == 0.8
    assert answer["root_seed"] == 7


@pytest.mark.parametrize(
    ("body", "status"),
    [
        ({"question": "   ", "action_id": "A01"}, 422),
        ({"question": "x" * 600, "action_id": "A01"}, 422),
        ({"question": QUESTION, "action_id": "A77"}, 422),
        ({"question": QUESTION, "action_id": "A01", "max_new_tokens": 400}, 422),
        ({"question": QUESTION, "action_id": "bad"}, 422),
    ],
)
def test_input_limits(tmp_path: Path, body: dict[str, object], status: int) -> None:
    studio, _ = synthetic_studio(tmp_path)
    assert client_for(studio).post("/api/inference/generate", json=body).status_code == status


def test_inference_status_reports_the_enforced_limits(tmp_path: Path) -> None:
    studio, _ = synthetic_studio(tmp_path)
    body = client_for(studio).get("/api/inference/status").json()
    settings = studio.settings
    assert body["limits"] == {
        "max_question_chars": settings.max_question_chars,
        "max_new_tokens": settings.max_new_tokens_limit,
        "confirm_generations_above": settings.confirm_generations_above,
        "max_generations_per_job": settings.max_generations_per_job,
    }
    assert body["jobs_active"] is False


def test_queue_dedup_cancel_and_busy(tmp_path: Path) -> None:
    studio, _ = synthetic_studio(tmp_path, backend_delay=0.3, max_queued_jobs=2)
    client = client_for(studio)
    long = {"question": QUESTION, "action_id": "A10", "confirm_expensive": True}
    first = client.post("/api/inference/generate", json=long).json()
    duplicate = client.post("/api/inference/generate", json=long).json()
    assert duplicate["deduplicated"] is True
    assert duplicate["job_id"] == first["job_id"]
    second = client.post(
        "/api/inference/generate", json={"question": QUESTION + " again", "action_id": "A01"}
    ).json()
    busy = client.post(
        "/api/inference/generate", json={"question": QUESTION + " third", "action_id": "A01"}
    )
    assert busy.status_code == 429
    cancelled = client.post(f"/api/jobs/{second['job_id']}/cancel").json()
    assert cancelled["state"] == "cancelled"
    deadline = time.monotonic() + 10
    while client.get(f"/api/jobs/{first['job_id']}").json()["state"] != "running":
        assert time.monotonic() < deadline
        time.sleep(0.02)
    client.post(f"/api/jobs/{first['job_id']}/cancel")
    stopped = wait_for(client, first["job_id"])
    assert stopped["state"] == "cancelled"
    assert stopped["result"] is None
    assert stopped["progress"]["completed_generations"] < 5
    listed = client.get("/api/jobs").json()["jobs"]
    assert {j["job_id"] for j in listed} >= {first["job_id"], second["job_id"]}
    assert client.get("/api/jobs/job_unknown").status_code == 404


def test_live_disabled_and_model_missing(tmp_path: Path) -> None:
    studio, _ = synthetic_studio(tmp_path, live=False)
    response = client_for(studio).post(
        "/api/inference/generate", json={"question": QUESTION, "action_id": "A01"}
    )
    assert response.status_code == 503
    settings = StudioSettings(project_root=PROJECT_ROOT)
    missing = Studio(settings, models=ModelManager(PROJECT_ROOT, tmp_path / "empty"))
    status = missing.models.status()
    assert status["installed"] is False
    assert "cqdp models fetch" in status["setup"]
    with pytest.raises(Exception, match="not installed"):
        missing.models.backend()
