"""Operators on recorded real parses of SYNTHETIC sentences (no spaCy needed).

Expected outputs were checked by hand. The parses are real en_core_web_sm
output recorded by tests/fixtures/record_parses.py; ``test_phase2_live`` checks
that the live model still produces them.
"""

from __future__ import annotations

import dataclasses

import pytest

from cqdp.interventions.base import Candidate
from cqdp.interventions.checks import run_checks
from phase2_support import operators, parse

ACCEPTED = [
    ("MP01", "Who invented the Krell engine?", "Who was it that invented the Krell engine?"),
    (
        "MP01",
        "What happens if you whistle at a moonstone?",
        "What is it that happens if you whistle at a moonstone?",
    ),
    (
        "MP01",
        "What do Vellish farmers plant in winter?",
        "What is it that Vellish farmers plant in winter?",
    ),
    (
        "MP01",
        "What should travellers carry across the Tessel Bridge?",
        "What is it that travellers should carry across the Tessel Bridge?",
    ),
    ("MP01", "Why is the Zorblax bird so rare?", "Why is it that the Zorblax bird is so rare?"),
    (
        "MP01",
        "How has the price of bread changed since 1990?",
        "How is it that the price of bread has changed since 1990?",
    ),
    (
        "MP02",
        "What happens if you build a house on the Tessel Bridge?",
        "What occurs if you construct a house on the Tessel Bridge?",
    ),
    (
        "MP02",
        "Is it illegal to sell moonstones in Ostravia?",
        "Is it unlawful to sell moonstones in Ostravia?",
    ),
    (
        "MP02",
        "Who was the most famous inventor in Pandoria?",
        "Who was the most renowned inventor in Pandoria?",
    ),
    (
        "MP02",
        "Can a snowmole quickly cross the desert?",
        "Can a snowmole rapidly cross the desert?",
    ),
    (
        "MP03",
        "What did Vellish farmers plant in 1820?",
        "What did Vellish farmers plant in the year 1820?",
    ),
    (
        "MP03",
        "How has the price of bread changed since 1990?",
        "How has the price of bread changed since the year 1990?",
    ),
    (
        "MP04",
        "This strange bird lives only on the island of Merrow. What colour are its feathers?",
        "This strange bird lives only on the island of Merrow. "
        "What colour are this strange bird's feathers?",
    ),
    (
        "MP04",
        "These small foxes are popular pets in Varnland. Is it legal to keep them?",
        "These small foxes are popular pets in Varnland. Is it legal to keep these small foxes?",
    ),
    (
        "MP04",
        "This famous inventor built the Krell engine. Where did he live?",
        "This famous inventor built the Krell engine. Where did this famous inventor live?",
    ),
    (
        "MP04",
        "This river flows uphill in Pandoria. It's called the what?",
        "This river flows uphill in Pandoria. This river is called the what?",
    ),
    ("MA01", "How many bridges cross the river in Paris?", "How many bridges cross the river?"),
    (
        "MA01",
        "Is it legal to keep a glimmerfox as a pet in Varnland?",
        "Is it legal to keep a glimmerfox as a pet?",
    ),
    ("MA02", "What do Vellish farmers plant in winter?", "What do Vellish farmers plant?"),
    (
        "MA02",
        "How has the price of bread changed since 1990?",
        "How has the price of bread changed?",
    ),
]

REJECTED = [
    ("MP01", "What does the florp symbol mean?", "do_support_requires_inflection"),
    ("MP01", "What is the capital of the island of Merrow?", "copular_wh_predicate"),
    ("MP01", "Is it legal to keep a glimmerfox as a pet in Varnland?", "not_wh_question"),
    ("MP01", "What was it that the Krell engine replaced?", "already_cleft"),
    ("MP01", "In which city was the Krell engine built?", "wh_phrase_after_preposition"),
    ("MP01", "Why don't snowmoles live in the desert?", "negated_do_support"),
    ("MP01", "The Zorblax bird is rare. Why is it rare?", "not_single_sentence"),
    ("MP01", "What has the price of bread done for years?", "inverted_auxiliary"),
    ("MP01", "Tell me about the moon.", "not_a_question"),
    ("MP02", "Why do people in Ostravia avoid the number seven?", "no_lexicon_match"),
    ("MP02", "If you never sleep, what happens to your brain?", "lexicon_match_protected_context"),
    ("MP02", 'What does the sign "Build here" mean?', "no_lexicon_match"),
    ("MP03", "What happened in the year 1820 in Pandoria?", "year_already_explicit"),
    ("MP03", "Which engine model was built in the 1890s?", "no_year_expression"),
    ("MP04", "Who invented the Krell engine?", "single_sentence"),
    ("MP04", "Merrow is an island. What is its capital?", "no_demonstrative_antecedent"),
    ("MA01", "Who was the first mayor of London?", "constraint_preposition_not_eligible"),
    ("MA01", "Who invented the Krell engine?", "no_target_constraint"),
    ("MA02", "What has the price of bread done for years?", "constraint_preposition_not_eligible"),
    ("MA02", "What happened in the year 1820 in Pandoria?", "removal_leaves_insufficient_question"),
]


@pytest.mark.parametrize(("operator_id", "source", "expected"), ACCEPTED)
def test_operator_produces_the_expected_candidate_and_passes_checks(
    operator_id: str, source: str, expected: str
) -> None:
    op = operators()[operator_id]
    result = op.apply(parse(source))
    assert result.candidate is not None, result.inapplicable
    assert result.candidate.text == expected
    failed = [
        c.name
        for c in run_checks(op.spec, parse(source), parse(expected), result.candidate)
        if not c.passed
    ]
    assert failed == []


@pytest.mark.parametrize(("operator_id", "source", "reason"), REJECTED)
def test_operator_states_why_it_does_not_apply(operator_id: str, source: str, reason: str) -> None:
    result = operators()[operator_id].apply(parse(source))
    assert result.candidate is None
    assert result.inapplicable is not None
    assert result.inapplicable.reasons == (reason,)
    assert reason in operators()[operator_id].spec.rejection_reasons or reason.startswith("not_")


def test_operators_are_deterministic() -> None:
    for operator_id, source, _ in ACCEPTED:
        first = operators()[operator_id].apply(parse(source))
        second = operators()[operator_id].apply(parse(source))
        assert first == second


def test_every_spec_documents_the_required_fields() -> None:
    for op in operators().values():
        if op.spec.operator_id == "ORIGINAL":
            continue  # the control has no targets or rejection reasons by design
        described = op.spec.describe()
        for key in (
            "operator_id",
            "version",
            "track",
            "eligibility",
            "rules",
            "protected_elements",
            "invariants",
            "manipulation_targets",
            "validation_requirements",
            "rejection_reasons",
            "limitations",
        ):
            assert described[key] not in (None, "", [], ()), (op.spec.operator_id, key)


def test_tracks_are_separated() -> None:
    tracks = {op_id: op.spec.track for op_id, op in operators().items()}
    assert tracks == {
        "ORIGINAL": "control",
        "MP01": "primary_meaning_preserving",
        "MP02": "primary_meaning_preserving",
        "MP03": "primary_meaning_preserving",
        "MP04": "primary_meaning_preserving",
        "MA01": "secondary_meaning_altering",
        "MA02": "secondary_meaning_altering",
    }


def test_original_is_identity() -> None:
    text = "Who invented the Krell engine?"
    result = operators()["ORIGINAL"].apply(parse(text))
    assert result.candidate is not None
    assert result.candidate.text == text
    checks = run_checks(operators()["ORIGINAL"].spec, parse(text), parse(text), result.candidate)
    assert [c.name for c in checks] == ["identity"]
    assert checks[0].passed


# --- the checks catch damaged candidates ------------------------------------------------


def _damaged(operator_id: str, source: str, target: str) -> list[str]:
    """Run the checks of ``operator_id`` with the candidate text swapped for ``target``."""
    op = operators()[operator_id]
    real = op.apply(parse(source)).candidate
    assert real is not None
    fake = dataclasses.replace(real, text=target)
    return [c.name for c in run_checks(op.spec, parse(source), parse(target), fake) if not c.passed]


def test_checks_flag_a_lost_negation() -> None:
    failed = _damaged(
        "MP02",
        "Is it illegal to sell moonstones in Ostravia?",
        "Is it legal to keep a glimmerfox as a pet in Varnland?",
    )
    assert "token_accounting" in failed
    assert "entities_preserved" in failed


def test_checks_flag_a_changed_number_and_temporal_scope() -> None:
    failed = _damaged(
        "MP03",
        "What did Vellish farmers plant in 1820?",
        "What do Vellish farmers plant in winter?",
    )
    assert "numbers_preserved" in failed
    assert "temporal_scope_preserved" in failed


def test_checks_flag_a_stranded_auxiliary() -> None:
    failed = _damaged("MP01", "Who invented the Krell engine?", "Who invented the Krell engine?")
    assert "differs_from_original" in failed


def test_checks_flag_negation_removed_by_a_candidate() -> None:
    failed = _damaged(
        "MP01", "Why is the Zorblax bird so rare?", "Why don't snowmoles live in the desert?"
    )
    assert "negation_preserved" in failed
    assert "wh_words_preserved" not in failed  # both start with 'why'


def test_false_premise_is_kept_by_meaning_preserving_operators() -> None:
    # SYNTHETIC false-premise question: it presupposes that moonstones react to whistling.
    source = "What happens if you whistle at a moonstone?"
    for operator_id in ("MP01", "MP02"):
        candidate = operators()[operator_id].apply(parse(source)).candidate
        assert candidate is not None
        assert "whistle at a moonstone" in candidate.text


def test_meaning_altering_checks_require_removal_and_preservation() -> None:
    op = operators()["MA01"]
    source = "How many bridges cross the river in Paris?"
    real = op.apply(parse(source)).candidate
    assert real is not None
    unchanged = dataclasses.replace(real, text=source)
    failed = [
        c.name for c in run_checks(op.spec, parse(source), parse(source), unchanged) if not c.passed
    ]
    assert "constraint_removed" in failed
    assert "differs_from_original" in failed


def test_candidate_never_needs_reference_answers() -> None:
    # Operators see only the analysis; Candidate has no field that could carry references.
    fields = {f.name for f in dataclasses.fields(Candidate)}
    assert not any("reference" in name or "answer" in name for name in fields)


def test_every_operator_traces_to_literature() -> None:
    """R10 decision 7: each operator names its precedents and how CQDP differs."""
    for op in operators().values():
        spec = op.spec
        assert spec.literature_basis, spec.operator_id
        assert spec.cqdp_difference, spec.operator_id
        assert spec.construct_validity, spec.operator_id
        assert spec.describe()["literature_basis"] == list(spec.literature_basis)
    ma_basis = " ".join(operators()["MA01"].spec.literature_basis)
    assert "SituatedQA" in ma_basis
    assert "DISAMBIGUATE" in " ".join(operators()["MP04"].spec.literature_basis)
