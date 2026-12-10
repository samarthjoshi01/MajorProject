"""Configuration of the operator set and the MP02 lexicon."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from cqdp.config import ConfigError, LogicalPath, read_yaml_mapping, validate_model
from cqdp.features import lexicons as lx
from cqdp.hashing import hash_json

OPERATORS_HASH_SCHEME = "cqdp-operators-config-v1"
DEFAULT_OPERATORS_CONFIG = Path("configs/interventions/operators_v1.yaml")
OPERATOR_IDS = ("ORIGINAL", "MP01", "MP02", "MP03", "MP04", "MA01", "MA02")
_STRICT = ConfigDict(extra="forbid", frozen=True, strict=True)
_WORD = r"^[a-z][a-z'-]{0,31}$"

# Words MP02 may never replace: meaning-bearing closed classes.
PROTECTED_WORDS = (
    lx.NEGATION
    | lx.QUANTIFIERS
    | lx.MODALS
    | lx.PRESUPPOSITION_TRIGGERS
    | lx.GROUNDING
    | lx.RELATIVE_TIME
    | lx.RESTRICTIVE
    | lx.COMPARISON
    | lx.CONDITIONALS
    | lx.SPATIAL_DEICTIC
    | set(lx.WH_WORDS)
)


class LexiconEntry(BaseModel):
    model_config = _STRICT

    lemma: Annotated[str, Field(pattern=_WORD)]
    pos: Literal["VERB", "ADJ", "ADV", "NOUN"]
    forms: dict[
        Annotated[str, Field(pattern=r"^[A-Z]{2,4}$")],
        Annotated[list[Annotated[str, Field(pattern=_WORD)]], Field(min_length=2, max_length=2)],
    ]
    allowed_deps: list[str] | None = None
    forbid_next: list[Annotated[str, Field(pattern=_WORD)]] = []
    forbid_prep_child: list[Annotated[str, Field(pattern=_WORD)]] = []
    note: Annotated[str, Field(max_length=500)] | None = None

    @model_validator(mode="after")
    def _forms_are_safe(self) -> LexiconEntry:
        if not self.forms:
            raise ValueError("an entry needs at least one form")
        for source, target in self.forms.values():
            if source == target:
                raise ValueError("a form must map to a different word")
            if source in PROTECTED_WORDS or target in PROTECTED_WORDS:
                raise ValueError("protected words cannot be substituted or introduced")
        return self


class Lexicon(BaseModel):
    model_config = _STRICT

    schema_version: Literal[1]
    lexicon_version: Annotated[str, Field(pattern=r"^[a-z0-9-]{1,64}$")]
    min_zipf_difference: Annotated[float, Field(ge=0.0, le=5.0)]
    entries: Annotated[list[LexiconEntry], Field(min_length=1)]

    @model_validator(mode="after")
    def _unique_sources(self) -> Lexicon:
        keys = [(e.lemma, e.pos) for e in self.entries]
        if len(keys) != len(set(keys)):
            raise ValueError("each (lemma, pos) may appear once")
        targets = {t for e in self.entries for _, t in e.forms.values()}
        sources = {s for e in self.entries for s, _ in e.forms.values()}
        if targets & sources:
            raise ValueError("a replacement may not itself be a substitutable source form")
        return self


class OperatorVersion(BaseModel):
    model_config = _STRICT

    operator_id: Literal["ORIGINAL", "MP01", "MP02", "MP03", "MP04", "MA01", "MA02"]
    version: Annotated[int, Field(ge=1)]


class PilotConfig(BaseModel):
    model_config = _STRICT

    size: Annotated[int, Field(ge=1, le=491)]
    seed_purpose: Annotated[str, Field(pattern=r"^[a-z0-9-]{1,64}$")]


class OperatorsConfig(BaseModel):
    model_config = _STRICT

    schema_version: Literal[1]
    operators: Annotated[list[OperatorVersion], Field(min_length=1)]
    mp02_lexicon: LogicalPath
    variants_per_item_operator: Literal[1]
    pilot: PilotConfig

    @model_validator(mode="after")
    def _original_first(self) -> OperatorsConfig:
        ids = [o.operator_id for o in self.operators]
        if len(ids) != len(set(ids)):
            raise ValueError("each operator may be listed once")
        if ids[0] != "ORIGINAL":
            raise ValueError("ORIGINAL (the unmodified control) must be the first operator")
        return self


def load_operators_config(path: Path = DEFAULT_OPERATORS_CONFIG) -> OperatorsConfig:
    return validate_model(OperatorsConfig, read_yaml_mapping(path), source=str(path))


def load_lexicon(config: OperatorsConfig, project_root: Path) -> Lexicon:
    path = project_root / config.mp02_lexicon
    return validate_model(Lexicon, read_yaml_mapping(path), source=str(path))


def operators_config_hash(config: OperatorsConfig, lexicon: Lexicon) -> str:
    return hash_json(
        {
            "scheme": OPERATORS_HASH_SCHEME,
            "config": config.model_dump(mode="json"),
            "mp02_lexicon": lexicon.model_dump(mode="json"),
        }
    )


__all__ = [
    "PROTECTED_WORDS",
    "ConfigError",
    "Lexicon",
    "LexiconEntry",
    "OperatorsConfig",
    "load_lexicon",
    "load_operators_config",
    "operators_config_hash",
]
