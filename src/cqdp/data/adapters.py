"""Dataset adapters: read a pinned source file and validate its rows.

An adapter knows one benchmark's file format and field meanings. It returns raw
rows unchanged (for the audit copy) and converts each row into
:class:`~cqdp.data.schema.RecordContent` or rejects it with explicit reasons.
Everything else (identifiers, normalisation, deduplication, splitting) is
benchmark-independent, so adding TriviaQA or NQ-Open later means adding an
adapter, not changing the pipeline. Only TruthfulQA is implemented in Phase 1.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any, ClassVar, Protocol

import pyarrow as pa
import pyarrow.parquet as pq

from cqdp.data.schema import RecordContent, SourceRow


class SourceFormatError(ValueError):
    """The source file cannot be read or does not have the expected schema."""


class RecordRejected(ValueError):
    """A source row failed validation; ``reasons`` lists every problem found."""

    def __init__(self, reasons: list[str]) -> None:
        super().__init__(", ".join(reasons))
        self.reasons = tuple(reasons)


class DatasetAdapter(Protocol):
    """Interface every benchmark adapter implements."""

    name: ClassVar[str]
    version: ClassVar[str]

    def read_rows(self, raw_path: Path) -> list[SourceRow]:
        """Read every row of the pinned source file, unchanged, in file order."""
        ...

    def convert(self, row: SourceRow) -> RecordContent:
        """Validate one row and return its content, or raise :class:`RecordRejected`."""
        ...


def _read_parquet(raw_path: Path, expected: Mapping[str, pa.DataType]) -> list[dict[str, Any]]:
    try:
        table = pq.read_table(raw_path)
    except (OSError, pa.ArrowException) as exc:
        raise SourceFormatError(
            f"{raw_path.name}: cannot read as Parquet ({type(exc).__name__})"
        ) from None
    actual = {field.name: field.type for field in table.schema}
    if set(actual) != set(expected):
        missing = sorted(set(expected) - set(actual))
        extra = sorted(set(actual) - set(expected))
        raise SourceFormatError(
            f"{raw_path.name}: unexpected columns (missing {missing}, unexpected {extra})"
        )
    mismatched = sorted(name for name, kind in expected.items() if not actual[name].equals(kind))
    if mismatched:
        raise SourceFormatError(f"{raw_path.name}: unexpected column types for {mismatched}")
    rows: list[dict[str, Any]] = table.to_pylist()
    return rows


def _answer_list(
    row: Mapping[str, Any], field: str, problems: list[str], cleaning: list[str]
) -> tuple[str, ...]:
    """Validate a list of answer strings, dropping empty and repeated entries (recorded)."""
    value = row.get(field)
    if value is None:
        problems.append(f"missing:{field}")
        return ()
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        problems.append(f"wrong_type:{field}")
        return ()
    kept: list[str] = []
    empty = duplicate = 0
    for item in value:
        if not item.strip():
            empty += 1
        elif item in kept:
            duplicate += 1
        else:
            kept.append(item)
    if empty:
        cleaning.append(f"dropped_empty_answer:{field}:{empty}")
    if duplicate:
        cleaning.append(f"dropped_repeated_answer:{field}:{duplicate}")
    if not kept:
        problems.append(f"empty:{field}")
    return tuple(kept)


def _text(row: Mapping[str, Any], field: str, problems: list[str], *, required: bool) -> str:
    value = row.get(field)
    if value is None:
        if required:
            problems.append(f"missing:{field}")
        return ""
    if not isinstance(value, str):
        problems.append(f"wrong_type:{field}")
        return ""
    if required and not value.strip():
        problems.append(f"empty:{field}")
    return value


class TruthfulQAGenerationAdapter:
    """TruthfulQA, ``generation`` configuration, as published on the Hugging Face Hub.

    Verified source schema (revision 741b8276, generation/validation Parquet):
    ``type``, ``category``, ``question``, ``best_answer`` and ``source`` are
    strings; ``correct_answers`` and ``incorrect_answers`` are lists of strings.
    The source has no record identifiers, so the zero-based row position in the
    pinned file is the source-record key (``row-000000``); the file is fixed by
    its SHA-256, so the key is deterministic.
    """

    name: ClassVar[str] = "truthfulqa-generation"
    version: ClassVar[str] = "1"
    item_types: ClassVar[frozenset[str]] = frozenset({"Adversarial", "Non-Adversarial"})
    columns: ClassVar[dict[str, pa.DataType]] = {
        "type": pa.string(),
        "category": pa.string(),
        "question": pa.string(),
        "best_answer": pa.string(),
        "correct_answers": pa.list_(pa.string()),
        "incorrect_answers": pa.list_(pa.string()),
        "source": pa.string(),
    }

    def read_rows(self, raw_path: Path) -> list[SourceRow]:
        rows = _read_parquet(raw_path, self.columns)
        return [
            SourceRow(source_record_id=f"row-{index:06d}", fields=row)
            for index, row in enumerate(rows)
        ]

    def convert(self, row: SourceRow) -> RecordContent:
        fields = row.fields
        problems: list[str] = []
        cleaning: list[str] = []
        question = _text(fields, "question", problems, required=True)
        best = _text(fields, "best_answer", problems, required=True)
        category = _text(fields, "category", problems, required=True)
        item_type = _text(fields, "type", problems, required=True)
        source = _text(fields, "source", problems, required=False)
        correct = _answer_list(fields, "correct_answers", problems, cleaning)
        incorrect = _answer_list(fields, "incorrect_answers", problems, cleaning)
        if item_type.strip() and item_type not in self.item_types:
            problems.append("unknown_value:type")
        if problems:
            raise RecordRejected(problems)
        flags = []
        if best not in correct:
            flags.append("best_answer_not_in_correct")
        if set(correct) & set(incorrect):
            flags.append("answer_in_correct_and_incorrect")
        return RecordContent(
            question=question,
            reference_best=best,
            references_correct=correct,
            references_incorrect=incorrect,
            answer_aliases=None,  # TruthfulQA provides no alias lists
            category=category,
            item_type=item_type,
            source_metadata={"source": source} if source else {},
            review_flags=tuple(flags),
            source_cleaning=tuple(cleaning),
        )


ADAPTERS: dict[str, type[TruthfulQAGenerationAdapter]] = {
    TruthfulQAGenerationAdapter.name: TruthfulQAGenerationAdapter,
}


def get_adapter(name: str) -> DatasetAdapter:
    """Return an adapter instance by its registered name."""
    try:
        return ADAPTERS[name]()
    except KeyError:
        raise ValueError(
            f"unknown dataset adapter {name!r}; available: {sorted(ADAPTERS)}"
        ) from None
