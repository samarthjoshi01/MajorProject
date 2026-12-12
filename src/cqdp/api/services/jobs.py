"""A bounded, in-process job queue for CPU inference.

One worker thread executes jobs one at a time, so at most one generation runs
on the CPU. Jobs are explicit (submitted by a button press), deduplicated by a
fingerprint of their request, cancellable (immediately while queued, at the
next generation boundary while running) and report progress only as counts of
generations actually finished. No external queue, database or broker is used;
jobs live in memory and finished results are also written to the Studio's demo
directory by the caller.
"""

from __future__ import annotations

import queue
import threading
import traceback
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from cqdp.api.errors import BusyError, NotFoundError
from cqdp.api.services.status import now_utc

JobState = Literal["queued", "running", "completed", "failed", "cancelled"]
ACTIVE: frozenset[str] = frozenset({"queued", "running"})
HISTORY_LIMIT = 50


class JobCancelled(Exception):
    """Raised inside a running job at a generation boundary after a cancel request."""


@dataclass
class Job:
    job_id: str
    kind: str
    fingerprint: str
    summary: dict[str, Any]
    total_generations: int
    state: JobState = "queued"
    stage: str = "queued"
    completed_generations: int = 0
    created_at: str = field(default_factory=now_utc)
    started_at: str | None = None
    finished_at: str | None = None
    result: dict[str, Any] | None = None
    error: dict[str, Any] | None = None
    cancel_event: threading.Event = field(default_factory=threading.Event)

    def check_cancelled(self) -> None:
        if self.cancel_event.is_set():
            raise JobCancelled()

    def advance(self, n: int = 1) -> None:
        self.completed_generations += n

    def public(self, *, position: int | None = None, include_result: bool = True) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "kind": self.kind,
            "state": self.state,
            "stage": self.stage,
            "summary": self.summary,
            "progress": {
                "completed_generations": self.completed_generations,
                "total_generations": self.total_generations,
                "unit": "generations finished (cache hits included)",
            },
            "queue_position": position,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "cancel_requested": self.cancel_event.is_set(),
            "result": self.result if include_result else None,
            "error": self.error,
        }


Runner = Callable[[Job], dict[str, Any]]


class JobManager:
    def __init__(self, *, max_queued: int = 4) -> None:
        self.max_queued = max_queued
        self._jobs: dict[str, Job] = {}
        self._order: list[str] = []
        self._runners: dict[str, Runner] = {}
        self._queue: queue.Queue[str] = queue.Queue()
        self._lock = threading.Lock()
        self._worker = threading.Thread(target=self._loop, name="cqdp-studio-jobs", daemon=True)
        self._worker.start()

    # --- submission --------------------------------------------------------------------

    def submit(
        self,
        kind: str,
        fingerprint: str,
        summary: dict[str, Any],
        total_generations: int,
        runner: Runner,
    ) -> tuple[Job, bool]:
        """Queue a job, or return the identical active job (``deduplicated=True``)."""
        with self._lock:
            for job_id in self._order:
                job = self._jobs[job_id]
                if job.fingerprint == fingerprint and job.state in ACTIVE:
                    return job, True
            active = sum(1 for j in self._jobs.values() if j.state in ACTIVE)
            if active >= self.max_queued:
                raise BusyError(
                    f"{active} inference jobs are already queued or running",
                    hint="wait for a job to finish or cancel one; CPU inference runs one job "
                    "at a time",
                )
            job = Job(f"job_{uuid.uuid4().hex[:16]}", kind, fingerprint, summary, total_generations)
            self._jobs[job.job_id] = job
            self._order.append(job.job_id)
            self._runners[job.job_id] = runner
            self._trim()
        self._queue.put(job.job_id)
        return job, False

    def _trim(self) -> None:
        finished = [j for j in self._order if self._jobs[j].state not in ACTIVE]
        while len(self._order) > HISTORY_LIMIT and finished:
            victim = finished.pop(0)
            self._order.remove(victim)
            self._jobs.pop(victim, None)
            self._runners.pop(victim, None)

    # --- inspection --------------------------------------------------------------------

    def get(self, job_id: str) -> Job:
        job = self._jobs.get(job_id)
        if job is None:
            raise NotFoundError(f"no job {job_id!r} (jobs are kept in memory for this session)")
        return job

    def position(self, job: Job) -> int | None:
        if job.state != "queued":
            return None
        queued = [j for j in self._order if self._jobs[j].state == "queued"]
        return queued.index(job.job_id) + 1 if job.job_id in queued else None

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            jobs = [self._jobs[j] for j in reversed(self._order)]
        return [j.public(position=self.position(j), include_result=False) for j in jobs]

    def cancel(self, job_id: str) -> Job:
        job = self.get(job_id)
        with self._lock:
            if job.state == "queued":
                job.state = "cancelled"
                job.stage = "cancelled before start"
                job.finished_at = now_utc()
            elif job.state == "running":
                job.cancel_event.set()
                job.stage = "cancelling at the next generation boundary"
        return job

    def busy(self) -> bool:
        return any(j.state in ACTIVE for j in self._jobs.values())

    # --- worker ------------------------------------------------------------------------

    def _loop(self) -> None:
        while True:
            job_id = self._queue.get()
            job = self._jobs.get(job_id)
            runner = self._runners.get(job_id)
            if job is None or runner is None or job.state != "queued":
                continue
            job.state = "running"
            job.stage = "starting"
            job.started_at = now_utc()
            try:
                job.result = runner(job)
                job.state = "completed"
                job.stage = "completed"
            except JobCancelled:
                job.state = "cancelled"
                job.stage = "cancelled; partial outputs discarded"
            except Exception as exc:
                job.state = "failed"
                job.stage = "failed"
                job.error = {
                    "code": getattr(exc, "code", type(exc).__name__),
                    "message": getattr(exc, "message", str(exc)) or type(exc).__name__,
                    "hint": getattr(exc, "hint", None),
                    "trace_tail": traceback.format_exc(limit=2).splitlines()[-1],
                }
            finally:
                job.finished_at = now_utc()
                self._runners.pop(job_id, None)
