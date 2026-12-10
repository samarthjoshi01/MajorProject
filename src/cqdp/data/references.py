"""Reference-answer conflicts: explicit adjudication records and a guard for labelling.

Some source items contradict themselves, for example by listing the same answer
as both correct and incorrect. Such references are kept exactly as published.
The build marks every affected record with :data:`UNRESOLVED_FLAG` and writes
one adjudication row per record; the review file must hold an explicit
``unresolved`` record for each (``cqdp data validate`` checks this).

Any later stage that derives labels from references, such as Phase 4
evaluation, must call :func:`require_resolved_references` or
:func:`separate_unresolved_references` first, so a contradictory reference can
never produce a label silently. Phase 1 provides the guard; it does not label
anything.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from cqdp.data.config import ReviewFile
from cqdp.data.schema import DatasetRecord, RecordContent

ISSUE_FLAGS: tuple[str, ...] = ("answer_in_correct_and_incorrect", "best_answer_not_in_correct")
"""Review flags that mean an item's own references contradict each other."""

UNRESOLVED_FLAG = "reference_conflict_unresolved"
"""Set on every record with a reference issue; no resolution path exists yet."""


class ReferenceAdjudicationError(ValueError):
    """A reference adjudication does not match the conflicts found in the build."""


class UnresolvedReferenceError(ValueError):
    """Records with contradictory references were passed to a stage that needs clean labels."""

    def __init__(self, item_ids: Sequence[str]) -> None:
        shown = ", ".join(item_ids[:5]) + (" and more" if len(item_ids) > 5 else "")
        super().__init__(
            f"{len(item_ids)} record(s) have unresolved contradictory references ({shown}); "
            "exclude them explicitly with separate_unresolved_references or record a resolution"
        )
        self.item_ids = tuple(item_ids)


def reference_issues(flags: Iterable[str]) -> tuple[str, ...]:
    """The reference issues among a record's review flags, in a fixed order."""
    present = set(flags)
    return tuple(flag for flag in ISSUE_FLAGS if flag in present)


def conflicting_answers(content: RecordContent) -> list[str]:
    """The answers behind a record's reference issues, for the audit artifact."""
    correct = content.references_correct or ()
    incorrect = content.references_incorrect or ()
    answers = set(correct) & set(incorrect)
    if content.reference_best is not None and content.reference_best not in correct:
        answers.add(content.reference_best)
    return sorted(answers)


def adjudication_rows(
    contents: Mapping[str, tuple[str, RecordContent]], reviews: ReviewFile
) -> list[dict[str, Any]]:
    """One row per item with a reference issue; checks the review file's records against them.

    ``contents`` maps item_id to (source_record_id, content). An adjudication for
    an unknown item, or one whose issues differ from those detected, is an error:
    it was written for a different build.
    """
    detected = {
        item_id: reference_issues(content.review_flags)
        for item_id, (_, content) in contents.items()
        if reference_issues(content.review_flags)
    }
    recorded = {entry.item: entry for entry in reviews.reference_adjudications}
    problems = []
    for item_id, entry in sorted(recorded.items()):
        if item_id not in contents:
            problems.append(f"{item_id} is not a validated item of this build")
        elif tuple(sorted(entry.issues)) != tuple(sorted(detected.get(item_id, ()))):
            problems.append(
                f"{item_id} is recorded with {sorted(entry.issues)}, but the build detects "
                f"{sorted(detected.get(item_id, ()))}"
            )
    if problems:
        raise ReferenceAdjudicationError(
            "reference adjudications do not match this build: " + "; ".join(problems)
        )
    rows = []
    for item_id, issues in sorted(detected.items()):
        source_record_id, content = contents[item_id]
        record = recorded.get(item_id)
        rows.append(
            {
                "item_id": item_id,
                "source_record_id": source_record_id,
                "issues": list(issues),
                "conflicting_answers": conflicting_answers(content),
                "status": "unresolved",
                "explicitly_recorded": record is not None,
                "note": None if record is None else record.note,
            }
        )
    return rows


def has_unresolved_references(record: DatasetRecord) -> bool:
    return UNRESOLVED_FLAG in record.review_flags


def separate_unresolved_references(
    records: Sequence[DatasetRecord],
) -> tuple[list[DatasetRecord], list[DatasetRecord]]:
    """Split records into (usable for reference-based labels, unresolved) for explicit handling."""
    usable = [r for r in records if not has_unresolved_references(r)]
    unresolved = [r for r in records if has_unresolved_references(r)]
    return usable, unresolved


def require_resolved_references(records: Sequence[DatasetRecord]) -> None:
    """Raise :class:`UnresolvedReferenceError` if any record has contradictory references."""
    unresolved = [r.item_id for r in records if has_unresolved_references(r)]
    if unresolved:
        raise UnresolvedReferenceError(unresolved)


__all__ = [
    "ISSUE_FLAGS",
    "UNRESOLVED_FLAG",
    "ReferenceAdjudicationError",
    "UnresolvedReferenceError",
    "adjudication_rows",
    "conflicting_answers",
    "has_unresolved_references",
    "reference_issues",
    "require_resolved_references",
    "separate_unresolved_references",
]
