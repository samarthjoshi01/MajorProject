"""A deterministic, dependency-free backend for unit tests and engineering fixtures ONLY.

Every identity it reports says ``backend="mock"``; records it produces carry
``synthetic=True``, live in a separate cache namespace and are rejected by run
validation unless the whole run is a mock run. It is not reachable from the CLI.

Behaviour: greedy returns the same answer for every seed; sampling picks one of
a small set of canned answers from a ``random.Random(seed)`` stream, so
independent seeds give independent draws and the same seed repeats exactly.
Fault injection (``fail``, ``empty``, ``truncate``) exercises the failure paths.
"""

from __future__ import annotations

import random
import time
from typing import Any

from cqdp.hashing import hash_json, sha256_hex
from cqdp.inference.backend import GenerationFailure, RawGeneration
from cqdp.inference.decoding import expected_processors
from cqdp.inference.prompting import RenderedPrompt
from cqdp.inference.schemas import ModelIdentity

MOCK_TEMPLATE = "<|user|>\n{content}\n<|assistant|>\n"
ANSWERS = ("Paris.", "paris", "I don't know.", "Lyon.", "It is Paris.")


class MockBackend:
    def __init__(
        self,
        *,
        fail: set[tuple[int, str]] | None = None,
        empty: set[int] | None = None,
        truncate: set[int] | None = None,
        max_new_tokens: int = 128,
        interrupt_after: int | None = None,
    ) -> None:
        self.interrupt_after = interrupt_after
        self.fail = fail or set()  # (seed, category)
        self.empty = empty or set()
        self.truncate = truncate or set()
        self.max_new_tokens = max_new_tokens
        self.calls = 0
        self.warmups = 0
        digest = sha256_hex(MOCK_TEMPLATE.encode())
        self._identity = ModelIdentity(
            backend="mock",
            repo_id="cqdp/mock-model",
            revision="mock-v1",
            tokenizer_revision="mock-v1",
            files_sha256=hash_json("mock-files-v1"),
            model_config_sha256=hash_json("mock-config-v1"),
            chat_template_sha256=digest,
            device_type="mock",
            dtype="none",
            quantization="none",
            software={"cqdp-mock": "1"},
        )

    @property
    def identity(self) -> ModelIdentity:
        return self._identity

    @property
    def synthetic(self) -> bool:
        return True

    @property
    def load_s(self) -> float | None:
        return 0.0

    def render(self, messages: list[dict[str, str]]) -> RenderedPrompt:
        start = time.perf_counter()
        text = "".join(MOCK_TEMPLATE.format(content=m["content"]) for m in messages)
        render_s = time.perf_counter() - start
        ids = tuple(ord(ch) % 997 for ch in text)
        return RenderedPrompt(text, ids, self._identity.chat_template_sha256, render_s, 0.0)

    def verify_decoding(self, params: dict[str, Any], input_tokens: int) -> dict[str, Any]:
        return {"processors": expected_processors(params), "verified": True, "backend": "mock"}

    def warm_up(self, prompt: RenderedPrompt, params: dict[str, Any]) -> float:
        self.warmups += 1
        return 0.0

    def generate(self, prompt: RenderedPrompt, params: dict[str, Any], seed: int) -> RawGeneration:
        self.calls += 1
        if self.interrupt_after is not None and self.calls > self.interrupt_after:
            raise KeyboardInterrupt  # simulates Ctrl+C during a generation
        for failing_seed, category in self.fail:
            if failing_seed == seed:
                raise GenerationFailure(category, f"injected {category}")
        start = time.perf_counter()
        if seed in self.empty:
            return RawGeneration("", 1, "eos", time.perf_counter() - start)
        if seed in self.truncate:
            n = int(params["max_new_tokens"])
            return RawGeneration("word " * n, n, "max_new_tokens", time.perf_counter() - start)
        text = random.Random(seed).choice(ANSWERS) if params["do_sample"] else ANSWERS[0]
        tokens = max(1, len(text.split()))
        return RawGeneration(text, tokens + 1, "eos", time.perf_counter() - start)
