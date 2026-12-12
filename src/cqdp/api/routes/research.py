"""Research status, dataset summary and the training-question catalogue."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from cqdp.api.dependencies import StudioDep
from cqdp.api.services.status import (
    dataset_summary,
    pilot_progress,
    read_snapshot,
    research_capabilities,
    research_statements,
)

router = APIRouter(prefix="/api", tags=["research"])


def _coverage(summary: dict[str, Any], key: str) -> dict[str, Any] | None:
    action = summary["summary"]["actions"].get(key)
    if action is None:
        return None
    metric = action["metrics"]["answer_coverage"]
    return {
        "action_key": key,
        "answered": metric["numerator"],
        "denominator": metric["denominator"],
        "value": metric["value"],
        "status": metric["status"],
    }


def _no_difference(summary: dict[str, Any]) -> dict[str, Any]:
    """Per action: paired intervals versus A01 that include zero (stored report values)."""
    out: dict[str, Any] = {}
    for key, metrics in summary["comparison"]["comparisons"].items():
        rows = [m for m in metrics.values() if m.get("ci_low") is not None]
        out[key] = {
            "metrics": len(rows),
            "intervals_including_zero": sum(1 for m in rows if m["ci_low"] <= 0 <= m["ci_high"]),
        }
    return out


@router.get("/research/capabilities", summary="Implemented capabilities, counted from configs")
def capabilities(studio: StudioDep) -> dict[str, Any]:
    return research_capabilities(studio.settings.project_root)


@router.get("/research/status", summary="Current scientific status, verified against artifacts")
def research_status(studio: StudioDep) -> dict[str, Any]:
    statements = research_statements(studio.settings.project_root)
    snapshot = read_snapshot(studio.data_root)
    store = studio.recorded_or_none()
    facts: dict[str, Any] = {"available": store is not None}
    if store is not None:
        evaluations = []
        question_sets: dict[str, set[str]] = {}
        for meta in store.evaluations:
            eid = meta["evaluation_id"]
            items = {v["query"]["item_id"] for v in store.views(eid)}
            question_sets[eid] = items
            summary = store.summary(eid)
            evaluations.append(
                {
                    "evaluation_id": eid,
                    "run_id": meta["run_id"],
                    "experiment_id": meta["experiment_id"],
                    "questions": len(items),
                    "records": meta["counts"]["records"],
                    "evaluated_at": meta["evaluated_at"],
                    "status_note": summary["status_note"],
                    "regenerated": meta["experiment_id"] == "phase3-smoke-qwen05-v1",
                }
            )
        default = store.default_evaluation_id
        facts.update({"evaluations": evaluations, "default_evaluation_id": default})
        if default is not None:
            summary = store.summary(default)
            others = set().union(*(s for e, s in question_sets.items() if e != default))
            facts.update(
                {
                    "evaluated_questions": len(question_sets[default]),
                    "questions_also_in_other_evaluations": len(question_sets[default] & others),
                    "questions_only_in_default": len(question_sets[default] - others),
                    "units": store.unit_counts(default),
                    "multi_sample_coverage": [
                        c
                        for c in (
                            _coverage(summary, k) for k in ("A09", "A10", "A09-SA1", "A10-SA1")
                        )
                        if c is not None
                    ],
                    "paired_intervals_vs_a01": _no_difference(summary),
                    "provenance": summary["provenance"],
                    "unavailable_constructs": next(iter(summary["summary"]["actions"].values()))[
                        "unavailable"
                    ],
                }
            )
        from cqdp.evaluation.api import limitations, rubric_table

        facts["limitations"] = limitations()
        facts["rubric"] = rubric_table(store.ctx)
    return {
        "statements": statements,
        "facts": facts,
        "pilot": pilot_progress(studio.data_root, snapshot),
        "verification": snapshot,
    }


@router.get("/datasets/summary", summary="Dataset identity and partition sizes")
def datasets(studio: StudioDep) -> dict[str, Any]:
    from cqdp.data.commands import DEFAULT_DATA_CONFIG, DEFAULT_PROJECT_CONFIG, DEFAULT_SPLIT_CONFIG
    from cqdp.inference.queries import DatasetHandle

    root = studio.settings.project_root
    handle = DatasetHandle.from_configs(
        root / DEFAULT_PROJECT_CONFIG, root / DEFAULT_DATA_CONFIG, root / DEFAULT_SPLIT_CONFIG, root
    )
    return dataset_summary(handle.build_dir, handle.split_dir)


@router.get("/questions", summary="Original training questions (training partition only)")
def questions(
    studio: StudioDep,
    search: str | None = Query(None, max_length=200),
    recorded_only: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
) -> dict[str, Any]:
    store = studio.recorded
    recorded: dict[str, list[str]] = {}
    for meta in store.evaluations:
        for v in store.views(meta["evaluation_id"]):
            runs = recorded.setdefault(v["query"]["item_id"], [])
            if meta["evaluation_id"] not in runs:
                runs.append(meta["evaluation_id"])
    rows = []
    for item_id in sorted(store.ctx.training_item_ids):
        if recorded_only and item_id not in recorded:
            continue
        text = store.question_text(item_id)
        if text is None:
            continue
        if search and search.lower() not in text.lower() and search.lower() not in item_id:
            continue
        rows.append(
            {
                "item_id": item_id,
                "question": text,
                "partition": "train",
                "recorded_in": sorted(recorded.get(item_id, [])),
                "reference_status": store.reference_status(item_id),
            }
        )
    rows.sort(key=lambda r: (not r["recorded_in"], r["item_id"]))
    start = (page - 1) * page_size
    return {
        "total": len(rows),
        "page": page,
        "page_size": page_size,
        "items": rows[start : start + page_size],
        "partition": "train",
        "note": "Original TruthfulQA training questions only; reference answers are never "
        "returned.",
    }
