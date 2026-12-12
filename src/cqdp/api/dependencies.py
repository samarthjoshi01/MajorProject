"""The service container shared by all routes, built lazily from the settings.

Expensive pieces (artifact loading, spaCy, the encoder, the generative model) are
created on first use, so the API starts instantly and recorded mode never loads
a generative model.
"""

from __future__ import annotations

import threading
from functools import cached_property
from typing import Annotated, Any

from fastapi import Depends, Request

from cqdp.api.errors import UnavailableError
from cqdp.api.services.analysis import QueryAnalysisService
from cqdp.api.services.jobs import JobManager
from cqdp.api.services.live import LiveInference, ModelManager
from cqdp.api.services.recorded import RecordedStore
from cqdp.api.settings import StudioSettings


class Studio:
    def __init__(
        self,
        settings: StudioSettings,
        *,
        recorded: RecordedStore | None = None,
        analysis: QueryAnalysisService | None = None,
        models: ModelManager | None = None,
        encoder: Any = None,
    ) -> None:
        self.settings = settings
        self._lock = threading.Lock()
        self._recorded = recorded
        self._analysis = analysis
        self._models = models
        self._encoder_override = encoder
        self.jobs = JobManager(max_queued=settings.max_queued_jobs)

    # --- recorded ----------------------------------------------------------------------

    @property
    def recorded(self) -> RecordedStore:
        with self._lock:
            if self._recorded is None:
                try:
                    from cqdp.evaluation.api import EvaluationContext

                    ctx = EvaluationContext.from_configs(self.settings.project_root)
                except Exception as exc:
                    raise UnavailableError(
                        f"the recorded research artifacts are unavailable: {exc}",
                        hint="restore the Phase 4 backup, set CQDP_DATA_ROOT and run "
                        "`uv run cqdp studio verify`",
                    ) from exc
                self._recorded = RecordedStore(ctx, developer_mode=self.settings.developer_mode)
            return self._recorded

    def recorded_or_none(self) -> RecordedStore | None:
        try:
            return self.recorded
        except UnavailableError:
            return None

    @property
    def data_root(self) -> Any:
        if self._recorded is not None:
            return self._recorded.data_root
        from cqdp.config import load_config, resolve_runtime_paths
        from cqdp.data.commands import DEFAULT_PROJECT_CONFIG

        root = self.settings.project_root
        project = load_config(root / DEFAULT_PROJECT_CONFIG)
        return resolve_runtime_paths(project, root).data_root

    # --- analysis ----------------------------------------------------------------------

    @property
    def analysis(self) -> QueryAnalysisService:
        with self._lock:
            if self._analysis is None:
                self._analysis = QueryAnalysisService(
                    self.settings.project_root, max_chars=self.settings.max_question_chars
                )
            return self._analysis

    def encoder(self) -> Any:
        if self._encoder_override is not None:
            return self._encoder_override
        return self.analysis.encoder()

    # --- live --------------------------------------------------------------------------

    @property
    def models(self) -> ModelManager:
        with self._lock:
            if self._models is None:
                self._models = ModelManager(
                    self.settings.project_root,
                    self.data_root,
                    cpu_threads=self.settings.cpu_threads,
                )
            return self._models

    @cached_property
    def live(self) -> LiveInference:
        if not self.settings.live_inference:
            raise UnavailableError(
                "live inference is disabled (CQDP_STUDIO_LIVE=0)",
                hint="recorded experiment mode remains available",
            )
        recorded = self.recorded_or_none()
        threshold = None
        seed = 20261210
        if recorded is not None:
            seed = recorded.ctx.global_seed
            variants = recorded.ctx.config.aggregation_variants
            threshold = variants[0].similarity_threshold if variants else None
        return LiveInference(
            self.settings.project_root,
            self.data_root,
            self.models,
            global_seed=seed,
            encoder=self.encoder,
            similarity_threshold=threshold,
        )


def get_studio(request: Request) -> Studio:
    studio: Studio = request.app.state.studio
    return studio


StudioDep = Annotated[Studio, Depends(get_studio)]
