"""Recorded runs and their generation records (read-only)."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Query, Response

from cqdp.api.dependencies import Studio, StudioDep

router = APIRouter(prefix="/api/runs", tags=["runs"])


@router.get("", summary="Finalised generation runs (synthetic runs hidden)")
def runs(studio: StudioDep) -> dict[str, Any]:
    store = studio.recorded
    return {"runs": store.runs, "default_evaluation_id": store.default_evaluation_id}


@router.get("/{run_id}", summary="One run: identity, counts and evaluations")
def run(run_id: str, studio: StudioDep) -> dict[str, Any]:
    return studio.recorded.run_detail(run_id)


def _filtered(
    studio: Studio,
    run_id: str,
    search: str | None,
    action: str | None,
    status: str | None,
    replicate: int | None,
    sort: str,
    order: str,
) -> list[dict[str, Any]]:
    return studio.recorded.filter_rows(
        run_id,
        search=search,
        action=action,
        status=status,
        replicate=replicate,
        sort=sort,
        descending=order == "desc",
    )


@router.get("/{run_id}/records", summary="Generation records, filtered, sorted and paginated")
def records(
    studio: StudioDep,
    run_id: str,
    search: str | None = Query(None, max_length=200),
    action: str | None = Query(None, pattern=r"^A\d{2}$"),
    status: str | None = Query(None, max_length=40),
    replicate: int | None = Query(None, ge=0, le=9),
    sort: str = "query_id",
    order: Literal["asc", "desc"] = "asc",
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
) -> dict[str, Any]:
    rows = _filtered(studio, run_id, search, action, status, replicate, sort, order)
    start = (page - 1) * page_size
    return {
        "run_id": run_id,
        "total": len(rows),
        "page": page,
        "page_size": page_size,
        "items": rows[start : start + page_size],
        "unit": "generation record (one sample of one action on one question)",
    }


@router.get("/{run_id}/records/{generation_id}", summary="One generation with provenance")
def record(run_id: str, generation_id: str, studio: StudioDep) -> dict[str, Any]:
    return studio.recorded.record_detail(run_id, generation_id)


@router.get("/{run_id}/export", summary="Export filtered records (local, authorised use)")
def export(
    studio: StudioDep,
    run_id: str,
    format: Literal["csv", "json"] = "csv",
    search: str | None = Query(None, max_length=200),
    action: str | None = Query(None, pattern=r"^A\d{2}$"),
    status: str | None = Query(None, max_length=40),
    replicate: int | None = Query(None, ge=0, le=9),
) -> Response:
    rows = _filtered(studio, run_id, search, action, status, replicate, "query_id", "asc")
    body, media = studio.recorded.export(run_id, rows, format)
    return Response(
        body,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{run_id}_records.{format}"'},
    )
