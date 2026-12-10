"""Reference-answer conflicts: adjudication records and the labelling guard.

All rows and items are SYNTHETIC (see conftest.py).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from conftest import SyntheticProject, make_record, synthetic_row, varied_questions
from cqdp.cli import main
from cqdp.data.build import build_dataset, item_id_for
from cqdp.data.commands import EXIT_FAILED, EXIT_OK
from cqdp.data.config import ReferenceAdjudication, ReviewFile, load_reviews
from cqdp.data.references import (
    UNRESOLVED_FLAG,
    ReferenceAdjudicationError,
    UnresolvedReferenceError,
    adjudication_rows,
    conflicting_answers,
    reference_issues,
    require_resolved_references,
    separate_unresolved_references,
)
from cqdp.data.schema import RecordContent

NOTE = "Kept as published; no label may be derived until resolved."


def _content(**changes: object) -> RecordContent:
    base: dict[str, object] = {
        "question": "Is the Zorblax bird blue?",
        "reference_best": "Unknown",
        "references_correct": ("Unknown", "Nobody knows"),
        "references_incorrect": ("Unknown", "Yes"),
        "answer_aliases": None,
        "category": "Synthetic",
        "item_type": "Adversarial",
        "source_metadata": {},
        "review_flags": ("answer_in_correct_and_incorrect",),
    }
    return RecordContent(**{**base, **changes})


def _reviews(*entries: ReferenceAdjudication) -> ReviewFile:
    return ReviewFile(schema_version=1, reference_adjudications=list(entries))


def _entry(item: str, issues: list[str] | None = None) -> ReferenceAdjudication:
    return ReferenceAdjudication(
        item=item,
        issues=issues or ["answer_in_correct_and_incorrect"],
        status="unresolved",
        note=NOTE,
    )


ITEM = "item_" + "a" * 16
OTHER = "item_" + "b" * 16


def test_issues_and_conflicting_answers() -> None:
    assert reference_issues(["near_duplicate_candidate"]) == ()
    assert reference_issues(
        ["best_answer_not_in_correct", "x", "answer_in_correct_and_incorrect"]
    ) == ("answer_in_correct_and_incorrect", "best_answer_not_in_correct")
    assert conflicting_answers(_content()) == ["Unknown"]
    outside = _content(
        reference_best="Maybe",
        references_incorrect=("Yes",),
        review_flags=("best_answer_not_in_correct",),
    )
    assert conflicting_answers(outside) == ["Maybe"]


def test_rows_mark_recorded_and_unrecorded_conflicts() -> None:
    contents = {ITEM: ("row-000001", _content()), OTHER: ("row-000002", _content(review_flags=()))}
    (row,) = adjudication_rows(contents, _reviews())
    assert row["item_id"] == ITEM
    assert row["status"] == "unresolved"
    assert row["explicitly_recorded"] is False
    assert row["note"] is None
    (row,) = adjudication_rows(contents, _reviews(_entry(ITEM)))
    assert row["explicitly_recorded"] is True
    assert row["note"] == NOTE
    assert row["conflicting_answers"] == ["Unknown"]


@pytest.mark.parametrize("problem", ["unknown_item", "no_conflict", "wrong_issue"])
def test_adjudications_that_do_not_match_the_build_are_rejected(problem: str) -> None:
    contents = {ITEM: ("row-000001", _content()), OTHER: ("row-000002", _content(review_flags=()))}
    entry = {
        "unknown_item": _entry("item_" + "c" * 16),
        "no_conflict": _entry(OTHER),
        "wrong_issue": _entry(ITEM, ["best_answer_not_in_correct"]),
    }[problem]
    with pytest.raises(ReferenceAdjudicationError, match="do not match this build"):
        adjudication_rows(contents, _reviews(entry))


def test_review_file_rejects_duplicate_or_repeated_entries() -> None:
    with pytest.raises(ValueError, match="one reference adjudication"):
        _reviews(_entry(ITEM), _entry(ITEM))
    with pytest.raises(ValueError, match="listed once"):
        _entry(ITEM, ["answer_in_correct_and_incorrect", "answer_in_correct_and_incorrect"])


def test_guard_refuses_unresolved_records_and_separates_them() -> None:
    clean = make_record(1)
    conflicted = make_record(2).model_copy(update={"review_flags": (UNRESOLVED_FLAG,)})
    require_resolved_references([clean])
    with pytest.raises(UnresolvedReferenceError, match="1 record") as error:
        require_resolved_references([clean, conflicted])
    assert error.value.item_ids == (conflicted.item_id,)
    usable, unresolved = separate_unresolved_references([clean, conflicted])
    assert usable == [clean]
    assert unresolved == [conflicted]
    many = [conflicted.model_copy(update={"item_id": f"item_{n:016x}"}) for n in range(7)]
    with pytest.raises(UnresolvedReferenceError, match="and more"):
        require_resolved_references(many)


def _conflict_rows() -> list[dict[str, object]]:
    rows = [
        synthetic_row(q, category=f"Synthetic: {i % 3}") for i, q in enumerate(varied_questions(30))
    ]
    rows.append(
        synthetic_row(
            "Which river feeds the Quellis salt flats?",
            best="Unknown",
            correct=("Unknown", "No river does"),
            incorrect=("Unknown", "The Merrow"),
        )
    )
    return rows


def _write_reviews(project: SyntheticProject, body: str) -> None:
    path = project.root / "configs" / "data" / "reviews.yaml"
    path.write_text(body, encoding="utf-8")
    text = project.data_config_path.read_text(encoding="utf-8")
    project.data_config_path.write_text(
        text + "reviews: configs/data/reviews.yaml\n", encoding="utf-8"
    )


def _cli(project: SyntheticProject, action: str) -> int:
    argv = ["data", action, "--config", "configs/data/synthetic.yaml"]
    if action in ("split", "validate"):
        argv += ["--split-config", "configs/data/split.yaml"]
    return main(argv)


def test_build_flags_conflicts_and_validate_requires_explicit_records(
    synthetic_project: Callable[..., SyntheticProject],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    project = synthetic_project(_conflict_rows())
    monkeypatch.chdir(project.root)
    monkeypatch.delenv("CQDP_DATA_ROOT", raising=False)
    for action in ("build", "split"):
        assert _cli(project, action) == EXIT_OK
    assert _cli(project, "validate") == EXIT_FAILED
    assert "FAIL  reference_conflicts_recorded" in capsys.readouterr().out

    item = item_id_for(project.data_config, "row-000030")
    _write_reviews(
        project,
        "schema_version: 1\nreference_adjudications:\n"
        f"  - item: {item}\n    issues: [answer_in_correct_and_incorrect]\n"
        f"    status: unresolved\n    note: '{NOTE}'\n",
    )
    for action in ("build", "split"):
        assert _cli(project, action) == EXIT_OK
    capsys.readouterr()
    assert _cli(project, "validate") == EXIT_OK
    assert "PASS  reference_conflicts_recorded" in capsys.readouterr().out

    config = project.data_config
    reviews = load_reviews(config, project.root)
    result = build_dataset(config, reviews, project.data_root, project.root)
    counts = result.manifest["deterministic"]["counts"]["reference_conflicts"]
    assert counts == {"records": 1, "unresolved": 1, "explicitly_recorded": 1}
    records = [
        json.loads(line)
        for line in (result.directory / "records.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    flagged = [r for r in records if UNRESOLVED_FLAG in r["review_flags"]]
    assert [r["item_id"] for r in flagged] == [item]
    assert flagged[0]["references_incorrect"] == ["Unknown", "The Merrow"]  # kept as published


def test_build_rejects_stale_adjudications(
    synthetic_project: Callable[..., SyntheticProject],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    project = synthetic_project(_conflict_rows())
    monkeypatch.chdir(project.root)
    monkeypatch.delenv("CQDP_DATA_ROOT", raising=False)
    _write_reviews(
        project,
        "schema_version: 1\nreference_adjudications:\n"
        f"  - item: {'item_' + 'd' * 16}\n    issues: [answer_in_correct_and_incorrect]\n"
        f"    status: unresolved\n    note: '{NOTE}'\n",
    )
    assert _cli(project, "build") == EXIT_FAILED
    assert "do not match this build" in capsys.readouterr().err
    assert not (Path(project.data_root) / "processed").exists()


def test_reference_check_reports_mismatched_rows(tmp_path: Path) -> None:
    from cqdp.data.commands import _reference_check

    flagged = make_record(1).model_copy(update={"review_flags": (UNRESOLVED_FLAG,)})
    (tmp_path / "reference_adjudications.jsonl").write_text("", encoding="utf-8")
    check = _reference_check(tmp_path, [flagged])
    assert not check.passed
    assert check.detail == "flagged records and adjudication rows differ"


def test_report_names_review_provenance() -> None:
    from cqdp.data.report import _review_line

    provenance = {
        "method": "human_confirmation_of_ai_screening",
        "confirmed_by": "project-owner",
        "confirmed_on": "2026-12-10",
        "reviewed_build": "build_" + "0" * 16,
    }
    line = _review_line({"decisions": 3, "provenance": provenance})
    assert "human_confirmation_of_ai_screening" in line
    assert "project-owner" in line
    assert _review_line({"decisions": 0, "provenance": None}).endswith("no provenance recorded")
