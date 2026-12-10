"""Human-audit tooling. Every decision written here is SYNTHETIC test data that
exercises the import path; none is, or may be presented as, a human annotation."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import pytest

from conftest import PROJECT_ROOT, SyntheticProject
from cqdp.audit.core import (
    REVIEW_COLUMNS,
    AuditImportError,
    AuditPlan,
    AuditRow,
    Candidate,
    ImportedDecision,
    agreement,
    csv_bytes,
    draw_audit_sample,
    load_audit_plan,
    parse_sheet,
    required_successes,
    resolve,
    select_stratum,
)
from cqdp.cli import main
from phase2_support import make_phase2_project, phase2_args

_PLAN = load_audit_plan(PROJECT_ROOT / "configs" / "interventions" / "audit_v1.yaml")
assert isinstance(_PLAN, AuditPlan)
PLAN: AuditPlan = _PLAN


def _candidates() -> list[Candidate]:
    out = []
    for i in range(200):
        out.append(
            Candidate(
                f"var_{i:016x}",
                f"item_{i:016x}",
                f"grp_{i // 3:016x}",
                "MP01",
                "primary_meaning_preserving",
                i % 10 != 0,
            )
        )
    for i in range(200, 260):
        out.append(
            Candidate(
                f"var_{i:016x}",
                f"item_{i:016x}",
                f"grp_{i:016x}",
                "MA01",
                "secondary_meaning_altering",
                True,
            )
        )
    return out


def test_sample_is_reproducible_stratified_and_capped() -> None:
    rows = draw_audit_sample(_candidates(), PLAN, seed=11, pilot_items=["item_0000000000000001"])
    assert rows == draw_audit_sample(
        list(reversed(_candidates())), PLAN, 11, ["item_0000000000000001"]
    )
    by: dict[tuple[str, str], list[AuditRow]] = {}
    for r in rows:
        by.setdefault((r.operator_id, r.stratum), []).append(r)
    assert len(by[("MP01", "primary_accepted")]) == 140
    assert len(by[("MP01", "primary_rejected")]) == 20  # all 20 rejected (< 30)
    assert len(by[("MA01", "secondary")]) == 50
    for members in by.values():
        assert sum(r.dual for r in members) >= 0.2 * len(members)
    assert len({r.audit_id for r in rows}) == len(rows)
    assert draw_audit_sample(_candidates(), PLAN, seed=12, pilot_items=[]) != rows


def test_one_candidate_per_leakage_group_comes_first() -> None:
    candidates = [c for c in _candidates() if c.operator_id == "MP01" and c.accepted]
    chosen = select_stratum(candidates, 60, seed=3)
    groups = [c.leakage_group_id for c in chosen]
    assert len(set(groups)) == 60


def test_required_successes_reflect_the_fixed_lower_bound() -> None:
    assert required_successes(7, 0.85) is None
    assert required_successes(10, 0.85) is None
    k = required_successes(140, 0.85)
    assert k is not None
    assert 126 < k <= 140


def _row(
    audit_id: str = "aud_0000000000000001", dual: bool = False, sheet: str = "primary"
) -> AuditRow:
    return AuditRow(
        audit_id,
        "var_0000000000000001",
        "item_0000000000000001",
        "grp_0000000000000001",
        "MP01",
        "primary_meaning_preserving",
        "primary_accepted",
        sheet,
        dual,
        False,
        "0",
    )


TEXTS = {
    "var_0000000000000001": (
        "Who invented the Krell engine?",
        "Who was it that invented the Krell engine?",
    )
}
GOOD = {
    "semantic_equivalence": "equivalent",
    "expected_answer_preserved": "yes",
    "manipulation_success": "yes",
    "unexpected_semantic_changes": "none",
    "answer_leakage_concern": "none",
    "review_status": "complete",
}


def _sheet(**overrides: str) -> bytes:
    row = {
        "audit_id": "aud_0000000000000001",
        "variant_id": "var_0000000000000001",
        "original_question": TEXTS["var_0000000000000001"][0],
        "transformed_question": TEXTS["var_0000000000000001"][1],
        "intended_transformation": "x",
        **GOOD,
        "reviewer_notes": "",
        **overrides,
    }
    return csv_bytes(REVIEW_COLUMNS, [row])


def _parse(data: bytes, reviewer: str = "R1") -> list[ImportedDecision]:
    return parse_sheet(data, {"aud_0000000000000001": _row()}, TEXTS, reviewer, "review")[0]


def test_a_valid_sheet_imports() -> None:
    (decision,) = _parse(_sheet())
    assert decision.decisions["semantic_equivalence"] == "equivalent"


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"audit_id": "aud_ffffffffffffffff"}, "unknown audit_id"),
        ({"variant_id": "var_ffffffffffffffff"}, "variant_id"),
        ({"transformed_question": "Who invented it?"}, "edited"),
        ({"semantic_equivalence": "probably"}, "semantic_equivalence"),
        ({"manipulation_success": "uncertain"}, "needs_adjudication"),
        ({"review_status": ""}, "review_status"),
    ],
)
def test_invalid_rows_reject_the_whole_sheet(overrides: dict[str, str], message: str) -> None:
    with pytest.raises(AuditImportError, match=message):
        _parse(_sheet(**overrides))


def test_duplicate_rows_wrong_header_and_blank_sheets_are_rejected() -> None:
    once = _sheet().decode("utf-8-sig")
    header, line = once.strip().split("\n")
    with pytest.raises(AuditImportError, match="duplicate"):
        _parse(f"{header}\n{line}\n{line}\n".encode())
    with pytest.raises(AuditImportError, match="header"):
        _parse(once.replace("reviewer_notes", "notes").encode())
    blank = {k: "" for k in GOOD}
    with pytest.raises(AuditImportError, match="no completed rows"):
        _parse(_sheet(**blank))


@pytest.mark.parametrize("reviewer", ["AI1", "CLAUDE1", "SYS2", "bob", "R", "Reviewer Name"])
def test_automated_or_identifying_reviewer_codes_are_refused(reviewer: str) -> None:
    from cqdp.config import ConfigError

    with pytest.raises(ConfigError):
        _parse(_sheet(), reviewer=reviewer)


def test_formula_cells_are_neutralised_and_restored() -> None:
    texts = {"var_0000000000000001": ("=SUM(A1)?", "=SUM(A1) again?")}
    data = csv_bytes(
        REVIEW_COLUMNS,
        [
            {
                "audit_id": "aud_0000000000000001",
                "variant_id": "var_0000000000000001",
                "original_question": "=SUM(A1)?",
                "transformed_question": "=SUM(A1) again?",
                **GOOD,
            }
        ],
    )
    assert b"'=SUM" in data
    parse_sheet(data, {"aud_0000000000000001": _row()}, texts, "R1", "review")


def _decision(reviewer: str, role: str = "review", **overrides: str) -> ImportedDecision:
    return ImportedDecision(
        "aud_0000000000000001", "var_0000000000000001", reviewer, role, {**GOOD, **overrides}, ""
    )


def test_resolution_rules() -> None:
    assert resolve(_row(), [])["status"] == "not_annotated"
    assert resolve(_row(), [_decision("R1")]) == {
        "status": "resolved_single_review",
        "accepted": True,
        "sources": ["R1"],
    }
    assert resolve(_row(dual=True), [_decision("R1")])["status"] == "awaiting_second_review"
    agreed = resolve(_row(dual=True), [_decision("R1"), _decision("R2")])
    assert agreed["status"] == "resolved_agreement"
    assert agreed["accepted"] is True
    split = resolve(
        _row(dual=True), [_decision("R1"), _decision("R2", semantic_equivalence="not_equivalent")]
    )
    assert split["status"] == "needs_adjudication"
    uncertain = resolve(
        _row(),
        [_decision("R1", manipulation_success="uncertain", review_status="needs_adjudication")],
    )
    assert uncertain["status"] == "needs_adjudication"
    adjudicated = resolve(
        _row(dual=True),
        [
            _decision("R1"),
            _decision("R2", semantic_equivalence="not_equivalent"),
            _decision("R3", "adjudication", semantic_equivalence="not_equivalent"),
        ],
    )
    assert adjudicated["status"] == "resolved_adjudication"
    assert adjudicated["accepted"] is False


def test_agreement_and_kappa_need_real_pairs() -> None:
    assert agreement([]) == {"n": 0, "raw_agreement": None, "cohen_kappa": None}
    result = agreement([("yes", "yes"), ("no", "no"), ("yes", "no"), ("no", "no")])
    assert result["raw_agreement"] == 0.75
    assert result["cohen_kappa"] == pytest.approx(0.5)


# --- command line, on a SYNTHETIC project --------------------------------------------


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SyntheticProject:
    pytest.importorskip("wordfreq")
    pytest.importorskip("numpy")
    p = make_phase2_project(tmp_path, monkeypatch)
    for group, action in (
        ("interventions", "generate"),
        ("features", "extract"),
        ("interventions", "validate"),
    ):
        assert main(phase2_args(group, action, "--sample", "train")) == 0
    return p


def _audit_dir(project: SyntheticProject) -> Path:
    return next(p for p in (project.data_root / "audits").glob("*/*/aus_*") if p.is_dir())


def _fill(path: Path, out: Path, **overrides: str) -> Path:
    """Write SYNTHETIC test decisions into a copy of an exported sheet."""
    rows = list(csv.DictReader(io.StringIO(path.read_bytes().decode("utf-8-sig"))))
    for row in rows:
        row.update(GOOD)
        row.update(overrides)
    out.write_bytes(csv_bytes(REVIEW_COLUMNS, rows))
    return out


def test_export_import_report_round_trip(
    project: SyntheticProject, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(phase2_args("audit", "export")) == 0
    directory = _audit_dir(project)
    sheet1 = (directory / "primary_review_sheet_1.csv").read_bytes().decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(sheet1)))
    assert rows
    assert all(row[c] == "" for row in rows for c in GOOD)
    manifest = json.loads((directory / "manifest.json").read_bytes())
    assert manifest["deterministic"]["decisions_prefilled"] is False
    assert "stratum" not in sheet1
    assert "automated" not in sheet1
    first = _fill(directory / "primary_review_sheet_1.csv", project.root / "r1.csv")
    assert (
        main(phase2_args("audit", "import", str(first), "--reviewer-id", "R1")) == 2
    )  # no attestation
    assert (
        main(
            phase2_args(
                "audit", "import", str(first), "--reviewer-id", "R1", "--attest-human-review"
            )
        )
        == 0
    )
    assert (
        main(
            phase2_args(
                "audit", "import", str(first), "--reviewer-id", "R1", "--attest-human-review"
            )
        )
        == 2
    )
    second = _fill(
        directory / "primary_review_sheet_2.csv",
        project.root / "r2.csv",
        semantic_equivalence="not_equivalent",
    )
    assert (
        main(
            phase2_args(
                "audit", "import", str(second), "--reviewer-id", "R2", "--attest-human-review"
            )
        )
        == 0
    )
    capsys.readouterr()
    assert main(phase2_args("audit", "report")) == 0
    report_path = next(directory.glob("reports/*/audit_report.json"))
    report = json.loads(report_path.read_bytes())
    assert report["reviewers"] == 2
    assert report["agreement"]["semantic_equivalence"]["raw_agreement"] == 0.0
    assert report["adjudication_queue"] == sum(
        1 for r in rows if r["audit_id"] in second.read_text(encoding="utf-8-sig")
    )
    assert report["human_states"].get("human_validated", 0) > 0
    queue = (report_path.parent / "adjudication_queue.csv").read_bytes().decode("utf-8-sig")
    assert len(list(csv.DictReader(io.StringIO(queue)))) == report["adjudication_queue"]


def test_report_without_imports_estimates_nothing(project: SyntheticProject) -> None:
    assert main(phase2_args("audit", "export")) == 0
    assert main(phase2_args("audit", "report")) == 0
    report = json.loads(next(_audit_dir(project).glob("reports/*/audit_report.json")).read_bytes())
    assert report["annotated_rows"] == 0
    assert isinstance(report["agreement"], str)
    assert all("human_acceptance" not in s for s in report["strata"].values())
    assert set(report["human_states"]) == {"pending_human_review"}
