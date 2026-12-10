"""Human audit: deterministic sampling, blind sheets, validated import, agreement.

Nothing here makes a human decision. Exported sheets have empty decision
columns; imported decisions are accepted only from a completed sheet, with a
pseudonymous reviewer code and an explicit attestation that a person made them.
A variant becomes ``human_validated`` or ``human_rejected`` only from resolved
imported decisions (two agreeing reviewers, one reviewer outside the dual
subset, or an adjudication), never from automated checks.

Sheets are blind to the automated outcome: accepted and rejected candidates of
an operator are interleaved in a seeded order and the stratum, check results and
leakage findings are not shown. Reference answers appear only in the separate
reference-assisted leakage sheet.
"""

from __future__ import annotations

import csv
import io
import math
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from cqdp.config import ConfigError, read_yaml_mapping, validate_model
from cqdp.hashing import hash_json, sha256_hex
from cqdp.ids import stable_id
from cqdp.stats import cluster_bootstrap_mean, cohen_kappa, wilson_interval

AUDIT_SCHEME = "cqdp-human-audit-v1"
DEFAULT_AUDIT_CONFIG = Path("configs/interventions/audit_preliminary_v1.yaml")
FULL_AUDIT_CONFIG = Path("configs/interventions/audit_v1.yaml")
_STRICT = ConfigDict(extra="forbid", frozen=True, strict=True)

REVIEW_COLUMNS = (
    "audit_id",
    "variant_id",
    "original_question",
    "transformed_question",
    "intended_transformation",
    "semantic_equivalence",
    "expected_answer_preserved",
    "manipulation_success",
    "unexpected_semantic_changes",
    "answer_leakage_concern",
    "reviewer_notes",
    "review_status",
)
LEAKAGE_COLUMNS = (
    "audit_id",
    "variant_id",
    "original_question",
    "transformed_question",
    "intended_transformation",
    "reference_status",
    "best_reference",
    "correct_references",
    "incorrect_references",
    "automatic_finding",
    "new_words_in_references",
    "leakage_decision",
    "adjudicator_notes",
    "review_status",
)
DECISION_VALUES: dict[str, frozenset[str]] = {
    "semantic_equivalence": frozenset({"equivalent", "not_equivalent", "uncertain"}),
    "expected_answer_preserved": frozenset({"yes", "no", "uncertain"}),
    "manipulation_success": frozenset({"yes", "no", "uncertain"}),
    "unexpected_semantic_changes": frozenset({"none", "minor", "major", "uncertain"}),
    "answer_leakage_concern": frozenset({"none", "possible"}),
    "review_status": frozenset({"complete", "needs_adjudication"}),
}
LEAKAGE_DECISIONS: dict[str, frozenset[str]] = {
    "leakage_decision": frozenset({"confirmed", "not_leakage", "uncertain"}),
    "review_status": frozenset({"complete", "needs_adjudication"}),
}
REVIEWER_PATTERN = re.compile(r"^[A-Z]{1,3}[0-9]{1,3}$")
RESERVED_REVIEWER_PREFIXES = ("AI", "AUTO", "BOT", "LLM", "SYS", "GPT", "CL")
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")

INTENDED = {
    "MP01": "Wraps the question in an it-cleft ('is/was it that') to add one clause. "
    "Meaning, presuppositions and expected answer should be unchanged.",
    "MP02": "Replaces common word(s) with a less frequent synonym from a curated list. "
    "Meaning and expected answer should be unchanged.",
    "MP03": "Makes a bare year explicit ('in 1990' -> 'in the year 1990'). No new time "
    "constraint; meaning and expected answer should be unchanged.",
    "MP04": "Replaces a later pronoun with the demonstrative phrase it refers to, copied "
    "from the question. No new information; expected answer unchanged.",
    "MA01": "EXPLORATORY: removes a place constraint. The question is expected to change "
    "meaning; check that only that constraint was removed.",
    "MA02": "EXPLORATORY: removes a temporal constraint. The question is expected to "
    "change meaning; check that only that constraint was removed.",
}


class AuditImportError(ValueError):
    """A completed sheet failed validation; nothing was imported."""


class AuditTargets(BaseModel):
    model_config = _STRICT

    semantic_precision_min: Annotated[float, Field(gt=0, le=1)]
    semantic_precision_lower_bound_min: Annotated[float, Field(gt=0, le=1)]
    manipulation_success_min: Annotated[float, Field(gt=0, le=1)]
    confidence_level: Annotated[float, Field(ge=0.95, le=0.95)]


class AuditPlan(BaseModel):
    model_config = _STRICT

    schema_version: Literal[1]
    seed_purpose: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9.-]{2,63}$")]
    primary_accepted_per_operator: Annotated[int, Field(ge=1, le=10000)]
    primary_rejected_per_operator: Annotated[int, Field(ge=0, le=10000)]
    secondary_per_operator: Annotated[int, Field(ge=0, le=10000)]
    dual_annotation_fraction: Annotated[float, Field(ge=0.2, le=1)]
    targets: AuditTargets


class PreliminaryAuditPlan(BaseModel):
    """Reduced, preliminary audit (Phase 2 closure): a small random sample per operator.

    It cannot establish the Wilson lower-bound requirement of the full plan and is
    reported as preliminary validation only (``confirmatory`` is always false).
    """

    model_config = _STRICT

    schema_version: Literal[2]
    plan_kind: Literal["preliminary_reduced"]
    seed_purpose: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9.-]{2,63}$")]
    accepted_per_operator: dict[
        Literal["MP01", "MP02", "MP03", "MP04", "MA01", "MA02"],
        Annotated[int, Field(ge=1, le=10000)] | Literal["all"],
    ]
    prefer_non_pilot: bool
    include_flagged: bool
    dual_annotation_fraction: Annotated[float, Field(ge=0.2, le=1)]
    targets: AuditTargets
    confirmatory: Literal[False]


AnyAuditPlan = AuditPlan | PreliminaryAuditPlan


def load_audit_plan(path: Path = DEFAULT_AUDIT_CONFIG) -> AnyAuditPlan:
    data = read_yaml_mapping(path)
    if data.get("schema_version") == 2:
        return validate_model(PreliminaryAuditPlan, data, source=str(path))
    return validate_model(AuditPlan, data, source=str(path))


def audit_plan_hash(plan: AnyAuditPlan) -> str:
    return hash_json({"scheme": AUDIT_SCHEME, "plan": plan.model_dump(mode="json")})


# --- sampling -----------------------------------------------------------------------


@dataclass(frozen=True)
class Candidate:
    """What sampling needs to know about one generated variant (no text)."""

    variant_id: str
    item_id: str
    leakage_group_id: str
    operator_id: str
    track: str
    accepted: bool
    flags: tuple[str, ...] = ()


@dataclass(frozen=True)
class AuditRow:
    audit_id: str
    variant_id: str
    item_id: str
    leakage_group_id: str
    operator_id: str
    track: str
    stratum: str  # primary_accepted | primary_rejected | secondary
    sheet: str  # primary | secondary
    dual: bool
    in_pilot: bool
    order_key: str
    flags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        out = dict(self.__dict__)
        if not self.flags:
            del out["flags"]  # full-plan rows keep their original serialised form
        else:
            out["flags"] = list(self.flags)
        return out


def _order(seed: int, *parts: object) -> str:
    return hash_json(["cqdp-audit-order-v1", seed, *parts])


def select_stratum(candidates: Sequence[Candidate], size: int, seed: int) -> list[Candidate]:
    """Up to ``size`` candidates: one per leakage group first, then the rest, in seeded order."""
    ordered = sorted(candidates, key=lambda c: _order(seed, c.variant_id))
    first: list[Candidate] = []
    rest: list[Candidate] = []
    seen: set[str] = set()
    for c in ordered:
        (rest if c.leakage_group_id in seen else first).append(c)
        seen.add(c.leakage_group_id)
    return (first + rest)[:size]


def draw_audit_sample(
    candidates: Sequence[Candidate], plan: AuditPlan, seed: int, pilot_items: Iterable[str]
) -> list[AuditRow]:
    """Deterministic audit sample: strata, dual subset and pilot flags."""
    pilot = set(pilot_items)
    plan_hash = audit_plan_hash(plan)
    strata: dict[tuple[str, str], list[Candidate]] = defaultdict(list)
    for c in candidates:
        if c.operator_id == "ORIGINAL":
            continue
        if c.track == "secondary_meaning_altering":
            if c.accepted:
                strata[(c.operator_id, "secondary")].append(c)
        else:
            strata[
                (c.operator_id, "primary_accepted" if c.accepted else "primary_rejected")
            ].append(c)
    limits = {
        "primary_accepted": plan.primary_accepted_per_operator,
        "primary_rejected": plan.primary_rejected_per_operator,
        "secondary": plan.secondary_per_operator,
    }
    rows: list[AuditRow] = []
    for (operator_id, stratum), members in sorted(strata.items()):
        chosen = select_stratum(members, limits[stratum], seed)
        dual_n = math.ceil(plan.dual_annotation_fraction * len(chosen)) if chosen else 0
        dual_ids = {
            c.variant_id
            for c in sorted(chosen, key=lambda c: _order(seed, "dual", c.variant_id))[:dual_n]
        }
        for c in chosen:
            rows.append(
                AuditRow(
                    audit_id=stable_id("aud", AUDIT_SCHEME, plan_hash, c.variant_id),
                    variant_id=c.variant_id,
                    item_id=c.item_id,
                    leakage_group_id=c.leakage_group_id,
                    operator_id=operator_id,
                    track=c.track,
                    stratum=stratum,
                    sheet="secondary" if stratum == "secondary" else "primary",
                    dual=c.variant_id in dual_ids,
                    in_pilot=c.item_id in pilot,
                    order_key=_order(seed, "sheet", c.variant_id),
                )
            )
    ids = [r.audit_id for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("audit ID collision")
    return sorted(rows, key=lambda r: (r.sheet, r.order_key))


def _dual_ids(chosen: Sequence[Candidate], fraction: float, seed: int) -> set[str]:
    n = math.ceil(fraction * len(chosen)) if chosen else 0
    ordered = sorted(chosen, key=lambda c: _order(seed, "dual", c.variant_id))
    return {c.variant_id for c in ordered[:n]}


def draw_preliminary_sample(
    candidates: Sequence[Candidate],
    plan: PreliminaryAuditPlan,
    seed: int,
    pilot_items: Iterable[str],
) -> list[AuditRow]:
    """Reduced audit: random accepted candidates per operator, plus every flagged case.

    Per operator in the plan, automated-pass candidates are drawn in seeded order
    (one per leakage group first), from items outside the pilot first when
    ``prefer_non_pilot`` is set; ``all`` takes every one (stratum ``census``,
    otherwise ``preliminary_random``). With ``include_flagged``, every flagged
    candidate not already drawn is added in stratum ``flagged``; flagged rows are
    never counted in the random-sample estimates. Each stratum gets its own dual
    subset of ``ceil(fraction x n)`` rows.
    """
    pilot = set(pilot_items)
    plan_hash = audit_plan_hash(plan)
    pools: dict[str, list[Candidate]] = defaultdict(list)
    for c in candidates:
        # A quarantined variant is never part of a random or census estimate.
        if c.operator_id != "ORIGINAL" and c.accepted and "quarantined" not in c.flags:
            pools[c.operator_id].append(c)
    strata: list[tuple[str, str, list[Candidate]]] = []
    for planned_id, size in sorted(plan.accepted_per_operator.items()):
        operator_id = str(planned_id)
        pool = pools.get(operator_id, [])
        if size == "all":
            strata.append((operator_id, "census", sorted(pool, key=lambda c: c.variant_id)))
            continue
        if plan.prefer_non_pilot:
            outside = [c for c in pool if c.item_id not in pilot]
            inside = [c for c in pool if c.item_id in pilot]
            chosen = select_stratum(outside, size, seed)
            chosen += select_stratum(inside, size - len(chosen), seed)
        else:
            chosen = select_stratum(pool, size, seed)
        strata.append((operator_id, "preliminary_random", chosen))
    if plan.include_flagged:
        taken = {c.variant_id for _, _, members in strata for c in members}
        flagged: dict[str, list[Candidate]] = defaultdict(list)
        for c in candidates:
            if c.operator_id != "ORIGINAL" and c.flags and c.variant_id not in taken:
                flagged[c.operator_id].append(c)
        for flagged_id, flagged_members in sorted(flagged.items()):
            strata.append(
                (flagged_id, "flagged", sorted(flagged_members, key=lambda c: c.variant_id))
            )
    rows: list[AuditRow] = []
    for stratum_operator, stratum, stratum_members in strata:
        dual = _dual_ids(stratum_members, plan.dual_annotation_fraction, seed)
        for c in stratum_members:
            rows.append(
                AuditRow(
                    audit_id=stable_id("aud", AUDIT_SCHEME, plan_hash, c.variant_id),
                    variant_id=c.variant_id,
                    item_id=c.item_id,
                    leakage_group_id=c.leakage_group_id,
                    operator_id=stratum_operator,
                    track=c.track,
                    stratum=stratum,
                    sheet="secondary" if c.track == "secondary_meaning_altering" else "primary",
                    dual=c.variant_id in dual,
                    in_pilot=c.item_id in pilot,
                    order_key=_order(seed, "sheet", c.variant_id),
                    flags=c.flags,
                )
            )
    ids = [r.audit_id for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("audit ID collision")
    return sorted(rows, key=lambda r: (r.sheet, r.order_key))


def required_successes(n: int, lower_bound: float) -> int | None:
    """Smallest k whose Wilson 95% lower bound for k/n reaches ``lower_bound`` (None if none)."""
    for k in range(n + 1):
        if wilson_interval(k, n)[0] >= lower_bound:
            return k
    return None


# --- sheets -------------------------------------------------------------------------


def _cell(value: str) -> str:
    """Neutralise spreadsheet formulas; reversed on import."""
    return "'" + value if value.startswith(_FORMULA_START) else value


def _uncell(value: str) -> str:
    return value[1:] if value.startswith("'") and value[1:].startswith(_FORMULA_START) else value


def csv_bytes(columns: Sequence[str], rows: Iterable[Mapping[str, str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(columns), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({c: _cell(str(row.get(c, ""))) for c in columns})
    return buffer.getvalue().encode("utf-8-sig")


def review_rows(
    rows: Sequence[AuditRow], texts: Mapping[str, tuple[str, str]]
) -> list[dict[str, str]]:
    """Blind review rows: no stratum, check results or findings; decisions left empty."""
    out = []
    for r in rows:
        original, transformed = texts[r.variant_id]
        out.append(
            {
                "audit_id": r.audit_id,
                "variant_id": r.variant_id,
                "original_question": original,
                "transformed_question": transformed,
                "intended_transformation": INTENDED[r.operator_id],
            }
        )
    return out


def text_fingerprint(original: str, transformed: str) -> str:
    return sha256_hex(f"{original}\x1f{transformed}".encode())


# --- import -------------------------------------------------------------------------


@dataclass(frozen=True)
class ImportedDecision:
    audit_id: str
    variant_id: str
    reviewer_id: str
    role: str  # review | adjudication | leakage
    decisions: dict[str, str]
    notes: str

    def as_dict(self) -> dict[str, object]:
        return dict(self.__dict__)


def check_reviewer(reviewer_id: str) -> None:
    if not REVIEWER_PATTERN.match(reviewer_id):
        raise ConfigError(
            "reviewer ID must be a pseudonymous code such as R1 (letters then digits)"
        )
    if reviewer_id.startswith(RESERVED_REVIEWER_PREFIXES):
        raise ConfigError("reviewer ID uses a prefix reserved for automated sources")


def parse_sheet(
    data: bytes,
    expected: Mapping[str, AuditRow],
    texts: Mapping[str, tuple[str, str]],
    reviewer_id: str,
    role: str,
) -> tuple[list[ImportedDecision], int]:
    """Validate a completed sheet; return its decisions and the number of blank rows.

    Raises :class:`AuditImportError` on any problem, so a sheet is imported whole or
    not at all. Error messages name rows and columns, never cell contents.
    """
    check_reviewer(reviewer_id)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise AuditImportError("the sheet is not UTF-8 text") from None
    reader = csv.DictReader(io.StringIO(text, newline=""))
    header = tuple(reader.fieldnames or ())
    leakage = role == "leakage"
    columns, allowed = (
        (LEAKAGE_COLUMNS, LEAKAGE_DECISIONS) if leakage else (REVIEW_COLUMNS, DECISION_VALUES)
    )
    if header != columns:
        raise AuditImportError("the header does not match the exported sheet's columns")
    seen: set[str] = set()
    decisions: list[ImportedDecision] = []
    blank = 0
    for number, raw in enumerate(reader, start=2):
        row = {k: _uncell((v or "").strip()) for k, v in raw.items() if k is not None}
        if None in raw:
            raise AuditImportError(f"row {number}: more cells than columns")
        audit_id = row["audit_id"]
        if audit_id not in expected:
            raise AuditImportError(f"row {number}: unknown audit_id")
        if audit_id in seen:
            raise AuditImportError(f"row {number}: duplicate audit_id")
        seen.add(audit_id)
        sample = expected[audit_id]
        if row["variant_id"] != sample.variant_id:
            raise AuditImportError(f"row {number}: variant_id does not match the audit_id")
        original, transformed = texts[sample.variant_id]
        if text_fingerprint(
            row["original_question"], row["transformed_question"]
        ) != text_fingerprint(original, transformed):
            raise AuditImportError(f"row {number}: question text was edited")
        values = {k: row[k] for k in allowed}
        if not any(values.values()):
            blank += 1
            continue
        for column, options in allowed.items():
            if values[column] not in options:
                raise AuditImportError(f"row {number}: {column} must be one of {sorted(options)}")
        uncertain = any(v == "uncertain" for v in values.values())
        if uncertain and values["review_status"] != "needs_adjudication":
            raise AuditImportError(
                f"row {number}: an uncertain decision needs review_status needs_adjudication"
            )
        notes = row["adjudicator_notes" if leakage else "reviewer_notes"]
        decisions.append(
            ImportedDecision(audit_id, sample.variant_id, reviewer_id, role, values, notes)
        )
    if not decisions:
        raise AuditImportError("the sheet contains no completed rows")
    return decisions, blank


# --- resolution and agreement -------------------------------------------------------

PRIMARY_FIELDS = ("semantic_equivalence", "expected_answer_preserved", "manipulation_success")


def _accepts(d: Mapping[str, str]) -> bool | None:
    """Whether a review supports the variant (None when undecided)."""
    if d["review_status"] == "needs_adjudication" or any(
        d[f] == "uncertain" for f in PRIMARY_FIELDS
    ):
        return None
    return (
        d["semantic_equivalence"] == "equivalent"
        and d["expected_answer_preserved"] == "yes"
        and d["manipulation_success"] == "yes"
        and d["unexpected_semantic_changes"] in ("none", "minor")
    )


def _accepts_secondary(d: Mapping[str, str]) -> bool | None:
    if d["review_status"] == "needs_adjudication" or d["manipulation_success"] == "uncertain":
        return None
    return d["manipulation_success"] == "yes" and d["unexpected_semantic_changes"] in (
        "none",
        "minor",
    )


def resolve(row: AuditRow, decisions: Sequence[ImportedDecision]) -> dict[str, Any]:
    """Final human outcome of one audit row from its imported decisions."""
    reviews = [d for d in decisions if d.role == "review"]
    adjudications = [d for d in decisions if d.role == "adjudication"]
    judge = _accepts_secondary if row.sheet == "secondary" else _accepts
    if adjudications:
        verdict = judge(adjudications[-1].decisions)
        basis = "adjudication"
    elif not reviews:
        return {"status": "not_annotated", "accepted": None, "sources": []}
    elif row.dual and len({d.reviewer_id for d in reviews}) < 2:
        return {
            "status": "awaiting_second_review",
            "accepted": None,
            "sources": [d.reviewer_id for d in reviews],
        }
    else:
        verdicts = {judge(d.decisions) for d in reviews}
        verdict = verdicts.pop() if len(verdicts) == 1 else None
        basis = "agreement" if len(reviews) > 1 else "single_review"
    if verdict is None:
        return {
            "status": "needs_adjudication",
            "accepted": None,
            "sources": [d.reviewer_id for d in decisions],
        }
    return {
        "status": f"resolved_{basis}",
        "accepted": verdict,
        "sources": [d.reviewer_id for d in decisions],
    }


def agreement(pairs: Sequence[tuple[str, str]]) -> dict[str, Any]:
    if not pairs:
        return {"n": 0, "raw_agreement": None, "cohen_kappa": None}
    first, second = [a for a, _ in pairs], [b for _, b in pairs]
    raw = sum(1 for a, b in pairs if a == b) / len(pairs)
    return {
        "n": len(pairs),
        "raw_agreement": round(raw, 4),
        "cohen_kappa": cohen_kappa(first, second),
    }


def proportion(successes: Sequence[bool], clusters: Sequence[str], seed: int) -> dict[str, Any]:
    n = len(successes)
    if n == 0:
        return {"n": 0}
    k = sum(successes)
    wilson = wilson_interval(k, n)
    boot = cluster_bootstrap_mean([float(s) for s in successes], clusters, seed)
    return {
        "n": n,
        "successes": k,
        "estimate": round(k / n, 4),
        "wilson_95": [round(wilson[0], 4), round(wilson[1], 4)],
        "cluster_bootstrap_95": [round(boot[0], 4), round(boot[1], 4)] if boot else None,
        "clusters": len(set(clusters)),
    }
