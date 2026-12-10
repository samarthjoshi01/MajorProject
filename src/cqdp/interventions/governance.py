"""Analysis roles of operators and quarantined variants (Phase 2 closure).

These decisions classify generated variants for analysis; they never change
generation. They are therefore kept out of the intervention set ID, so that
classifying an operator as exploratory or quarantining a variant leaves every
variant ID, text and feature row unchanged. Reports and audit exports record
:func:`governance_hash` instead.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from cqdp.config import read_yaml_mapping, validate_model
from cqdp.hashing import hash_json

GOVERNANCE_SCHEME = "cqdp-operator-governance-v1"
DEFAULT_GOVERNANCE_CONFIG = Path("configs/interventions/governance_v1.yaml")
_STRICT = ConfigDict(extra="forbid", frozen=True, strict=True)

Role = Literal["control", "primary_candidate", "exploratory", "exploratory_robustness"]
OperatorId = Literal["ORIGINAL", "MP01", "MP02", "MP03", "MP04", "MA01", "MA02"]
_ALLOWED: dict[str, frozenset[str]] = {
    "ORIGINAL": frozenset({"control"}),
    "MP": frozenset({"primary_candidate", "exploratory"}),
    "MA": frozenset({"exploratory_robustness"}),
}


class QuarantineEntry(BaseModel):
    model_config = _STRICT

    variant_id: Annotated[str, Field(pattern=r"^var_[0-9a-f]{16}$")]
    operator_id: OperatorId
    reason: Literal["suspected_answer_injection", "unresolved_references", "other"]
    basis: Annotated[str, Field(min_length=10, max_length=1000)]
    since: Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$")]


class Governance(BaseModel):
    model_config = _STRICT

    schema_version: Literal[1]
    roles: dict[OperatorId, Role]
    quarantine: list[QuarantineEntry] = []

    @model_validator(mode="after")
    def _consistent(self) -> Governance:
        for operator_id, role in self.roles.items():
            family = "ORIGINAL" if operator_id == "ORIGINAL" else operator_id[:2]
            if role not in _ALLOWED[family]:
                raise ValueError(f"{operator_id} cannot have the role {role}")
        ids = [q.variant_id for q in self.quarantine]
        if len(ids) != len(set(ids)):
            raise ValueError("a variant may be quarantined once")
        return self

    def role(self, operator_id: str) -> str:
        if operator_id not in self.roles:
            raise KeyError(f"no analysis role recorded for {operator_id}")
        return self.roles[operator_id]  # type: ignore[index,unused-ignore]

    @property
    def quarantined(self) -> frozenset[str]:
        return frozenset(q.variant_id for q in self.quarantine)


def load_governance(path: Path = DEFAULT_GOVERNANCE_CONFIG) -> Governance:
    return validate_model(Governance, read_yaml_mapping(path), source=str(path))


def governance_hash(governance: Governance) -> str:
    return hash_json(
        {"scheme": GOVERNANCE_SCHEME, "governance": governance.model_dump(mode="json")}
    )
