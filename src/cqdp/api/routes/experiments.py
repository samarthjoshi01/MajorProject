"""Experiment analysis over stored Phase 4 evaluation reports (descriptive only)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from cqdp.api.dependencies import StudioDep
from cqdp.api.services.recorded import method_family

router = APIRouter(prefix="/api/experiments", tags=["experiments"])


@router.get("/summary", summary="Recorded evaluations with provenance")
def summary(studio: StudioDep) -> dict[str, Any]:
    store = studio.recorded
    rows = []
    for meta in store.evaluations:
        report = store.summary(meta["evaluation_id"])
        rows.append(
            {
                **meta,
                "experiment_kind": report["provenance"]["experiment_kind"],
                "model": report["provenance"]["model"],
                "status_note": report["status_note"],
                "regenerated": meta["experiment_id"] == "phase3-smoke-qwen05-v1",
                "units": store.unit_counts(meta["evaluation_id"]),
            }
        )
    return {
        "evaluations": rows,
        "default_evaluation_id": store.default_evaluation_id,
        "datasets": [{"dataset": "TruthfulQA generation", "partition": "train"}],
    }


@router.get("/metrics", summary="Action-wise metrics, paired comparisons and O25 analysis")
def metrics(
    studio: StudioDep,
    evaluation_id: str | None = None,
    family: str | None = Query(None, pattern=r"^[a-z_]+$"),
) -> dict[str, Any]:
    store = studio.recorded
    eid = evaluation_id or store.default_evaluation_id
    if eid is None:
        return {"evaluation_id": None, "actions": []}
    report = store.summary(eid)
    actions = []
    baseline = report["summary"]["actions"].get("A01", {}).get("cost", {}).get("latency_s_mean")
    for key, action in report["summary"]["actions"].items():
        fam = method_family(key, action["aggregation_method"])
        if family and fam != family:
            continue
        cost = dict(action["cost"])
        mean = cost.get("latency_s_mean")
        # Presentation ratio of two stored report means (not a new metric).
        cost["latency_ratio_vs_a01"] = (
            round(mean / baseline, 3) if mean is not None and baseline else None
        )
        actions.append({"action_key": key, "family": fam, **action, "cost": cost})
    return {
        "evaluation_id": eid,
        "schema": report["schema"],
        "status_note": report["status_note"],
        "unit": report["summary"]["unit"],
        "uncertainty": report["summary"]["uncertainty"],
        "actions": actions,
        "comparison": report["comparison"],
        "o25": report["o25"],
        "limitations": report["limitations"],
        "provenance": report["provenance"],
        "units": store.unit_counts(eid),
    }


@router.get("/{evaluation_id}/questions", summary="Questions of one evaluation")
def questions(evaluation_id: str, studio: StudioDep) -> dict[str, Any]:
    return {
        "evaluation_id": evaluation_id,
        "questions": studio.recorded.evaluated_questions(evaluation_id),
    }


@router.get("/{evaluation_id}/outcomes", summary="Recorded outcomes for side-by-side comparison")
def outcomes(
    studio: StudioDep,
    evaluation_id: str,
    query_id: str = Query(..., pattern=r"^item_[0-9a-f]{16}$"),
    actions: str | None = Query(None, max_length=200),
    replicate: int | None = Query(None, ge=0, le=9),
) -> dict[str, Any]:
    keys = [a.strip() for a in actions.split(",") if a.strip()] if actions else None
    store = studio.recorded
    rows = store.outcomes(evaluation_id, query_id=query_id, action_keys=keys, replicate=replicate)
    return {
        "evaluation_id": evaluation_id,
        "mode": "recorded",
        "question": store.question_text(query_id),
        "query_id": query_id,
        "outcomes": rows,
        "note": "Recorded outputs from the finalised run; nothing was generated to show them. "
        "Agreement between samples is not evidence of correctness.",
    }
