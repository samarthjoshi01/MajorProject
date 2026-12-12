"""Query analysis (Phase 2 features) and controlled interventions."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from cqdp.api.dependencies import StudioDep
from cqdp.api.schemas.requests import AnalyzeRequest, InterveneRequest

router = APIRouter(prefix="/api", tags=["query"])


@router.post("/query/analyze", summary="Compute the 38 registry features of a question")
def analyze(body: AnalyzeRequest, studio: StudioDep) -> dict[str, Any]:
    return studio.analysis.analyze(body.question, include_embedding=body.include_embedding)


@router.get("/interventions/operators", summary="Frozen Phase 2 operators with governance roles")
def operators(studio: StudioDep) -> dict[str, Any]:
    governance = studio.analysis.ctx.governance
    return {
        "operators": studio.analysis.operator_catalog(),
        "quarantined_variants": len(governance.quarantine),
        "note": "Meaning-preserving operators (MP) are candidates pending the human audit; "
        "meaning-altering operators (MA) form a separate robustness track and never inherit "
        "references.",
    }


@router.post("/query/intervene", summary="Recorded or ad hoc controlled intervention")
def intervene(body: InterveneRequest, studio: StudioDep) -> dict[str, Any]:
    if body.item_id is not None:
        studio.recorded.require_training(body.item_id)
        return studio.analysis.recorded_intervention(body.item_id, body.operator_id)
    assert body.question is not None
    return studio.analysis.adhoc_intervention(body.question, body.operator_id)
