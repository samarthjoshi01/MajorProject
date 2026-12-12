"""Live inference mode: real generations from the verified local checkpoint.

The answer to one question with one action comes from
``cqdp.inference.engine.InferenceEngine.answer`` (prompt rendering, seeds,
decoding verification, generation records, exact-match aggregation and cost).
This module adds only what a local demonstration service needs around it:

* :class:`ModelManager` verifies the pinned checkpoint, loads it once on first
  use (never downloads it) and reuses it for every request;
* :class:`StudioCache` is a demonstration cache under ``<data root>/studio/``,
  separate from the research generation cache, so ad hoc outputs never enter
  an experiment artifact;
* :class:`InstrumentedBackend` wraps the backend to consult that cache, count
  finished generations for honest progress and stop at a generation boundary
  when a job is cancelled;
* for consistency actions, the experimental O25 semantic agreement is computed
  with ``cqdp.evaluation.agreement.aggregate_semantic`` on the same samples and
  reported separately from the exact-match decision.

Every live result is labelled ``mode="live"`` and carries the explicit
"not evaluated" status of ``cqdp.evaluation.api.user_question_evaluation_status``.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any

from cqdp.api.errors import InvalidInputError, UnavailableError
from cqdp.api.services.jobs import Job
from cqdp.api.services.status import CORE_ACTIONS, EXTENDED_ACTIONS, now_utc, studio_dir
from cqdp.hashing import hash_json
from cqdp.inference.backend import Backend, RawGeneration
from cqdp.inference.config import (
    ActionSpace,
    CoreSpace,
    ExtendedSpace,
    load_action_space,
    load_model_spec,
    load_prompt,
)
from cqdp.inference.prompting import RenderedPrompt
from cqdp.inference.schemas import ModelIdentity

LIVE_MODEL_SPEC = Path("configs/models/qwen2.5-0.5b-instruct.yaml")
PROMPT = Path("configs/prompts/qa_v1.yaml")
SEED_NAMESPACE = "studio-live-v1"
CUSTOM_SINGLE_ID = "A90"
CUSTOM_CONSISTENCY_ID = "A91"
CACHE_SCHEMA = "cqdp-studio-live-cache-v1"

BackendFactory = Callable[[], Backend]


class StudioCache:
    """Demonstration cache of raw generations, keyed by everything that determines them."""

    def __init__(self, root: Path) -> None:
        self.root = root

    @staticmethod
    def key(
        identity: ModelIdentity, prompt: RenderedPrompt, params: dict[str, Any], seed: int
    ) -> str:
        return hash_json(
            {
                "schema": CACHE_SCHEMA,
                "model": identity.model_dump(mode="json"),
                "prompt_sha256": prompt.sha256,
                "params": params,
                "seed": seed,
            }
        )

    def path(self, key: str) -> Path:
        return self.root / key[:2] / f"{key}.json"

    def get(self, key: str) -> tuple[RawGeneration, str] | None:
        path = self.path(key)
        if not path.is_file():
            return None
        try:
            entry = json.loads(path.read_bytes())
            if entry.get("schema") != CACHE_SCHEMA or hash_json(entry["raw"]) != entry["sha256"]:
                return None
            return RawGeneration(**entry["raw"]), str(entry["created_at"])
        except (ValueError, KeyError, TypeError):
            return None

    def put(self, key: str, raw: RawGeneration) -> None:
        path = self.path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = asdict(raw)
        entry = {
            "schema": CACHE_SCHEMA,
            "sha256": hash_json(data),
            "raw": data,
            "created_at": now_utc(),
        }
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(entry, sort_keys=True), encoding="utf-8")
        tmp.replace(path)


class InstrumentedBackend:
    """Delegates to the real backend; adds the demo cache, progress and cancellation."""

    def __init__(self, inner: Backend, cache: StudioCache | None, job: Job | None) -> None:
        self.inner = inner
        self.cache = cache
        self.job = job
        self.events: dict[int, dict[str, Any]] = {}

    @property
    def identity(self) -> ModelIdentity:
        return self.inner.identity

    @property
    def synthetic(self) -> bool:
        return self.inner.synthetic

    @property
    def load_s(self) -> float | None:
        return self.inner.load_s

    def render(self, messages: list[dict[str, str]]) -> RenderedPrompt:
        return self.inner.render(messages)

    def verify_decoding(self, params: dict[str, Any], input_tokens: int) -> dict[str, Any]:
        result = self.inner.verify_decoding(params, input_tokens)
        self.verification = result
        return result

    def warm_up(self, prompt: RenderedPrompt, params: dict[str, Any]) -> float:
        return self.inner.warm_up(prompt, params)

    def generate(self, prompt: RenderedPrompt, params: dict[str, Any], seed: int) -> RawGeneration:
        if self.job is not None:
            self.job.check_cancelled()
        key = StudioCache.key(self.identity, prompt, params, seed)
        if self.cache is not None:
            hit = self.cache.get(key)
            if hit is not None:
                raw, created = hit
                self.events[seed] = {"cache": "hit", "originally_generated_at": created}
                if self.job is not None:
                    self.job.advance()
                return raw
        started = now_utc()
        raw = self.inner.generate(prompt, params, seed)
        if self.cache is not None:
            self.cache.put(key, raw)
        self.events[seed] = {"cache": "miss", "generated_at": started}
        if self.job is not None:
            self.job.advance()
        return raw


_LIVE_PROVENANCE = {"all_new": "fresh", "all_hits": "cached", "mixed": "partly_cached"}
_LIVE_LABEL = {
    "all_new": "Freshly generated demonstration output; not part of any approved experiment",
    "all_hits": "Cached demonstration output, reused from an earlier identical Studio "
    "generation; not part of any approved experiment",
    "mixed": "Demonstration output, partly reused from the Studio demo cache; not part of "
    "any approved experiment",
}


class ModelManager:
    """Loads the verified checkpoint once and shares it; never downloads anything."""

    def __init__(
        self,
        project_root: Path,
        data_root: Path,
        *,
        factory: BackendFactory | None = None,
        cpu_threads: int | None = None,
    ) -> None:
        self.project_root = project_root
        self.data_root = data_root
        self.cpu_threads = cpu_threads
        self._factory = factory
        self._backend: Backend | None = None
        self._lock = threading.Lock()
        self.state = "not_loaded"
        self.error: str | None = None
        self.loaded_at: str | None = None
        self.load_s: float | None = None

    @property
    def spec(self) -> Any:
        return load_model_spec(self.project_root / LIVE_MODEL_SPEC)

    def check_files(self) -> tuple[bool, str | None]:
        if self._factory is not None:
            return True, None
        try:
            from cqdp.inference.models import verify_model

            verify_model(self.spec, self.data_root)
            return True, None
        except Exception as exc:
            return False, str(exc)

    def status(self, *, check: bool = True) -> dict[str, Any]:
        spec = self.spec
        installed, reason = self.check_files() if check and self.state != "loaded" else (True, None)
        return {
            "key": spec.key,
            "repo_id": spec.repo_id,
            "revision": spec.revision,
            "tokenizer_revision": spec.revision,
            "role": spec.role,
            "parameters": spec.facts.parameters,
            "device": "cpu",
            "dtype": "float32",
            "quantization": "none",
            "installed": installed,
            "state": self.state if installed else "not_installed",
            "loaded_at": self.loaded_at,
            "load_s": self.load_s,
            "error": self.error,
            "unavailable_reason": reason,
            "setup": None
            if installed
            else "Run `uv sync --locked --extra inference --extra studio` and "
            "`uv run cqdp models fetch` (about 1 GB, checksum-verified) once, then restart.",
            "synthetic_backend": self._factory is not None,
        }

    def backend(self, job: Job | None = None) -> Backend:
        with self._lock:
            if self._backend is not None:
                return self._backend
            self.state = "loading"
            if job is not None:
                job.stage = "loading model (first request only)"
            start = time.perf_counter()
            try:
                if self._factory is not None:
                    backend: Backend = self._factory()
                else:
                    installed, reason = self.check_files()
                    if not installed:
                        raise UnavailableError(
                            f"the live model is not installed: {reason}",
                            hint="run `uv run cqdp models fetch` once; the Studio never "
                            "downloads model files itself",
                        )
                    from cqdp.inference.transformers_backend import TransformersBackend

                    tb = TransformersBackend.from_spec(
                        self.spec,
                        self.data_root,
                        device="cpu",
                        dtype="float32",
                        num_threads=self.cpu_threads,
                    )
                    _ = tb.model  # load the weights now, once
                    backend = tb
            except ImportError as exc:
                self.state, self.error = "error", "the inference extra is not installed"
                raise UnavailableError(
                    "live inference needs the inference extra",
                    hint="uv sync --locked --extra nlp --extra embeddings --extra inference "
                    "--extra studio",
                ) from exc
            except Exception as exc:
                self.state, self.error = "error", str(exc)
                raise
            self.load_s = time.perf_counter() - start
            self.loaded_at = now_utc()
            self.state = "loaded"
            self.error = None
            self._backend = backend
            return backend


def studio_space(project_root: Path, custom: dict[str, Any] | None) -> ActionSpace:
    """The approved action space, plus a validated custom action when one is requested.

    Custom parameters pass the same Pydantic validators as the configured actions
    (strategy/parameter consistency, ranges) and later the backend's effective
    logits-processor verification.
    """
    space = load_action_space(project_root / CORE_ACTIONS, project_root / EXTENDED_ACTIONS)
    if not custom:
        return space
    single = {
        "action_id": CUSTOM_SINGLE_ID,
        "version": 1,
        "strategy": custom["strategy"],
        "temperature": custom.get("temperature"),
        "top_p": custom.get("top_p"),
        "min_p": custom.get("min_p"),
    }
    core = space.core.model_dump(mode="json")
    core["actions"].append({k: v for k, v in single.items() if v is not None})
    extended = space.extended.model_dump(mode="json") if space.extended else None
    samples = int(custom.get("samples") or 1)
    if samples > 1:
        if custom["strategy"] == "greedy":
            raise InvalidInputError("multi-sample consistency needs a stochastic base strategy")
        assert extended is not None
        extended["actions"].append(
            {
                "action_id": CUSTOM_CONSISTENCY_ID,
                "version": 1,
                "strategy": "consistency",
                "base_action": CUSTOM_SINGLE_ID,
                "samples": samples,
                "aggregation": "normalized_exact_strict_majority_v1",
            }
        )
    try:
        return ActionSpace(
            CoreSpace.model_validate(core, strict=False),
            ExtendedSpace.model_validate(extended, strict=False) if extended else None,
        )
    except ValueError as exc:
        raise InvalidInputError(f"invalid custom decoding parameters: {exc}") from exc


class LiveInference:
    """Builds the engine per request around the shared, loaded backend."""

    def __init__(
        self,
        project_root: Path,
        data_root: Path,
        models: ModelManager,
        *,
        global_seed: int,
        encoder: Callable[[], Any] | None = None,
        similarity_threshold: float | None = None,
    ) -> None:
        self.project_root = project_root
        self.data_root = data_root
        self.models = models
        self.global_seed = global_seed
        self.encoder = encoder
        self.similarity_threshold = similarity_threshold
        self.cache = StudioCache(studio_dir(data_root) / "live_cache")
        self.template = load_prompt(project_root / PROMPT)

    def resolve_action(
        self, action_id: str | None, custom: dict[str, Any] | None
    ) -> tuple[ActionSpace, str]:
        space = studio_space(self.project_root, custom)
        if custom:
            samples = int(custom.get("samples") or 1)
            return space, CUSTOM_CONSISTENCY_ID if samples > 1 else CUSTOM_SINGLE_ID
        if action_id is None or action_id not in space.ids:
            raise InvalidInputError(f"unknown decoding action {action_id!r}")
        return space, action_id

    def samples_for(self, action_id: str | None, custom: dict[str, Any] | None) -> int:
        space, resolved = self.resolve_action(action_id, custom)
        return int(space[resolved].samples)

    def answer(
        self,
        job: Job | None,
        question: str,
        action_id: str | None,
        *,
        custom: dict[str, Any] | None = None,
        seed: int | None = None,
        replicate: int = 0,
        max_new_tokens: int = 128,
        use_cache: bool = True,
    ) -> dict[str, Any]:
        from cqdp.evaluation.api import user_question_evaluation_status
        from cqdp.inference.engine import InferenceEngine

        space, resolved = self.resolve_action(action_id, custom)
        backend = self.models.backend(job)
        wrapped = InstrumentedBackend(backend, self.cache if use_cache else None, job)
        root_seed = self.global_seed if seed is None else seed
        engine = InferenceEngine(
            wrapped,
            space,
            self.template,
            global_seed=root_seed,
            seed_namespace=SEED_NAMESPACE,
            max_new_tokens=max_new_tokens,
        )
        if job is not None:
            job.stage = f"generating {resolved}"
        started = time.perf_counter()
        answer = engine.answer(question, resolved, replicate=replicate)
        wall_s = time.perf_counter() - started
        result = answer.as_dict()
        action = space[resolved]
        for generation in result["generations"]:
            generation.update(wrapped.events.get(generation["seed"], {"cache": "unknown"}))
        effective = answer.records[0].request.decoding if answer.records else None
        cache_states = {g.get("cache") for g in result["generations"]}
        cache_status = (
            "all_hits"
            if cache_states == {"hit"}
            else "all_new"
            if cache_states == {"miss"}
            else "mixed"
        )
        result.update(
            {
                "mode": "live",
                # A demo-cache hit is reused text, never labelled as a fresh generation.
                "provenance": _LIVE_PROVENANCE[cache_status],
                "label": _LIVE_LABEL[cache_status],
                "action": {
                    **action.model_dump(mode="json"),
                    "custom": resolved in (CUSTOM_SINGLE_ID, CUSTOM_CONSISTENCY_ID),
                    "space": space.space_of(resolved),
                },
                "effective_decoding": effective,
                "decoding_verification": getattr(wrapped, "verification", None),
                "root_seed": root_seed,
                "seed_namespace": SEED_NAMESPACE,
                "replicate": replicate,
                "max_new_tokens": max_new_tokens,
                "model": backend.identity.model_dump(mode="json"),
                "cache_status": cache_status,
                "request_wall_s": round(wall_s, 4),
                "evaluation": user_question_evaluation_status(),
                "semantic_agreement": None,
                "finished_at": now_utc(),
            }
        )
        if action.samples > 1:
            result["semantic_agreement"] = self._semantic(answer, int(action.samples))
        return result

    def _semantic(self, answer: Any, requested: int) -> dict[str, Any]:
        if self.encoder is None or self.similarity_threshold is None:
            return {"available": False, "reason": "the sentence encoder is not configured"}
        try:
            encoder = self.encoder()
        except Exception as exc:
            return {"available": False, "reason": getattr(exc, "message", str(exc))}
        from cqdp.evaluation.agreement import aggregate_semantic

        by_index = {r.request.sample_index: r for r in answer.records}
        ids = [by_index[i].generation_id if i in by_index else None for i in range(requested)]
        texts = [by_index[i].response_text if i in by_index else None for i in range(requested)]
        statuses = [
            by_index[i].completion_status if i in by_index else None for i in range(requested)
        ]
        outcome, elapsed = aggregate_semantic(
            base_outcome_id=f"live:{answer.query.query_id}:{answer.action_id}",
            variant_id=f"{answer.action_id}-SA1",
            generation_ids=ids,
            texts=texts,
            statuses=statuses,
            requested=requested,
            encoder=encoder,
            threshold=self.similarity_threshold,
        )
        data = outcome.model_dump(mode="json")
        selected = by_index_text(answer, data.get("selected_generation_id"))
        return {
            "available": True,
            "status": "experimental (O25), not validated",
            "method": data["method"],
            "similarity_threshold": data["similarity_threshold"],
            "outcome": data["outcome"],
            "winning_group": data["winning_group"],
            "selected_generation_id": data["selected_generation_id"],
            "selected_answer": selected,
            "abstention_reason": data["abstention_reason"],
            "pairwise_similarity": data["pairwise_similarity"],
            "pairwise_agree": data["pairwise_agree"],
            "pairwise_safeguard": data["pairwise_safeguard"],
            "aggregation_s": round(elapsed, 4),
            "note": "Agreement between samples is not evidence that the answer is correct.",
        }

    def persist(self, job: Job) -> None:
        directory = studio_dir(self.data_root) / "live_runs"
        directory.mkdir(parents=True, exist_ok=True)
        body = {
            "job": job.public(include_result=True),
            "notice": "demonstration output; not an experiment artifact; not evaluated",
        }
        (directory / f"{job.job_id}.json").write_text(
            json.dumps(body, indent=2, ensure_ascii=False), encoding="utf-8"
        )


def by_index_text(answer: Any, generation_id: str | None) -> str | None:
    if generation_id is None:
        return None
    return next((r.response_text for r in answer.records if r.generation_id == generation_id), None)
