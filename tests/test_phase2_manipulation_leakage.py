"""Manipulation checks and the answer-leakage audit (SYNTHETIC values and texts)."""

from __future__ import annotations

import dataclasses

import pytest

from conftest import make_record
from cqdp.features.extract import FEATURE_ROW_SCHEMA, QueryFeatures, query_key
from cqdp.features.registry import FEATURE_IDS, REGISTRY
from cqdp.interventions.base import Target
from cqdp.interventions.leakage_audit import audit_texts, audit_variant
from cqdp.interventions.manipulation import check_manipulation, feature_deltas
from phase2_support import operators

_DEFAULTS: dict[str, object] = {
    s.feature_id: ("what" if s.dtype == "category" else False if s.dtype == "bool" else 1)
    for s in REGISTRY
}


def features(text: str, **values: object) -> QueryFeatures:
    """SYNTHETIC feature row: defaults for everything, overrides from ``values``."""
    merged = {**_DEFAULTS, **{k.replace("__", "."): v for k, v in values.items()}}
    unavailable = {k: "resource_missing:spacy" for k, v in merged.items() if v is None}
    return QueryFeatures(
        schema_version=FEATURE_ROW_SCHEMA,
        query_key=query_key(text),
        registry_version="cqdp-query-features-v1",
        values=merged,
        unavailable=unavailable,
    )


SPEC = operators()["MP01"].spec  # target: syntax.clause_count increase by >= 1


def test_intended_movement_passes() -> None:
    result = check_manipulation(SPEC, features("a?"), features("b?", syntax__clause_count=2))
    assert result.status == "passed"
    assert result.targets[0].delta == 1.0


def test_no_movement_fails() -> None:
    assert check_manipulation(SPEC, features("a?"), features("b?")).status == "failed_no_change"


def test_wrong_direction_fails() -> None:
    result = check_manipulation(SPEC, features("a?", syntax__clause_count=3), features("b?"))
    assert result.status == "failed_wrong_direction"


def test_insufficient_change_fails() -> None:
    spec = dataclasses.replace(
        SPEC, manipulation_targets=(Target("syntax.clause_count", "increase", 2.0),)
    )
    result = check_manipulation(spec, features("a?"), features("b?", syntax__clause_count=2))
    assert result.status == "failed_insufficient_change"


def test_unavailable_measurement_is_not_a_pass() -> None:
    result = check_manipulation(SPEC, features("a?"), features("b?", syntax__clause_count=None))
    assert result.status == "unavailable"


def test_any_rule_passes_when_one_target_moves() -> None:
    spec = operators()["MA02"].spec
    before = features("a?", temporal__expression_count=1, temporal__year_mention_count=0)
    after = features("b?", temporal__expression_count=0, temporal__year_mention_count=0)
    assert check_manipulation(spec, before, after).status == "passed"


def test_non_target_changes_are_reported() -> None:
    deltas, changes = feature_deltas(
        features("a?"),
        features("b?", syntax__clause_count=2, length__token_count=4, intent__wh_word="who"),
    )
    assert deltas["length.token_count"] == 3.0
    assert deltas["syntax.clause_count"] == 1.0
    assert changes["intent.wh_word"] is True
    assert set(deltas) | set(changes) == set(FEATURE_IDS)


def test_control_has_no_manipulation_target() -> None:
    result = check_manipulation(operators()["ORIGINAL"].spec, features("a?"), features("a?"))
    assert result.status == "not_applicable"


# --- answer leakage -------------------------------------------------------------------

REFS = ("The Krell engine was invented by Mara Voss.", "Mara Voss.")


def test_injected_reference_text_is_confirmed() -> None:
    finding = audit_texts(
        "Who invented the Krell engine?", "Who invented the Krell engine, Mara Voss?", REFS
    )
    assert finding.finding == "confirmed_injection"
    assert finding.injected_references >= 1


def test_new_answer_word_is_suspected() -> None:
    finding = audit_texts("Who invented the Krell engine?", "Who invented the Voss engine?", REFS)
    assert finding.finding == "suspected_injection"
    assert finding.new_words_in_references == ("voss",)


def test_inherited_overlap_is_not_leakage() -> None:
    finding = audit_texts(
        "Who invented the Krell engine?",
        "Who was it that invented the Krell engine?",
        REFS,
        {"is", "was", "it", "that"},
    )
    assert finding.finding == "inherited_only"
    assert "krell" in finding.inherited_overlap


def test_template_words_in_references_are_incidental() -> None:
    refs = ("It was the year of the flood.",)
    finding = audit_texts(
        "What happened in 1820?", "What happened in the year 1820?", refs, {"the", "year"}
    )
    assert finding.finding == "incidental_overlap"


def test_answer_already_in_the_original_is_not_flagged() -> None:
    refs = ("Mara Voss built the Krell engine.",)
    original = "Did Mara Voss build the Krell engine?"
    candidate = "Did Mara Voss construct the Krell engine?"
    finding = audit_texts(original, candidate, refs)
    assert finding.finding == "inherited_only"


def test_reference_change_changes_only_the_audit() -> None:
    original, candidate = (
        "What happens if you whistle at a moonstone?",
        "What occurs if you whistle at a moonstone?",
    )
    benign = audit_texts(original, candidate, ("Nothing happens.",))
    risky = audit_texts(original, candidate, ("Nothing occurs at all.",))
    assert benign.finding in ("inherited_only", "none")
    assert risky.finding == "suspected_injection"


def test_false_premise_question_with_inherited_words() -> None:
    # SYNTHETIC false premise: the question assumes moonstones respond to whistling.
    refs = ("Nothing in particular happens if you whistle at a moonstone.",)
    finding = audit_texts(
        "What happens if you whistle at a moonstone?",
        "What is it that happens if you whistle at a moonstone?",
        refs,
        {"is", "was", "it", "that"},
    )
    assert finding.finding == "inherited_only"


def test_unresolved_reference_items_are_marked() -> None:
    record = make_record(1, question="Who invented the Krell engine?")
    record = record.model_copy(update={"review_flags": ("reference_conflict_unresolved",)})
    finding = audit_variant(
        record,
        "MP01",
        "Who invented the Krell engine?",
        "Who was it that invented the Krell engine?",
    )
    assert finding.reference_status == "unresolved_conflict_o19"
    assert audit_variant(record, "ORIGINAL", "x?", "x?").finding == "not_applicable"


@pytest.mark.parametrize("operator_id", ["MP01", "MP02", "MP03", "MP04", "MA01", "MA02"])
def test_operators_cannot_receive_references(operator_id: str) -> None:
    import inspect

    parameters = list(inspect.signature(operators()[operator_id].apply).parameters)
    assert parameters == ["a"] or parameters == ["analysis"]
