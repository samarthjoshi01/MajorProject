"""Runtime settings of the Studio API, read from the environment once at start-up."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
DEFAULT_ORIGINS = ("http://127.0.0.1:5173", "http://localhost:5173")


def _int(name: str, default: int) -> int:
    value = os.environ.get(name)
    return default if value in (None, "") else int(value)


def _bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value in (None, ""):
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class StudioSettings:
    """Everything configurable about the Studio; no secrets, no network endpoints.

    ``project_root`` is the repository checkout (configs live there); the data root
    comes from the project configuration and ``CQDP_DATA_ROOT`` exactly as for the CLI.
    """

    project_root: Path = field(default_factory=Path.cwd)
    allowed_origins: tuple[str, ...] = DEFAULT_ORIGINS
    max_question_chars: int = 500
    max_new_tokens_limit: int = 256
    max_queued_jobs: int = 4
    max_generations_per_job: int = 16
    confirm_generations_above: int = 3
    live_inference: bool = True
    developer_mode: bool = False
    frontend_dist: Path | None = None
    cpu_threads: int | None = None

    @classmethod
    def from_env(cls, project_root: Path | None = None) -> StudioSettings:
        root = project_root or Path(os.environ.get("CQDP_PROJECT_ROOT") or Path.cwd())
        origins = os.environ.get("CQDP_STUDIO_ORIGINS")
        dist = os.environ.get("CQDP_STUDIO_FRONTEND_DIST")
        default_dist = root / "frontend" / "dist"
        threads = os.environ.get("CQDP_STUDIO_CPU_THREADS")
        return cls(
            project_root=root,
            allowed_origins=tuple(o.strip() for o in origins.split(",") if o.strip())
            if origins
            else DEFAULT_ORIGINS,
            max_question_chars=_int("CQDP_STUDIO_MAX_QUESTION_CHARS", 500),
            max_new_tokens_limit=_int("CQDP_STUDIO_MAX_NEW_TOKENS", 256),
            live_inference=_bool("CQDP_STUDIO_LIVE", True),
            developer_mode=_bool("CQDP_STUDIO_DEVELOPER_MODE", False),
            frontend_dist=Path(dist) if dist else (default_dist if default_dist.is_dir() else None),
            cpu_threads=int(threads) if threads else None,
        )
