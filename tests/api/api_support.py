"""SYNTHETIC fixtures for the Studio API tests.

The recorded artifacts are MOCK-backend runs over invented questions, evaluated
with a fake bag-of-words encoder (see ``evaluation_support``). The live model is
the MOCK backend. Nothing here is a research measurement.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from conftest import PROJECT_ROOT
from cqdp.api.dependencies import Studio
from cqdp.api.main import create_app
from cqdp.api.services.live import ModelManager
from cqdp.api.services.recorded import RecordedStore
from cqdp.api.settings import StudioSettings
from cqdp.evaluation.api import EvaluationContext
from cqdp.evaluation.pipeline import evaluate_run
from cqdp.inference.mock_backend import MockBackend
from evaluation_support import (
    CONFIG,
    RUBRIC,
    SEED,
    FakeEncoder,
    default_records,
    mock_run,
    store,
)


class SlowMockBackend(MockBackend):
    """MOCK backend that sleeps per generation so queue and cancel states are observable."""

    def __init__(self, delay: float = 0.2) -> None:
        super().__init__()
        self.delay = delay

    def generate(self, prompt: Any, params: dict[str, Any], seed: int) -> Any:
        time.sleep(self.delay)
        return super().generate(prompt, params, seed)


def synthetic_studio(
    tmp_path: Path,
    *,
    developer_mode: bool = True,
    backend_delay: float = 0.0,
    live: bool = True,
    **settings: Any,
) -> tuple[Studio, EvaluationContext]:
    records = default_records()
    run_dir = mock_run(tmp_path, records, fail_first_a01=True, truncate_first_a02=True)
    evaluate_run(
        run_dir,
        store(records),
        CONFIG,
        RUBRIC,
        data_root=tmp_path / "data",
        project_root=tmp_path,
        encoder=FakeEncoder(),
        allow_synthetic=True,
    )
    ctx = EvaluationContext(
        project_root=PROJECT_ROOT,
        data_root=tmp_path / "data",
        global_seed=SEED,
        references=store(records),
        config=CONFIG,
        rubric=RUBRIC,
    )
    config = StudioSettings(project_root=PROJECT_ROOT, live_inference=live, **settings)
    factory = (lambda: SlowMockBackend(backend_delay)) if backend_delay else MockBackend
    studio = Studio(
        config,
        recorded=RecordedStore(ctx, developer_mode=developer_mode),
        models=ModelManager(PROJECT_ROOT, tmp_path / "data", factory=factory),
        encoder=FakeEncoder(),
    )
    return studio, ctx


def client_for(studio: Studio) -> TestClient:
    return TestClient(create_app(studio.settings, studio))


def wait_for(client: TestClient, job_id: str, timeout: float = 30.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        body: dict[str, Any] = client.get(f"/api/jobs/{job_id}").json()
        if body["state"] not in ("queued", "running"):
            return body
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} did not finish in {timeout} s")
