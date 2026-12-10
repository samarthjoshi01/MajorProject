"""Phase 2 closure: analysis roles, quarantine, the preliminary audit plan and reports.

Candidates and projects here are SYNTHETIC; no decision in this file is, or may
be presented as, a human annotation.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from conftest import PROJECT_ROOT, SyntheticProject
from cqdp.audit.core import (
    AuditPlan,
    AuditRow,
    Candidate,
    PreliminaryAuditPlan,
    draw_preliminary_sample,
    load_audit_plan,
)
from cqdp.cli import main
from cqdp.config import ConfigError
from cqdp.interventions.governance import Governance, governance_hash, load_governance
from phase2_support import make_phase2_project, phase2_args

CONFIGS = PROJECT_ROOT / "configs" / "interventions"
_LOADED = load_audit_plan(CONFIGS / "audit_preliminary_v1.yaml")
assert isinstance(_LOADED, PreliminaryAuditPlan)
PRELIMINARY: PreliminaryAuditPlan = _LOADED


# --- governance ----------------------------------------------------------------------


def test_governance_config_classifies_operators_as_decided() -> None:
    g = load_governance(CONFIGS / "governance_v1.yaml")
    assert g.roles == {
        "ORIGINAL": "control",
        "MP01": "primary_candidate",
        "MP02": "primary_candidate",
        "MP03": "exploratory",
        "MP04": "exploratory",
        "MA01": "exploratory_robustness",
        "MA02": "exploratory_robustness",
    }
    assert g.quarantined == {"var_6778c3becb4c70cd"}
    assert len(governance_hash(g)) == 64


@pytest.mark.parametrize(
    ("operator_id", "role"),
    [("MP03", "control"), ("MA01", "primary_candidate"), ("ORIGINAL", "exploratory")],
)
def test_roles_must_fit_the_operator_track(operator_id: str, role: str) -> None:
    with pytest.raises(ValueError, match="cannot have the role"):
        Governance.model_validate({"schema_version": 1, "roles": {operator_id: role}})


def test_a_variant_is_quarantined_once() -> None:
    entry = {
        "variant_id": "var_0000000000000001",
        "operator_id": "MP02",
        "reason": "suspected_answer_injection",
        "basis": "synthetic duplicate entry",
        "since": "2026-12-10",
    }
    with pytest.raises(ValueError, match="quarantined once"):
        Governance.model_validate(
            {"schema_version": 1, "roles": {"MP02": "primary_candidate"}, "quarantine": [entry] * 2}
        )


# --- preliminary plan ----------------------------------------------------------------


def test_plan_files_load_as_their_kind() -> None:
    assert isinstance(PRELIMINARY, PreliminaryAuditPlan)
    assert PRELIMINARY.confirmatory is False
    assert PRELIMINARY.accepted_per_operator == {
        "MP01": 20,
        "MP02": 20,
        "MP03": "all",
        "MP04": "all",
    }
    assert isinstance(load_audit_plan(CONFIGS / "audit_v1.yaml"), AuditPlan)


def test_a_preliminary_plan_cannot_claim_to_be_confirmatory(tmp_path: Path) -> None:
    text = (CONFIGS / "audit_preliminary_v1.yaml").read_text(encoding="utf-8")
    bad = tmp_path / "plan.yaml"
    bad.write_text(text.replace("confirmatory: false", "confirmatory: true"), encoding="utf-8")
    with pytest.raises(ConfigError):
        load_audit_plan(bad)


def _cand(i: int, op: str, *, accepted: bool = True, flags: tuple[str, ...] = ()) -> Candidate:
    return Candidate(
        f"var_{i:016x}",
        f"item_{i:016x}",
        f"grp_{i:016x}",
        op,
        "primary_meaning_preserving",
        accepted,
        flags,
    )


def _pool() -> tuple[list[Candidate], set[str]]:
    candidates = [_cand(i, "MP01") for i in range(60)]  # 0-19 are pilot items
    candidates += [_cand(i, "MP02") for i in range(100, 125)]  # 100-119 are pilot items
    candidates += [_cand(i, "MP03") for i in range(200, 207)]
    candidates += [_cand(i, "MP04") for i in range(300, 309)]
    candidates.append(_cand(309, "MP04", flags=("quarantined", "suspected_injection")))
    candidates.append(_cand(60, "MP01", accepted=False, flags=("automated_checks_failed",)))
    pilot = {f"item_{i:016x}" for i in (*range(20), *range(100, 120))}
    return candidates, pilot


def test_preliminary_sample_prefers_non_pilot_items_and_adds_flagged_cases() -> None:
    candidates, pilot = _pool()
    rows = draw_preliminary_sample(candidates, PRELIMINARY, 11, pilot)
    assert rows == draw_preliminary_sample(candidates, PRELIMINARY, 11, pilot)
    by = {
        (r.operator_id, r.stratum): [
            x for x in rows if (x.operator_id, x.stratum) == (r.operator_id, r.stratum)
        ]
        for r in rows
    }
    mp01 = by[("MP01", "preliminary_random")]
    assert len(mp01) == 20
    assert not any(r.in_pilot for r in mp01)
    mp02 = by[("MP02", "preliminary_random")]
    assert len(mp02) == 20
    assert sum(not r.in_pilot for r in mp02) == 5
    assert len(by[("MP03", "census")]) == 7
    census4 = by[("MP04", "census")]
    assert len(census4) == 9  # the quarantined candidate is never in an estimate
    flagged = {r.variant_id: r.flags for r in rows if r.stratum == "flagged"}
    assert flagged == {
        f"var_{309:016x}": ("quarantined", "suspected_injection"),
        f"var_{60:016x}": ("automated_checks_failed",),
    }
    for members in by.values():
        assert sum(r.dual for r in members) == math.ceil(0.2 * len(members))


def test_rows_without_flags_keep_the_original_serialised_form() -> None:
    row = AuditRow(
        "aud_1", "var_1", "item_1", "grp_1", "MP01", "t", "s", "primary", False, False, "k"
    )
    assert "flags" not in row.as_dict()
    flagged = AuditRow(
        "aud_1", "var_1", "item_1", "grp_1", "MP01", "t", "s", "primary", False, False, "k", ("x",)
    )
    assert flagged.as_dict()["flags"] == ["x"]


# --- stages on a SYNTHETIC project ---------------------------------------------------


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


def _report(project: SyntheticProject, name: str) -> dict[str, object]:
    path = next(p for p in (project.data_root / "manifests").rglob(f"{name}/phase2_report.json"))
    return json.loads(path.read_bytes())  # type: ignore[no-any-return]


def test_roles_change_reports_but_never_generation(
    project: SyntheticProject, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    assert main(phase2_args("interventions", "report", "--sample", "train")) == 0
    first = capsys.readouterr().out.split()[-1].rsplit("/", 1)[-1]
    report = _report(project, first)
    assert report["governance"]["roles"]["MP03"] == "exploratory"  # type: ignore[index]
    assert report["embeddings"] == {"status": "not_run", "artifacts": []}
    governance = project.root / "configs" / "interventions" / "governance_v1.yaml"
    governance.write_text(
        governance.read_text(encoding="utf-8").replace(
            "MP01: primary_candidate", "MP01: exploratory"
        ),
        encoding="utf-8",
    )
    assert main(phase2_args("interventions", "generate", "--sample", "train")) == 0
    assert "unchanged:" in capsys.readouterr().out
    assert main(phase2_args("interventions", "report", "--sample", "train")) == 0
    second = capsys.readouterr().out.split()[-1].rsplit("/", 1)[-1]
    assert second != first
    assert _report(project, second)["governance"]["roles"]["MP01"] == "exploratory"  # type: ignore[index]


def test_preliminary_export_is_marked_non_confirmatory(project: SyntheticProject) -> None:
    assert main(phase2_args("audit", "export")) == 0
    assert (
        main(phase2_args("audit", "export", "--audit-config", str(CONFIGS / "audit_v1.yaml"))) == 0
    )
    manifests = [
        json.loads((p / "manifest.json").read_bytes())
        for p in (project.data_root / "audits").glob("*/*/aus_*")
    ]
    assert len(manifests) == 2
    preliminary = [m for m in manifests if m["deterministic"].get("confirmatory") is False]
    assert len(preliminary) == 1
    assert "governance_hash" in preliminary[0]["deterministic"]
    full = next(m for m in manifests if m is not preliminary[0])
    assert "confirmatory" not in full["deterministic"]
    assert main(phase2_args("audit", "report")) == 0
    report = json.loads(
        next(
            (project.data_root / "audits").glob("*/*/aus_*/reports/*/audit_report.json")
        ).read_bytes()
    )
    assert report["confirmatory"] is False
    assert report["plan_kind"] == "preliminary_reduced"
