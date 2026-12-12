"""CLI-independent inference interface (for ``cqdp inference generate`` and Phase 4.5).

:class:`InferenceEngine` wraps one loaded backend and answers one question with
one action, returning structured records: every constituent generation, the
aggregation for consistency actions, token counts, latency and the full
deployment cost. It never evaluates correctness and attaches no label or risk
score; automatic CQDP action selection does not exist before Phase 7.

Ad hoc answers are not written to the research cache or any run artifact.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from cqdp.inference import consistency
from cqdp.inference.backend import Backend, GenerationFailure
from cqdp.inference.config import ActionSpace, PromptTemplate, SingleAction
from cqdp.inference.prompting import build_messages, check_context
from cqdp.inference.queries import QueryInput, user_query
from cqdp.inference.runner import PlannedDraw, _record, _requests_for
from cqdp.inference.schemas import ActionCost, AggregationResult, GenerationRecord

NOT_EVALUATED = (
    "Not evaluated: no correctness, hallucination or risk judgement is made. "
    "Automatic CQDP decoding selection becomes available in Phase 7."
)


@dataclass(frozen=True)
class ActionAnswer:
    query: QueryInput
    action_id: str
    records: list[GenerationRecord]
    failures: list[dict[str, Any]]
    aggregation: AggregationResult
    cost: ActionCost | None
    note: str = NOT_EVALUATED

    @property
    def answer(self) -> str | None:
        selected = self.aggregation.selected_generation_id
        return next((r.response_text for r in self.records if r.generation_id == selected), None)

    def as_dict(self) -> dict[str, Any]:
        return {
            "query_id": self.query.query_id,
            "action_id": self.action_id,
            "answer": self.answer,
            "aggregation": self.aggregation.model_dump(mode="json"),
            "cost": None if self.cost is None else self.cost.model_dump(mode="json"),
            "generations": [
                {
                    "generation_id": r.generation_id,
                    "sample_index": r.request.sample_index,
                    "seed": r.request.seed,
                    "response_text": r.response_text,
                    "input_tokens": r.request.prompt.input_tokens,
                    "generated_tokens": r.generated_tokens,
                    "termination": r.termination,
                    "completion_status": r.completion_status,
                    "generation_s": r.measurement.generation_s,
                    "output_tokens_per_s": r.measurement.output_tokens_per_s,
                }
                for r in self.records
            ],
            "failures": self.failures,
            "note": self.note,
        }


class InferenceEngine:
    def __init__(
        self,
        backend: Backend,
        space: ActionSpace,
        template: PromptTemplate,
        *,
        global_seed: int,
        seed_namespace: str = "interactive-v1",
        max_new_tokens: int = 128,
        context_limit: int = 4096,
    ) -> None:
        self.backend = backend
        self.space = space
        self.template = template
        self.global_seed = global_seed
        self.seed_namespace = seed_namespace
        self.max_new_tokens = max_new_tokens
        self.context_limit = context_limit

    def actions(self) -> list[dict[str, Any]]:
        out = []
        for action_id in self.space.ids:
            action = self.space[action_id]
            out.append({"space": self.space.space_of(action_id), **action.model_dump(mode="json")})
        return out

    def answer(
        self, question: str | QueryInput, action_id: str, *, replicate: int = 0
    ) -> ActionAnswer:
        query = question if isinstance(question, QueryInput) else user_query(question)
        prompt = self.backend.render(build_messages(self.template, query.question))
        requests = _requests_for(
            self.backend,
            self.template,
            prompt,
            self.space,
            action_id,
            query,
            replicate,
            global_seed=self.global_seed,
            namespace=self.seed_namespace,
            max_new_tokens=self.max_new_tokens,
            context_limit=self.context_limit,
        )
        check_context(prompt.input_tokens, self.max_new_tokens, self.context_limit)
        params = dict(requests[0].decoding)
        self.backend.verify_decoding(params, prompt.input_tokens)
        records: list[GenerationRecord | None] = []
        failures = []
        for request in requests:
            draw = PlannedDraw(query, prompt, request, action_id, replicate, request.sample_index)
            try:
                raw = self.backend.generate(prompt, params, request.seed)
            except GenerationFailure as exc:
                failures.append(
                    {"sample_index": request.sample_index, "error_category": exc.category}
                )
                records.append(None)
                continue
            records.append(
                _record(draw, self.backend, raw, warm=True, synthetic=self.backend.synthetic)
            )
        present = [r for r in records if r is not None]
        if isinstance(self.space[action_id], SingleAction):
            aggregation = consistency.single(present[0].generation_id if present else None)
        else:
            aggregation = consistency.aggregate(
                [r.generation_id if r else None for r in records],
                [r.response_text if r else None for r in records],
                [r.completion_status if r else None for r in records],
                len(requests),
            )
        cost = None
        if len(present) == len(requests):
            gen_s = sum(r.measurement.generation_s for r in present)
            cost = ActionCost(
                generations=len(present),
                input_tokens=sum(r.request.prompt.input_tokens for r in present),
                output_tokens=sum(r.generated_tokens for r in present),
                generation_s=gen_s,
                aggregation_s=aggregation.aggregation_s,
                total_s=gen_s + aggregation.aggregation_s,
                execution_mode="sequential_batch_1",
            )
        return ActionAnswer(query, action_id, present, failures, aggregation, cost)
