"""Health, model inventory and decoding actions."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from cqdp.api import API_VERSION, PRODUCT_NAME
from cqdp.api.dependencies import StudioDep
from cqdp.api.errors import UnavailableError
from cqdp.api.services.status import decoding_actions, model_inventory, read_snapshot

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health", summary="Backend, artifact, resource and model availability")
def health(studio: StudioDep) -> dict[str, Any]:
    recorded: dict[str, Any] = {"available": False, "reason": None}
    try:
        store = studio.recorded
        recorded = {
            "available": True,
            "runs": len(store.runs),
            "evaluations": len(store.evaluations),
            "default_evaluation_id": store.default_evaluation_id,
        }
    except UnavailableError as exc:
        recorded["reason"] = exc.message
        recorded["hint"] = exc.hint
    snapshot = None
    try:
        snapshot = read_snapshot(studio.data_root)
    except Exception:
        snapshot = None
    live: dict[str, Any]
    if studio.settings.live_inference:
        live = studio.models.status(check=False)
        live["enabled"] = True
    else:
        live = {"enabled": False, "state": "disabled"}
    return {
        "status": "ok",
        "product": PRODUCT_NAME,
        "version": API_VERSION,
        "release": "research preview",
        "recorded": recorded,
        "live": live,
        "jobs_active": studio.jobs.busy(),
        "verification": None
        if snapshot is None
        else {
            "written_at": snapshot.get("written_at"),
            "passed": snapshot.get("passed"),
            "total": snapshot.get("total"),
        },
        "developer_mode": studio.settings.developer_mode,
    }


@router.get("/models", summary="Pinned generative models and local availability")
def models(studio: StudioDep) -> dict[str, Any]:
    from cqdp.inference.models import verify_model

    rows = model_inventory(studio.settings.project_root, studio.data_root, verify_model)
    live = studio.models.status(check=False) if studio.settings.live_inference else None
    return {"models": rows, "live": live}


@router.get("/decoding/actions", summary="Approved core and extended decoding actions")
def actions(studio: StudioDep) -> dict[str, Any]:
    store = studio.recorded_or_none()
    threshold = None
    if store is not None and store.ctx.config.aggregation_variants:
        threshold = store.ctx.config.aggregation_variants[0].similarity_threshold
    return decoding_actions(studio.settings.project_root, threshold)
