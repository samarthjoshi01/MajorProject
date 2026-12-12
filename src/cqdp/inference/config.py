"""Phase 3 configuration: pinned generative models, decoding actions, prompts, experiments.

Every file is validated strictly (unknown keys and type coercion are rejected).
Configurations describe *what* to run; nothing here imports PyTorch.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from cqdp.config import read_yaml_mapping, validate_model
from cqdp.hashing import hash_json
from cqdp.resources.config import PinnedFile

_STRICT = ConfigDict(extra="forbid", frozen=True, strict=True)
_KEY = r"^[a-z0-9][a-z0-9.-]{0,63}$"

DEFAULT_CORE_ACTIONS = Path("configs/decoding/core_v1.yaml")
DEFAULT_EXTENDED_ACTIONS = Path("configs/decoding/extended_v1.yaml")
DEFAULT_PROMPT = Path("configs/prompts/qa_v1.yaml")
DEFAULT_SMOKE_MODEL = Path("configs/models/qwen2.5-0.5b-instruct.yaml")
DEFAULT_SMOKE_EXPERIMENT = Path("configs/experiments/phase3_smoke_qwen05_v1.yaml")

Dtype = Literal["float32", "float16", "bfloat16"]
Device = Literal["cpu", "cuda"]


# --- models ---------------------------------------------------------------------------


class ArchitectureFacts(BaseModel):
    """Values copied from the pinned config.json; checked again on validation."""

    model_config = _STRICT

    architecture: Annotated[str, Field(pattern=r"^[A-Za-z0-9]{1,64}$")]
    model_type: Annotated[str, Field(pattern=r"^[a-z0-9_]{1,32}$")]
    parameters: Annotated[int, Field(gt=0)]
    num_hidden_layers: Annotated[int, Field(gt=0)]
    hidden_size: Annotated[int, Field(gt=0)]
    num_attention_heads: Annotated[int, Field(gt=0)]
    num_key_value_heads: Annotated[int, Field(gt=0)]
    vocab_size: Annotated[int, Field(gt=0)]
    max_position_embeddings: Annotated[int, Field(gt=0)]
    native_dtype: Dtype
    tie_word_embeddings: bool

    @property
    def head_dim(self) -> int:
        return self.hidden_size // self.num_attention_heads


class ModelSpec(BaseModel):
    """A causal language model pinned to one Hub commit and an explicit file list."""

    model_config = _STRICT

    schema_version: Literal[1]
    key: Annotated[str, Field(pattern=_KEY)]
    role: Literal["engineering_smoke", "research_candidate"]
    download_approved: bool
    repo_id: Annotated[str, Field(pattern=r"^[A-Za-z0-9][\w.-]{0,95}/[A-Za-z0-9][\w.-]{0,95}$")]
    revision: Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]
    license: Annotated[str, Field(pattern=r"^[A-Za-z0-9.+-]{1,64}$")]
    gated: bool
    context_window: Annotated[int, Field(gt=0)]
    facts: ArchitectureFacts
    supported_dtypes: dict[Device, list[Dtype]]
    files: Annotated[list[PinnedFile], Field(min_length=1)]

    @model_validator(mode="after")
    def _files(self) -> ModelSpec:
        paths = [f.path for f in self.files]
        if len(paths) != len(set(paths)):
            raise ValueError("each file may be listed once")
        if not any(p.endswith(".safetensors") for p in paths):
            raise ValueError("safetensors weights are required")
        if any(p.endswith((".bin", ".pt", ".pth", ".pkl", ".pickle", ".h5")) for p in paths):
            raise ValueError("pickle-based weight files are not allowed")
        for required in ("config.json", "tokenizer_config.json", "tokenizer.json"):
            if required not in paths:
                raise ValueError(f"{required} must be pinned")
        if self.context_window > self.facts.max_position_embeddings:
            raise ValueError("context_window cannot exceed max_position_embeddings")
        return self

    def url(self, path: str) -> str:
        return f"https://huggingface.co/{self.repo_id}/resolve/{self.revision}/{path}"

    @property
    def directory_name(self) -> str:
        return self.repo_id.replace("/", "--")

    @property
    def total_bytes(self) -> int:
        return sum(f.size_bytes for f in self.files)

    @property
    def weight_bytes(self) -> int:
        return sum(f.size_bytes for f in self.files if f.path.endswith(".safetensors"))


def load_model_spec(path: Path) -> ModelSpec:
    return validate_model(ModelSpec, read_yaml_mapping(path), source=str(path))


def model_spec_hash(spec: ModelSpec) -> str:
    return hash_json({"scheme": "cqdp-model-spec-v1", "spec": spec.model_dump(mode="json")})


# --- decoding actions -----------------------------------------------------------------


class SingleAction(BaseModel):
    """One generation with one decoding configuration (core action space)."""

    model_config = _STRICT

    action_id: Annotated[str, Field(pattern=r"^A\d{2}$")]
    version: Annotated[int, Field(ge=1)]
    strategy: Literal["greedy", "temperature", "top_p", "min_p"]
    temperature: Annotated[float, Field(gt=0.0, le=2.0)] | None = None
    top_p: Annotated[float, Field(gt=0.0, le=1.0)] | None = None
    min_p: Annotated[float, Field(gt=0.0, lt=1.0)] | None = None
    samples: Literal[1] = 1

    @model_validator(mode="after")
    def _consistent(self) -> SingleAction:
        s = self.strategy
        if s == "greedy":
            if any(v is not None for v in (self.temperature, self.top_p, self.min_p)):
                raise ValueError("greedy takes no temperature, top_p or min_p (do_sample=False)")
            return self
        if self.temperature is None:
            raise ValueError(f"{s} needs an explicit temperature")
        if s == "temperature" and (self.top_p not in (None, 1.0) or self.min_p is not None):
            raise ValueError("temperature sampling allows no top_p truncation or min_p")
        if s == "top_p" and (self.top_p is None or self.top_p >= 1.0 or self.min_p is not None):
            raise ValueError("top_p sampling needs 0 < top_p < 1 and no min_p")
        if s == "min_p" and (self.min_p is None or self.top_p not in (None, 1.0)):
            raise ValueError("min_p sampling needs min_p and no top_p truncation")
        return self

    @property
    def stochastic(self) -> bool:
        return self.strategy != "greedy"


class ConsistencyAction(BaseModel):
    """Several independent samples of a stochastic base action plus an aggregation rule."""

    model_config = _STRICT

    action_id: Annotated[str, Field(pattern=r"^A\d{2}$")]
    version: Annotated[int, Field(ge=1)]
    strategy: Literal["consistency"]
    base_action: Annotated[str, Field(pattern=r"^A\d{2}$")]
    samples: Annotated[int, Field(ge=2, le=16)]
    aggregation: Literal["normalized_exact_strict_majority_v1"]


class CoreSpace(BaseModel):
    model_config = _STRICT

    schema_version: Literal[1]
    space: Literal["core"]
    version: Annotated[int, Field(ge=1)]
    status: Literal["engineering_provisional", "frozen"]
    actions: Annotated[list[SingleAction], Field(min_length=1)]


class ExtendedSpace(BaseModel):
    model_config = _STRICT

    schema_version: Literal[1]
    space: Literal["extended"]
    version: Annotated[int, Field(ge=1)]
    status: Literal["engineering_provisional", "frozen"]
    actions: Annotated[list[ConsistencyAction], Field(min_length=1)]


Action = SingleAction | ConsistencyAction


class ActionSpace:
    """Core and extended actions, resolved and cross-checked."""

    def __init__(self, core: CoreSpace, extended: ExtendedSpace | None = None) -> None:
        self.core = core
        self.extended = extended
        ids = [a.action_id for a in core.actions] + [
            a.action_id for a in (extended.actions if extended else [])
        ]
        if len(ids) != len(set(ids)):
            raise ValueError("action IDs must be unique across the core and extended spaces")
        self._by_id: dict[str, Action] = {a.action_id: a for a in core.actions}
        for action in extended.actions if extended else []:
            base = self._by_id.get(action.base_action)
            if not isinstance(base, SingleAction):
                raise ValueError(
                    f"{action.action_id}: base action {action.base_action} is not core"
                )
            if not base.stochastic:
                raise ValueError(
                    f"{action.action_id}: a consistency action needs a stochastic base action"
                )
            self._by_id[action.action_id] = action

    def __getitem__(self, action_id: str) -> Action:
        try:
            return self._by_id[action_id]
        except KeyError:
            raise KeyError(f"unknown action {action_id}") from None

    def __contains__(self, action_id: object) -> bool:
        return action_id in self._by_id

    @property
    def ids(self) -> list[str]:
        return list(self._by_id)

    def base_of(self, action_id: str) -> SingleAction:
        action = self[action_id]
        if isinstance(action, SingleAction):
            return action
        base = self[action.base_action]
        assert isinstance(base, SingleAction)
        return base

    def space_of(self, action_id: str) -> str:
        return "core" if isinstance(self[action_id], SingleAction) else "extended"

    def as_json(self) -> dict[str, object]:
        return {
            "core": self.core.model_dump(mode="json"),
            "extended": None if self.extended is None else self.extended.model_dump(mode="json"),
        }


def load_action_space(
    core_path: Path = DEFAULT_CORE_ACTIONS, extended_path: Path | None = DEFAULT_EXTENDED_ACTIONS
) -> ActionSpace:
    core = validate_model(CoreSpace, read_yaml_mapping(core_path), source=str(core_path))
    extended = (
        None
        if extended_path is None
        else validate_model(
            ExtendedSpace, read_yaml_mapping(extended_path), source=str(extended_path)
        )
    )
    return ActionSpace(core, extended)


# --- prompts --------------------------------------------------------------------------


class PromptTemplate(BaseModel):
    """The semantic instruction and how it is combined with the question.

    The question is the only variable. The template is rendered through each
    model's own (native) chat template; no system message is added by CQDP.
    """

    model_config = _STRICT

    schema_version: Literal[1]
    template_id: Annotated[str, Field(pattern=_KEY)]
    version: Annotated[int, Field(ge=1)]
    status: Literal["provisional", "frozen"]
    instruction: Annotated[str, Field(min_length=1, max_length=2000)]
    user_message: Annotated[str, Field(min_length=1, max_length=2000)]

    @model_validator(mode="after")
    def _placeholders(self) -> PromptTemplate:
        msg = self.user_message
        if msg.count("{question}") != 1 or msg.count("{instruction}") != 1:
            raise ValueError("user_message must contain {instruction} and {question} once each")
        rest = msg.replace("{question}", "").replace("{instruction}", "")
        if "{" in rest or "}" in rest:
            raise ValueError("user_message may contain no other placeholders")
        return self

    def user_text(self, question: str) -> str:
        return self.user_message.replace("{instruction}", self.instruction).replace(
            "{question}", question
        )


def load_prompt(path: Path = DEFAULT_PROMPT) -> PromptTemplate:
    return validate_model(PromptTemplate, read_yaml_mapping(path), source=str(path))


# --- experiments ----------------------------------------------------------------------


class QuerySelection(BaseModel):
    model_config = _STRICT

    method: Literal["cqdp-pilot-category-round-robin-v1"]
    size: Annotated[int, Field(ge=1, le=491)]
    seed_purpose: Annotated[str, Field(pattern=_KEY)]
    exclude_unresolved_references: bool


class ExplicitItemSelection(BaseModel):
    """A fixed list of original training items, named by item ID (Phase 4).

    Used to generate for items that a sampled selection deliberately leaves
    out, such as the training item with unresolved contradictory references
    (O19), whose generation and cost are kept although it is excluded from
    reference-dependent metrics. Every item must be in the training partition;
    the reason for the list is recorded in the configuration.
    """

    model_config = _STRICT

    method: Literal["explicit-training-items-v1"]
    items: Annotated[
        list[Annotated[str, Field(pattern=r"^item_[0-9a-f]{16}$")]], Field(min_length=1)
    ]
    reason: Annotated[str, Field(min_length=1)]

    @model_validator(mode="after")
    def _unique(self) -> ExplicitItemSelection:
        if len(self.items) != len(set(self.items)):
            raise ValueError("items must be unique")
        return self


class Replicates(BaseModel):
    model_config = _STRICT

    deterministic: Literal[1] = 1
    stochastic: Annotated[int, Field(ge=1, le=20)]


class Execution(BaseModel):
    model_config = _STRICT

    backend: Literal["transformers"]
    device: Device
    dtype: Dtype
    quantization: Literal["none"] = "none"
    batch_size: Literal[1] = 1
    max_new_tokens: Annotated[int, Field(ge=1, le=4096)]
    context_limit: Annotated[int, Field(ge=16)]
    warmup_generations: Annotated[int, Field(ge=0, le=5)]
    num_threads: Annotated[int, Field(ge=1, le=256)] | None = None


class ExperimentConfig(BaseModel):
    """One planned set of generations. Only original training questions in Phase 3."""

    model_config = _STRICT

    schema_version: Literal[1]
    experiment_id: Annotated[str, Field(pattern=_KEY)]
    kind: Literal["engineering_smoke", "exploratory_pilot"]
    model_spec: Annotated[str, Field(min_length=1)]
    prompt: Annotated[str, Field(min_length=1)]
    core_actions: Annotated[str, Field(min_length=1)]
    extended_actions: Annotated[str, Field(min_length=1)] | None
    actions: Annotated[list[str], Field(min_length=1)]
    query_source: Literal["original"]
    partition: Literal["train"]
    selection: Annotated[QuerySelection | ExplicitItemSelection, Field(discriminator="method")]
    replicates: Replicates
    seed_namespace: Annotated[str, Field(pattern=_KEY)]
    execution: Execution

    @model_validator(mode="after")
    def _actions_unique(self) -> ExperimentConfig:
        if len(self.actions) != len(set(self.actions)):
            raise ValueError("actions must be unique")
        return self


def load_experiment(path: Path = DEFAULT_SMOKE_EXPERIMENT) -> ExperimentConfig:
    return validate_model(ExperimentConfig, read_yaml_mapping(path), source=str(path))


def experiment_hash(config: ExperimentConfig) -> str:
    return hash_json({"scheme": "cqdp-experiment-v1", "config": config.model_dump(mode="json")})
