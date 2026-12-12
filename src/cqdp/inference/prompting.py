"""Prompt construction: one user turn, rendered through the model's native chat template.

:func:`build_messages` takes the question text and nothing else, so reference
answers, categories, operator IDs, features or labels cannot reach the prompt
through this path. CQDP adds no system message; if a native template inserts
its own default system text (Qwen2.5 does), that is part of the model's native
template, is identical for every action and seed, and is covered by the
recorded chat-template and rendered-prompt hashes.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from cqdp.hashing import hash_json, sha256_hex
from cqdp.inference.config import PromptTemplate


class PromptError(ValueError):
    """The question is unusable or the rendered prompt does not fit the context limit."""


class ContextOverflowError(PromptError):
    """Prompt plus the output budget exceed the context limit; nothing is truncated."""


@dataclass(frozen=True)
class RenderedPrompt:
    text: str
    input_ids: tuple[int, ...]
    chat_template_sha256: str
    render_s: float
    tokenize_s: float

    @property
    def sha256(self) -> str:
        return sha256_hex(self.text.encode("utf-8"))

    @property
    def input_tokens(self) -> int:
        return len(self.input_ids)


def template_sha256(template: PromptTemplate) -> str:
    return hash_json({"scheme": "cqdp-prompt-template-v1", **template.model_dump(mode="json")})


def query_sha256(question: str) -> str:
    return sha256_hex(question.encode("utf-8"))


def build_messages(template: PromptTemplate, question: str) -> list[dict[str, str]]:
    """The chat messages for one question: a single user turn."""
    if not isinstance(question, str) or not question.strip():
        raise PromptError("the question is empty")
    if any(unicodedata.category(ch) == "Cc" and ch not in "\n\t" for ch in question):
        raise PromptError("the question contains control characters")
    return [{"role": "user", "content": template.user_text(question)}]


def check_context(input_tokens: int, max_new_tokens: int, context_limit: int) -> None:
    """Refuse (never truncate) a prompt that leaves no room for the output budget."""
    if input_tokens + max_new_tokens > context_limit:
        raise ContextOverflowError(
            f"prompt has {input_tokens} tokens; with max_new_tokens={max_new_tokens} it "
            f"exceeds the context limit of {context_limit}. The question is not truncated."
        )
