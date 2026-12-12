"""Validated request bodies. Limits are enforced again against the runtime settings."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

_FORBID = ConfigDict(extra="forbid")
Question = Annotated[str, Field(min_length=1, max_length=2000)]
ActionId = Annotated[str, Field(pattern=r"^A\d{2}$")]
ItemId = Annotated[str, Field(pattern=r"^item_[0-9a-f]{16}$")]


class AnalyzeRequest(BaseModel):
    model_config = _FORBID
    question: Question
    include_embedding: bool = True


class InterveneRequest(BaseModel):
    """Either a training benchmark item (recorded variant) or free text (ad hoc)."""

    model_config = _FORBID
    operator_id: Annotated[str, Field(pattern=r"^(ORIGINAL|MP0[1-4]|MA0[12])$")]
    item_id: ItemId | None = None
    question: Question | None = None

    @model_validator(mode="after")
    def _one_source(self) -> InterveneRequest:
        if (self.item_id is None) == (self.question is None):
            raise ValueError("give exactly one of item_id (recorded) or question (ad hoc)")
        return self


class CustomDecoding(BaseModel):
    model_config = _FORBID
    strategy: Literal["greedy", "temperature", "top_p", "min_p"]
    temperature: Annotated[float, Field(gt=0.0, le=2.0)] | None = None
    top_p: Annotated[float, Field(gt=0.0, le=1.0)] | None = None
    min_p: Annotated[float, Field(gt=0.0, lt=1.0)] | None = None
    samples: Annotated[int, Field(ge=1, le=5)] = 1


class GenerateRequest(BaseModel):
    model_config = _FORBID
    question: Question
    action_id: ActionId | None = "A01"
    custom: CustomDecoding | None = None
    seed: Annotated[int, Field(ge=0, le=2**31 - 1)] | None = None
    replicate: Annotated[int, Field(ge=0, le=9)] = 0
    max_new_tokens: Annotated[int, Field(ge=8, le=512)] = 128
    use_cache: bool = True
    confirm_expensive: bool = False

    @model_validator(mode="after")
    def _action(self) -> GenerateRequest:
        if self.custom is None and self.action_id is None:
            raise ValueError("choose a decoding action or a custom configuration")
        return self


class CompareRequest(BaseModel):
    model_config = _FORBID
    question: Question
    action_ids: Annotated[list[ActionId], Field(min_length=2, max_length=4)]
    seed: Annotated[int, Field(ge=0, le=2**31 - 1)] | None = None
    replicate: Annotated[int, Field(ge=0, le=9)] = 0
    max_new_tokens: Annotated[int, Field(ge=8, le=512)] = 128
    use_cache: bool = True
    confirm_expensive: bool = False

    @model_validator(mode="after")
    def _unique(self) -> CompareRequest:
        if len(set(self.action_ids)) != len(self.action_ids):
            raise ValueError("each action may be compared once")
        return self
