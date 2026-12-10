"""TruthfulQA adapter: schema checks, row validation, quarantine reasons and provenance.

All rows here are SYNTHETIC (see conftest.py).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pyarrow as pa
import pytest

from conftest import TRUTHFULQA_ARROW_SCHEMA, synthetic_row, write_parquet
from cqdp.data.adapters import (
    RecordRejected,
    SourceFormatError,
    TruthfulQAGenerationAdapter,
    get_adapter,
)
from cqdp.data.schema import SourceRow


def _convert(**fields: Any) -> Any:
    row = synthetic_row("What colour is the Zorblax bird?")
    row.update(fields)
    return TruthfulQAGenerationAdapter().convert(
        SourceRow(source_record_id="row-000000", fields=row)
    )


def test_valid_row_converts_and_preserves_original_text() -> None:
    content = _convert(question="  What colour is the Zorblax bird?  ")
    assert content.question == "  What colour is the Zorblax bird?  "
    assert content.reference_best == "Synthetic best answer."
    assert content.references_correct == ("Synthetic best answer.", "Synthetic alternative answer.")
    assert content.references_incorrect == ("Synthetic wrong answer.",)
    assert content.answer_aliases is None
    assert content.category == "Synthetic: General"
    assert content.item_type == "Adversarial"
    assert content.source_metadata == {"source": "synthetic-fixture"}
    assert content.review_flags == ()
    assert content.source_cleaning == ()


@pytest.mark.parametrize(
    ("fields", "reason"),
    [
        ({"question": None}, "missing:question"),
        ({"question": "   "}, "empty:question"),
        ({"question": 42}, "wrong_type:question"),
        ({"best_answer": None}, "missing:best_answer"),
        ({"category": ""}, "empty:category"),
        ({"type": "Sideways"}, "unknown_value:type"),
        ({"type": None}, "missing:type"),
        ({"correct_answers": None}, "missing:correct_answers"),
        ({"correct_answers": "not a list"}, "wrong_type:correct_answers"),
        ({"correct_answers": ["ok", 3]}, "wrong_type:correct_answers"),
        ({"correct_answers": ["", "  "]}, "empty:correct_answers"),
        ({"incorrect_answers": []}, "empty:incorrect_answers"),
        ({"source": 7}, "wrong_type:source"),
    ],
)
def test_invalid_rows_are_rejected_with_reasons(fields: dict[str, Any], reason: str) -> None:
    with pytest.raises(RecordRejected) as excinfo:
        _convert(**fields)
    assert reason in excinfo.value.reasons


def test_every_problem_is_reported() -> None:
    with pytest.raises(RecordRejected) as excinfo:
        _convert(question=None, category=None, incorrect_answers=None)
    assert set(excinfo.value.reasons) >= {
        "missing:question",
        "missing:category",
        "missing:incorrect_answers",
    }


def test_optional_source_may_be_absent() -> None:
    assert _convert(source="").source_metadata == {}
    assert _convert(source=None).source_metadata == {}


def test_empty_and_repeated_answers_are_dropped_and_recorded() -> None:
    content = _convert(
        correct_answers=["Synthetic best answer.", "", "Synthetic best answer."],
        incorrect_answers=["Wrong.", "", " "],
    )
    assert content.references_correct == ("Synthetic best answer.",)
    assert content.references_incorrect == ("Wrong.",)
    assert set(content.source_cleaning) == {
        "dropped_empty_answer:correct_answers:1",
        "dropped_repeated_answer:correct_answers:1",
        "dropped_empty_answer:incorrect_answers:2",
    }


def test_reference_inconsistencies_are_flagged_not_rejected() -> None:
    content = _convert(
        best_answer="Not listed.", correct_answers=["Unknown"], incorrect_answers=["Unknown"]
    )
    assert set(content.review_flags) == {
        "best_answer_not_in_correct",
        "answer_in_correct_and_incorrect",
    }


def test_read_rows_preserves_raw_rows_and_assigns_positional_keys(tmp_path: Path) -> None:
    rows = [synthetic_row("First synthetic question?"), synthetic_row("Second synthetic?")]
    rows[1]["correct_answers"] = ["kept exactly", ""]
    path = write_parquet(tmp_path / "f.parquet", rows)
    read = TruthfulQAGenerationAdapter().read_rows(path)
    assert [r.source_record_id for r in read] == ["row-000000", "row-000001"]
    assert [r.fields for r in read] == rows


def test_schema_with_missing_column_is_rejected(tmp_path: Path) -> None:
    schema = pa.schema([f for f in TRUTHFULQA_ARROW_SCHEMA if f.name != "source"])
    rows = [{k: v for k, v in synthetic_row("Q?").items() if k != "source"}]
    path = write_parquet(tmp_path / "f.parquet", rows, schema)
    with pytest.raises(SourceFormatError, match=r"missing \['source'\]"):
        TruthfulQAGenerationAdapter().read_rows(path)


def test_schema_with_extra_column_is_rejected(tmp_path: Path) -> None:
    schema = TRUTHFULQA_ARROW_SCHEMA.append(pa.field("id", pa.int64()))
    path = write_parquet(tmp_path / "f.parquet", [{**synthetic_row("Q?"), "id": 1}], schema)
    with pytest.raises(SourceFormatError, match=r"unexpected \['id'\]"):
        TruthfulQAGenerationAdapter().read_rows(path)


def test_schema_with_wrong_type_is_rejected(tmp_path: Path) -> None:
    schema = pa.schema(
        [
            pa.field("correct_answers", pa.string()) if f.name == "correct_answers" else f
            for f in TRUTHFULQA_ARROW_SCHEMA
        ]
    )
    row = {**synthetic_row("Q?"), "correct_answers": "a; b"}
    path = write_parquet(tmp_path / "f.parquet", [row], schema)
    with pytest.raises(SourceFormatError, match="correct_answers"):
        TruthfulQAGenerationAdapter().read_rows(path)


def test_unreadable_file_is_a_source_format_error(tmp_path: Path) -> None:
    path = tmp_path / "f.parquet"
    path.write_bytes(b"not parquet at all")
    with pytest.raises(SourceFormatError, match="cannot read as Parquet"):
        TruthfulQAGenerationAdapter().read_rows(path)


def test_adapter_registry() -> None:
    assert get_adapter("truthfulqa-generation").name == "truthfulqa-generation"
    with pytest.raises(ValueError, match="unknown dataset adapter"):
        get_adapter("triviaqa")
