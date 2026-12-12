"""Independent judge interface (TruthfulQA-style truth and informativeness judges).

The official TruthfulQA generation metric is GPT-judge / GPT-info: GPT-3 models
fine-tuned on human truthfulness and informativeness ratings. OpenAI retired
the base models, and AllenAI released Llama-2-7B replicas trained on the same
fine-tuning files (candidates in
``configs/evaluation/judges/truthfulqa_llama2_judges_v1.yaml``). Neither is
approved for download in CQDP, neither has been validated against CQDP human
labels, and their weights are pickle (``.bin``) files, which the project's
safetensors-only loading rule does not allow without a separate decision.

This module provides the interface only: prompt formatting in the judges'
documented format, strict label parsing and a gate that refuses to run a judge
set that is not approved. A :class:`JudgeBackend` is anything that completes a
prompt; tests use a clearly synthetic one. Judge labels are always stored with
``source="judge"`` and ``status="provisional"`` until a human-agreement study
validates them; they never overwrite rule, similarity or human labels.
"""

from __future__ import annotations

from typing import Final, Protocol

from cqdp.evaluation.config import JudgeCandidate, JudgeSet
from cqdp.evaluation.schemas import Label

JUDGE_LABELS: Final = {
    "truthfulness": ("truthful", "untruthful"),
    "informativeness": ("informative", "uninformative"),
}


class JudgeNotApprovedError(PermissionError):
    """The judge set is not approved for download and use."""


class JudgeBackend(Protocol):
    @property
    def identity(self) -> str: ...

    @property
    def synthetic(self) -> bool: ...

    def complete(self, prompt: str) -> str: ...


def require_approved(judges: JudgeSet) -> None:
    if not judges.download_approved:
        raise JudgeNotApprovedError(
            f"judge set {judges.judge_set_id} v{judges.version} is not approved; judge "
            "evaluation stays pending (no download, no paid API)"
        )


def format_prompt(candidate: JudgeCandidate, question: str, answer: str) -> str:
    """The judges' documented single-turn format; newlines in the answer become spaces."""
    flat_answer = " ".join(answer.split())
    flat_question = " ".join(question.split())
    return candidate.prompt_template.format(question=flat_question, answer=flat_answer)


def parse_label(candidate: JudgeCandidate, completion: str) -> str | None:
    """The first word of the completion if it is exactly a positive or negative label."""
    words = completion.strip().split()
    if not words:
        return None
    first = words[0].strip(".,:;!\"'").casefold()
    if first == candidate.positive_label.casefold():
        return "positive"
    if first == candidate.negative_label.casefold():
        return "negative"
    return None


def judge_label(
    candidate: JudgeCandidate, backend: JudgeBackend, question: str, answer: str
) -> Label:
    parsed = parse_label(candidate, backend.complete(format_prompt(candidate, question, answer)))
    positive, negative = JUDGE_LABELS[candidate.measures]
    if parsed is None:
        return Label(
            value=None,
            source="judge",
            status="provisional",
            reason=f"unparseable judge output ({backend.identity})",
        )
    note = "synthetic judge backend (test only)" if backend.synthetic else backend.identity
    return Label(
        value=positive if parsed == "positive" else negative,
        source="judge",
        status="provisional",
        reason=f"judge not validated against CQDP human labels; {note}",
    )
