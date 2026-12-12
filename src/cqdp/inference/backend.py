"""The backend interface shared by the real Transformers backend and the mock backend."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from cqdp.inference.prompting import RenderedPrompt
from cqdp.inference.schemas import ModelIdentity, Termination


class GenerationFailure(RuntimeError):
    """A generation could not be produced; ``category`` is an ErrorCategory value."""

    def __init__(self, category: str, message: str) -> None:
        super().__init__(message)
        self.category = category


@dataclass(frozen=True)
class RawGeneration:
    text: str
    generated_tokens: int
    termination: Termination
    generation_s: float
    gpu_peak_allocated_bytes: int | None = None


class Backend(Protocol):
    """What the runner needs from a backend. Rendering never needs the weights."""

    @property
    def identity(self) -> ModelIdentity: ...

    @property
    def synthetic(self) -> bool: ...

    def render(self, messages: list[dict[str, str]]) -> RenderedPrompt: ...

    def verify_decoding(self, params: dict[str, Any], input_tokens: int) -> dict[str, Any]: ...

    def generate(
        self, prompt: RenderedPrompt, params: dict[str, Any], seed: int
    ) -> RawGeneration: ...

    def warm_up(self, prompt: RenderedPrompt, params: dict[str, Any]) -> float: ...

    @property
    def load_s(self) -> float | None: ...
