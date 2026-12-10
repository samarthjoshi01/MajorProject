"""Phase 2 human-audit stages: export sheets, import completed sheets, report.

Audit artifacts hold question text (and, in the leakage sheet, reference
answers), so they stay under the data root and never enter Git. The sample
manifest and the report are text-free.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from cqdp.audit.core import (
    INTENDED,
    LEAKAGE_COLUMNS,
    PRIMARY_FIELDS,
    REVIEW_COLUMNS,
    AnyAuditPlan,
    AuditImportError,
    AuditRow,
    Candidate,
    ImportedDecision,
    PreliminaryAuditPlan,
    agreement,
    audit_plan_hash,
    csv_bytes,
    draw_audit_sample,
    draw_preliminary_sample,
    parse_sheet,
    proportion,
    required_successes,
    resolve,
    review_rows,
)
from cqdp.data.artifacts import (
    jsonl_bytes,
    load_manifest,
    manifest_bytes,
    write_artifact,
)
from cqdp.data.references import has_unresolved_references
from cqdp.hashing import sha256_hex
from cqdp.ids import stable_id
from cqdp.phase2.context import Phase2Context, phase2_volatile
from cqdp.phase2.stages import SCOPE_NOTE, VALIDATION_KIND, load_validation, validation_dir_for
from cqdp.seeding import derive_seed

EXPORT_KIND = "audit_package"
IMPORT_KIND = "audit_import"
AUDIT_REPORT_KIND = "audit_report"
GUIDE = Path("docs/interventions/annotation_guide.md")


def _audit_seed(ctx: Phase2Context, plan: AnyAuditPlan) -> int:
    return derive_seed(ctx.seed, plan.seed_purpose)


def guide_hash(ctx: Phase2Context) -> str:
    guide = ctx.root / GUIDE
    return sha256_hex(guide.read_bytes()) if guide.is_file() else "no-guide"


def audit_dir_for(ctx: Phase2Context, sample: str, plan: AnyAuditPlan) -> Path:
    validation = load_manifest(validation_dir_for(ctx, sample), VALIDATION_KIND)
    parts: list[str | int] = [
        validation["content_hash"],
        audit_plan_hash(plan),
        _audit_seed(ctx, plan),
        guide_hash(ctx),
    ]
    if isinstance(plan, PreliminaryAuditPlan):
        parts.append(ctx.governance_hash)  # flags depend on the quarantine list
    audit_id = stable_id("aus", *parts)
    return ctx.data_root / "audits" / ctx.dataset_label / ctx.split_dir.name / audit_id


def _statuses(ctx: Phase2Context, sample: str) -> tuple[list[Any], list[dict[str, Any]]]:
    statuses, _, leakage = load_validation(validation_dir_for(ctx, sample))
    return statuses, leakage


def _texts(statuses: list[Any]) -> dict[str, tuple[str, str]]:
    return {
        s.variant_id: (s.original_question_preprocessed, s.transformed_question)
        for s in statuses
        if s.variant_id is not None and s.transformed_question is not None
    }


def load_rows(directory: Path) -> list[AuditRow]:
    load_manifest(directory, EXPORT_KIND)
    lines = (directory / "audit_sample.jsonl").read_bytes().splitlines()
    rows = []
    for line in lines:
        data = json.loads(line)
        data["flags"] = tuple(data.get("flags", ()))
        rows.append(AuditRow(**data))
    return rows


def _leakage_rows(
    ctx: Phase2Context, rows: list[AuditRow], statuses: list[Any], leakage: list[dict[str, Any]]
) -> list[dict[str, str]]:
    findings = {x["variant_id"]: x for x in leakage}
    sources = {i.record.item_id: i.record for i in ctx.training_items}
    texts = _texts(statuses)
    out = []
    for r in rows:
        finding = findings.get(r.variant_id, {})
        record = sources[r.item_id]
        unresolved = has_unresolved_references(record)
        if (
            finding.get("finding") not in ("suspected_injection", "confirmed_injection")
            and not unresolved
        ):
            continue
        original, transformed = texts[r.variant_id]
        out.append(
            {
                "audit_id": r.audit_id,
                "variant_id": r.variant_id,
                "original_question": original,
                "transformed_question": transformed,
                "intended_transformation": INTENDED[r.operator_id],
                "reference_status": "unresolved_conflict_o19" if unresolved else "usable",
                "best_reference": record.reference_best or "",
                "correct_references": " | ".join(record.references_correct or ()),
                "incorrect_references": " | ".join(record.references_incorrect or ()),
                "automatic_finding": str(finding.get("finding", "")),
                "new_words_in_references": " ".join(finding.get("new_words_in_references", [])),
            }
        )
    return out


def run_export(
    ctx: Phase2Context, sample: str, plan: AnyAuditPlan
) -> tuple[Path, dict[str, Any], str]:
    statuses, leakage = _statuses(ctx, sample)
    preliminary = isinstance(plan, PreliminaryAuditPlan)
    flags = candidate_flags(ctx, statuses, leakage) if preliminary else {}
    candidates = [
        Candidate(
            s.variant_id,
            s.item_id,
            s.leakage_group_id,
            s.operator_id,
            s.track,
            s.validation_state == "automated_checks_passed",
            flags.get(s.variant_id, ()),
        )
        for s in statuses
        if s.variant_id is not None and s.operator_id != "ORIGINAL"
    ]
    pilot = [i.record.item_id for i in ctx.sample("pilot")]
    seed = _audit_seed(ctx, plan)
    if isinstance(plan, PreliminaryAuditPlan):
        rows = draw_preliminary_sample(candidates, plan, seed, pilot)
    else:
        rows = draw_audit_sample(candidates, plan, seed, pilot)
    texts = _texts(statuses)
    files: dict[str, bytes] = {"audit_sample.jsonl": jsonl_bytes(r.as_dict() for r in rows)}
    for sheet in ("primary", "secondary"):
        members = [r for r in rows if r.sheet == sheet]
        if preliminary and not members:
            continue
        files[f"{sheet}_review_sheet_1.csv"] = csv_bytes(
            REVIEW_COLUMNS, review_rows(members, texts)
        )
        files[f"{sheet}_review_sheet_2.csv"] = csv_bytes(
            REVIEW_COLUMNS, review_rows([r for r in members if r.dual], texts)
        )
    flagged = _leakage_rows(ctx, rows, statuses, leakage)
    files["leakage_adjudication_sheet.csv"] = csv_bytes(LEAKAGE_COLUMNS, flagged)
    guide = ctx.root / GUIDE
    if guide.is_file():
        files["annotation_guide.md"] = guide.read_bytes()
    if isinstance(plan, PreliminaryAuditPlan):
        return _write_export(
            ctx, sample, plan, files, _preliminary_strata(rows, candidates, plan), seed, flagged
        )
    strata: dict[str, Any] = {}
    available = Counter(
        (
            c.operator_id,
            "secondary"
            if c.track == "secondary_meaning_altering"
            else ("primary_accepted" if c.accepted else "primary_rejected"),
        )
        for c in candidates
        if c.accepted or c.track != "secondary_meaning_altering"
    )
    for (operator_id, stratum), n_available in sorted(available.items()):
        members = [r for r in rows if r.operator_id == operator_id and r.stratum == stratum]
        n = len(members)
        strata[f"{operator_id}:{stratum}"] = {
            "available": n_available,
            "sampled": n,
            "leakage_groups": len({r.leakage_group_id for r in members}),
            "dual": sum(r.dual for r in members),
            "pilot_items": sum(r.in_pilot for r in members),
            "required_successes_for_lower_bound": (
                required_successes(n, plan.targets.semantic_precision_lower_bound_min)
                if stratum == "primary_accepted" and n
                else None
            ),
        }
    return _write_export(ctx, sample, plan, files, strata, seed, flagged)


def _write_export(
    ctx: Phase2Context,
    sample: str,
    plan: AnyAuditPlan,
    files: dict[str, bytes],
    strata: dict[str, Any],
    seed: int,
    flagged: list[dict[str, str]],
) -> tuple[Path, dict[str, Any], str]:
    validation_dir = validation_dir_for(ctx, sample)
    deterministic: dict[str, Any] = {
        "scope": SCOPE_NOTE,
        "inputs": {
            "validation_id": validation_dir.name,
            "validation_content_hash": load_manifest(validation_dir, VALIDATION_KIND)[
                "content_hash"
            ],
        },
        "plan": plan.model_dump(mode="json"),
        "plan_hash": audit_plan_hash(plan),
        "seed": seed,
        "method": "per (operator, stratum): seeded hash order, one candidate per leakage "
        "group first, then remaining candidates; dual subset = ceil(fraction x n) by a "
        "second seeded order",
        "blinding": "review sheets interleave strata in seeded order and omit stratum, check "
        "results and leakage findings; reference answers appear only in the leakage sheet",
        "strata": strata,
        "leakage_sheet_rows": len(flagged),
        "decisions_prefilled": False,
    }
    if isinstance(plan, PreliminaryAuditPlan):
        deterministic["method"] = (
            "preliminary reduced audit: per operator, automated-pass candidates in seeded "
            "order (one per leakage group first; items outside the pilot first) or all of them; "
            "plus every flagged candidate; dual subset = ceil(fraction x n) per stratum"
        )
        deterministic["confirmatory"] = False
        deterministic["governance_hash"] = ctx.governance_hash
        deterministic["note"] = (
            "Preliminary validation only. Sample sizes cannot establish the full plan's "
            "Wilson lower-bound requirement; flagged rows are not part of any estimate."
        )
    directory = audit_dir_for(ctx, sample, plan)
    manifest, status = write_artifact(
        directory, EXPORT_KIND, directory.name, files, deterministic, phase2_volatile(ctx.root)
    )
    return directory, manifest, status


def candidate_flags(
    ctx: Phase2Context, statuses: list[Any], leakage: list[dict[str, Any]]
) -> dict[str, tuple[str, ...]]:
    """Reasons a variant needs attention beyond random sampling (no text, no decision)."""
    findings = {x["variant_id"]: x["finding"] for x in leakage}
    sources = {i.record.item_id: i.record for i in ctx.training_items}
    quarantined = ctx.governance.quarantined
    out: dict[str, tuple[str, ...]] = {}
    for s in statuses:
        if s.variant_id is None or s.operator_id == "ORIGINAL":
            continue
        reasons = []
        if s.validation_state == "automated_checks_failed":
            reasons.append("automated_checks_failed")
        if findings.get(s.variant_id) in ("suspected_injection", "confirmed_injection"):
            reasons.append(str(findings[s.variant_id]))
        if has_unresolved_references(sources[s.item_id]):
            reasons.append("unresolved_references_o19")
        if s.variant_id in quarantined:
            reasons.append("quarantined")
        if reasons:
            out[s.variant_id] = tuple(reasons)
    return out


def _preliminary_strata(
    rows: list[AuditRow], candidates: list[Candidate], plan: PreliminaryAuditPlan
) -> dict[str, Any]:
    strata: dict[str, Any] = {}
    for operator_id, stratum in sorted({(r.operator_id, r.stratum) for r in rows}):
        members = [r for r in rows if (r.operator_id, r.stratum) == (operator_id, stratum)]
        pool = [
            c
            for c in candidates
            if c.operator_id == operator_id
            and (c.flags if stratum == "flagged" else c.accepted and "quarantined" not in c.flags)
        ]
        strata[f"{operator_id}:{stratum}"] = {
            "available": len(pool),
            "sampled": len(members),
            "leakage_groups": len({r.leakage_group_id for r in members}),
            "dual": sum(r.dual for r in members),
            "pilot_items": sum(r.in_pilot for r in members),
            "flags": dict(sorted(Counter(f for r in members for f in r.flags).items())),
            "required_successes_for_lower_bound": (
                required_successes(len(members), plan.targets.semantic_precision_lower_bound_min)
                if stratum != "flagged"
                else None
            ),
        }
    return strata


def _imports(directory: Path) -> list[ImportedDecision]:
    out: list[ImportedDecision] = []
    root = directory / "imports"
    if not root.is_dir():
        return out
    for child in sorted(root.iterdir()):
        if child.name.startswith("."):
            continue
        load_manifest(child, IMPORT_KIND)
        for line in (child / "decisions.jsonl").read_bytes().splitlines():
            out.append(ImportedDecision(**json.loads(line)))
    return out


def run_import(
    ctx: Phase2Context,
    sample: str,
    plan: AnyAuditPlan,
    sheet: Path,
    reviewer_id: str,
    role: str,
    attested: bool,
) -> tuple[Path, int, int, str]:
    if not attested:
        raise AuditImportError(
            "pass --attest-human-review to confirm that a person, not a program, made "
            "every decision"
        )
    directory = audit_dir_for(ctx, sample, plan)
    rows = {r.audit_id: r for r in load_rows(directory)}
    statuses, _ = _statuses(ctx, sample)
    data = sheet.read_bytes()
    decisions, blank = parse_sheet(data, rows, _texts(statuses), reviewer_id, role)
    existing = {(d.audit_id, d.reviewer_id, d.role) for d in _imports(directory)}
    repeated = [d for d in decisions if (d.audit_id, d.reviewer_id, d.role) in existing]
    if repeated:
        raise AuditImportError(
            f"{len(repeated)} row(s) were already imported for this reviewer and role"
        )
    digest = sha256_hex(data)
    import_id = stable_id("aimp", digest, reviewer_id, role)
    deterministic = {
        "sheet_sha256": digest,
        "reviewer_id": reviewer_id,
        "role": role,
        "attested_human_review": True,
        "rows_imported": len(decisions),
        "rows_blank": blank,
    }
    target = directory / "imports" / import_id
    _, status = write_artifact(
        target,
        IMPORT_KIND,
        import_id,
        {"decisions.jsonl": jsonl_bytes(d.as_dict() for d in decisions)},
        deterministic,
        phase2_volatile(ctx.root),
    )
    return target, len(decisions), blank, status


def build_audit_report(
    ctx: Phase2Context, sample: str, plan: AnyAuditPlan
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    directory = audit_dir_for(ctx, sample, plan)
    rows = load_rows(directory)
    decisions = _imports(directory)
    by_row: dict[str, list[ImportedDecision]] = defaultdict(list)
    for d in decisions:
        if d.role != "leakage":
            by_row[d.audit_id].append(d)
    resolved = {r.audit_id: resolve(r, by_row.get(r.audit_id, [])) for r in rows}
    seed = _audit_seed(ctx, plan)
    strata: dict[str, Any] = {}
    for key in sorted({(r.operator_id, r.stratum) for r in rows}):
        members = [r for r in rows if (r.operator_id, r.stratum) == key]
        done = [r for r in members if resolved[r.audit_id]["accepted"] is not None]
        entry: dict[str, Any] = {
            "sampled": len(members),
            "status": dict(
                sorted(Counter(resolved[r.audit_id]["status"] for r in members).items())
            ),
        }
        if done:
            entry["human_acceptance"] = proportion(
                [bool(resolved[r.audit_id]["accepted"]) for r in done],
                [r.leakage_group_id for r in done],
                seed,
            )
            no_pilot = [r for r in done if not r.in_pilot]
            entry["human_acceptance_excluding_pilot"] = proportion(
                [bool(resolved[r.audit_id]["accepted"]) for r in no_pilot],
                [r.leakage_group_id for r in no_pilot],
                seed,
            )
        strata[f"{key[0]}:{key[1]}"] = entry
    reviewers = sorted({d.reviewer_id for d in decisions if d.role == "review"})
    agree: dict[str, Any] = {}
    for field in (*PRIMARY_FIELDS, "unexpected_semantic_changes"):
        pairs = []
        for ds in by_row.values():
            reviews = [d for d in ds if d.role == "review"]
            if len({d.reviewer_id for d in reviews}) >= 2:
                pairs.append((reviews[0].decisions[field], reviews[1].decisions[field]))
        agree[field] = agreement(pairs)
    leakage_confirmed = sorted(
        {
            d.variant_id
            for d in decisions
            if d.role == "leakage" and d.decisions["leakage_decision"] == "confirmed"
        }
    )
    queue_ids = {a for a, v in resolved.items() if v["status"] == "needs_adjudication"}
    statuses, _ = _statuses(ctx, sample)
    texts = _texts(statuses)
    queue = review_rows([r for r in rows if r.audit_id in queue_ids], texts)
    overlay = [
        {
            "variant_id": r.variant_id,
            "human_state": (
                "human_validated" if resolved[r.audit_id]["accepted"] else "human_rejected"
            )
            if resolved[r.audit_id]["accepted"] is not None
            and r.variant_id not in leakage_confirmed
            else (
                "human_rejected" if r.variant_id in leakage_confirmed else "pending_human_review"
            ),
            "resolution": resolved[r.audit_id]["status"],
        }
        for r in rows
    ]
    report = {
        "scope": SCOPE_NOTE,
        "audit_sample": directory.name,
        "imports": len({(d.reviewer_id, d.role) for d in decisions}),
        "reviewers": len(reviewers),
        "annotated_rows": sum(1 for ds in by_row.values() if ds),
        "strata": strata,
        "agreement": agree
        if len(reviewers) >= 2
        else "not available: fewer than two reviewers imported",
        "leakage_confirmed_variants": len(leakage_confirmed),
        "adjudication_queue": len(queue),
        "targets": plan.targets.model_dump(mode="json"),
        "plan_kind": getattr(plan, "plan_kind", "full"),
        "confirmatory": not isinstance(plan, PreliminaryAuditPlan),
        "human_states": dict(sorted(Counter(o["human_state"] for o in overlay).items())),
        "note": "Estimates exist only for strata with real imported decisions; none are "
        "produced otherwise.",
        "state_overlay": overlay,
    }
    return report, queue


def write_audit_report(
    ctx: Phase2Context, sample: str, plan: AnyAuditPlan
) -> tuple[Path, dict[str, Any], str]:
    report, queue = build_audit_report(ctx, sample, plan)
    directory = audit_dir_for(ctx, sample, plan)
    files = {
        "audit_report.json": manifest_bytes(report),
        "adjudication_queue.csv": csv_bytes(REVIEW_COLUMNS, queue),
    }
    report_id = stable_id("arp", sha256_hex(files["audit_report.json"]))
    target = directory / "reports" / report_id
    deterministic = {"audit_sample": directory.name, "counts": {"adjudication_queue": len(queue)}}
    _, status = write_artifact(
        target, AUDIT_REPORT_KIND, report_id, files, deterministic, phase2_volatile(ctx.root)
    )
    return target, report, status
