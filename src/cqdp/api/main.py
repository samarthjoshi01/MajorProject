"""FastAPI application factory and optional static hosting of the built frontend."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from cqdp.api import API_VERSION, PRODUCT_NAME
from cqdp.api.dependencies import Studio
from cqdp.api.errors import StudioError
from cqdp.api.routes import experiments, inference, query, research, runs, system
from cqdp.api.settings import StudioSettings
from cqdp.data.artifacts import ArtifactError


def _error(status: int, code: str, message: str, **extra: Any) -> JSONResponse:
    body: dict[str, Any] = {"code": code, "message": message}
    body.update({k: v for k, v in extra.items() if v is not None})
    return JSONResponse({"error": body}, status_code=status)


def create_app(settings: StudioSettings | None = None, studio: Studio | None = None) -> FastAPI:
    settings = settings or (studio.settings if studio else StudioSettings.from_env())
    app = FastAPI(
        title=f"{PRODUCT_NAME} API",
        version=API_VERSION,
        description="Local integration API over the CQDP research engine (Phase 4.5). "
        "Recorded mode reads verified artifacts; live mode runs the pinned 0.5B engineering "
        "model on CPU. No factuality, hallucination or risk value is ever produced.",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.studio = studio or Studio(settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        allow_credentials=False,
    )

    @app.exception_handler(StudioError)
    async def _studio_error(_: Request, exc: StudioError) -> JSONResponse:
        return JSONResponse(exc.payload(), status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {"field": ".".join(str(p) for p in e.get("loc", ())[1:]), "message": e.get("msg")}
            for e in exc.errors()
        ]
        return _error(422, "invalid_input", "the request is invalid", detail=errors)

    @app.exception_handler(ArtifactError)
    async def _artifact(_: Request, exc: ArtifactError) -> JSONResponse:
        return _error(
            503,
            "artifact_integrity",
            f"an artifact failed verification: {exc}",
            hint="run `uv run cqdp studio verify`",
        )

    for module in (system, research, query, inference, runs, experiments):
        app.include_router(module.router)

    @app.get("/api/{path:path}", include_in_schema=False)
    async def _unknown(path: str) -> JSONResponse:
        return _error(404, "not_found", f"no API endpoint /api/{path}")

    dist = settings.frontend_dist
    if dist is not None and (dist / "index.html").is_file():
        _mount_frontend(app, dist)
    return app


def _mount_frontend(app: FastAPI, dist: Path) -> None:
    """Serve the production build; unknown non-API paths fall back to index.html (SPA)."""
    assets = dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")
    index = dist / "index.html"
    root = dist.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    async def _spa(path: str) -> FileResponse:
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and root in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(index)
