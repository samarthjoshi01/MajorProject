"""Application wiring: CORS, static frontend hosting, CLI registration."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from conftest import PROJECT_ROOT
from cqdp.api.dependencies import Studio
from cqdp.api.main import create_app
from cqdp.api.settings import StudioSettings
from cqdp.cli import build_parser


def _client(tmp_path: Path, dist: Path | None = None) -> TestClient:
    settings = StudioSettings(project_root=tmp_path, live_inference=False, frontend_dist=dist)
    return TestClient(create_app(settings, Studio(settings)))


def test_cors_allows_only_the_local_dev_origin(tmp_path: Path) -> None:
    client = _client(tmp_path)
    allowed = client.get("/api/health", headers={"Origin": "http://127.0.0.1:5173"})
    assert allowed.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"
    other = client.get("/api/health", headers={"Origin": "https://example.org"})
    assert "access-control-allow-origin" not in other.headers


def test_built_frontend_is_served_with_spa_fallback(tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>studio</title>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    client = _client(tmp_path, dist)
    assert "studio" in client.get("/").text
    assert "studio" in client.get("/experiments/deep/link").text
    assert client.get("/assets/app.js").text == "console.log(1)"
    assert client.get("/favicon.svg").text == "<svg/>"
    assert "studio" in client.get("/../../etc/passwd").text  # never escapes dist
    assert client.get("/api/unknown").status_code == 404


def test_settings_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CQDP_STUDIO_ORIGINS", "http://localhost:4000, http://localhost:4001")
    monkeypatch.setenv("CQDP_STUDIO_LIVE", "0")
    monkeypatch.setenv("CQDP_STUDIO_MAX_QUESTION_CHARS", "200")
    settings = StudioSettings.from_env(PROJECT_ROOT)
    assert settings.allowed_origins == ("http://localhost:4000", "http://localhost:4001")
    assert settings.live_inference is False
    assert settings.max_question_chars == 200


def test_cli_registers_the_studio_group() -> None:
    args = build_parser().parse_args(["studio", "serve", "--port", "8123", "--no-live"])
    assert args.command == "studio"
    assert args.port == 8123
    assert args.no_live is True
    assert build_parser().parse_args(["studio", "verify"]).studio_command == "verify"
