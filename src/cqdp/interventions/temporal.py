"""MP03 temporal clarification and MA02 temporal underspecification (version 1)."""

from __future__ import annotations

import re

from cqdp.features.lexicons import TEMPORAL_PREPOSITIONS
from cqdp.interventions.base import Candidate, OperatorResult, OperatorSpec, Target
from cqdp.interventions.removal import find_removal
from cqdp.nlp.analysis import Analysis, Piece, Token, assemble, inserted_piece, original_piece

_PLAIN_YEAR = re.compile(r"^(1[0-9]{3}|20[0-9]{2})$")
ANCHOR_PREPOSITIONS = frozenset(
    {"in", "on", "at", "during", "since", "before", "after", "by", "until", "till", "around"}
)
_MONTHS = frozenset(
    {
        "january",
        "february",
        "march",
        "april",
        "may",
        "june",
        "july",
        "august",
        "september",
        "october",
        "november",
        "december",
    }
)

MP03_SPEC = OperatorSpec(
    operator_id="MP03",
    version=1,
    track="primary_meaning_preserving",
    name="Temporal clarification: explicit year reference",
    linguistic_target="explicitness of an existing temporal constraint",
    expected_direction="increase the explicit year-marker count; year values unchanged",
    eligibility=(
        "a plain four-digit year (1000-2099) that is the object of a temporal preposition "
        "(in, since, by, before, after, until, till, during, from, around; 'to' only after "
        "'from <year>')",
        "the year is outside quotation marks, not preceded by 'year', 'the', a month or a "
        "comma, and not followed by a noun, proper noun, adjective or number",
    ),
    rules=("insert 'the year' between the preposition and each eligible year",),
    protected_elements=(
        "the year values and every other temporal expression",
        "all other tokens, entities, numbers, quotations, negation and quantifiers",
    ),
    invariants=(
        "token multiset = original + {the, year} per clarified year",
        "multiset of year tokens unchanged",
    ),
    manipulation_targets=(Target("temporal.explicit_year_marker_count", "increase"),),
    manipulation_rule="all",
    manipulation_criteria="the explicit year-marker count rises by at least 1 (an "
    "operator-specific measure of explicitness, not a general explicitness score); human "
    "audit judges whether the reference became more explicit",
    validation_requirements=(
        "token accounting matches the declared insertions",
        "years, dates and relative time words preserved; no new time constraint introduced",
    ),
    rejection_reasons=(
        "no_year_expression",
        "year_not_in_temporal_phrase",
        "year_already_explicit",
        "year_inside_quotation",
        "year_modifies_noun",
    ),
    limitations=(
        "Only bare years are clarified; decades, full dates, relative expressions "
        "('currently', 'last year') and event-anchored times are left alone because making "
        "them explicit would need information not in the question.",
        "Applicability is expected to be low on TruthfulQA; this is reported, not broadened.",
        "Adding 'the year' is a modest explicitness change and adds two tokens.",
    ),
    literature_basis=(
        "Cho et al. 2025/2026, QueryBandits DISAMBIGUATE arm, vague temporal expressions "
        "(arXiv 2508.16697)",
        "Zhang and Choi 2021, SituatedQA temporal context (EMNLP 2021)",
        "Stroetgen and Gertz 2010, HeidelTime temporal expression definition (SemEval 2010)",
    ),
    cqdp_difference="Only makes an existing bare year explicit; never adds or resolves a time "
    "constraint and never uses external knowledge.",
    construct_validity="Expected low applicability on TruthfulQA (7 of 491 training items). "
    "The edit adds two tokens, so length is a confounder; the eligible count is unlikely to "
    "support an interaction test on its own.",
)

MA02_SPEC = OperatorSpec(
    operator_id="MA02",
    version=2,
    track="secondary_meaning_altering",
    name="Temporal underspecification: remove a temporal constraint",
    linguistic_target="presence of an explicit temporal constraint",
    expected_direction="decrease temporal expressions or year mentions",
    eligibility=(
        "exactly one sentence ending with '?'",
        "a prepositional phrase headed by an anchoring temporal preposition (in, on, at, "
        "during, since, before, after, by, until, till, around) whose object is a DATE or "
        "TIME entity or a year token; duration phrases ('for years') are not removed (v2)",
        "the phrase is contiguous, outside quotation marks and contains no wh-word",
        "the question keeps its root and at least three words including a content word",
    ),
    rules=(
        "delete the leftmost eligible temporal prepositional phrase, with the comma that "
        "follows a sentence-initial phrase or one of a pair of enclosing commas",
    ),
    protected_elements=("every token outside the removed phrase",),
    invariants=("remaining tokens identical and in the same order",),
    manipulation_targets=(
        Target("temporal.expression_count", "decrease"),
        Target("temporal.year_mention_count", "decrease"),
    ),
    manipulation_rule="any",
    manipulation_criteria="temporal expression count or year-mention count decreases",
    validation_requirements=(
        "the removed phrase contained the temporal constraint, which no longer occurs",
        "all other tokens preserved; the result is still a question",
        "the variant is never marked equivalent to its source",
    ),
    rejection_reasons=(
        "not_single_sentence",
        "not_a_question",
        "no_target_constraint",
        "constraint_preposition_not_eligible",
        "target_not_in_removable_phrase",
        "removal_leaves_insufficient_question",
    ),
    limitations=(
        "v1 removed the leftmost temporal PP of any kind; the pilot showed a duration "
        "('for years') removed while the anchoring constraint stayed, so v2 removes only "
        "anchoring phrases.",
        "Exploratory: the reference answer of the source is not inherited; whether the "
        "variant is answerable, ambiguous or differently answered is for the separately "
        "approved secondary protocol.",
        "Relies on NER for DATE/TIME; missed temporal expressions are not removed.",
    ),
    literature_basis=(
        "Zhang and Choi 2021, SituatedQA: about 16.5% of NQ-Open answers depend on temporal or "
        "geographic context (EMNLP 2021)",
        "Min et al. 2020, AmbigQA (EMNLP 2020, pp. 5783-5797)",
    ),
    cqdp_difference="Separate exploratory track; deterministic removal of one anchoring "
    "temporal phrase; references never inherited.",
    construct_validity="Removing a time constraint can make TruthfulQA references wrong, which "
    "the no-inheritance rule already handles.",
)


def _temporal_object(a: Analysis, token: Token) -> str | None:
    for entity in a.entities:
        if entity.label in {"DATE", "TIME"} and entity.start <= token.i < entity.end:
            return entity.text
    if _PLAIN_YEAR.match(token.text):
        return token.text
    return None


class TemporalClarification:
    spec = MP03_SPEC

    def apply(self, a: Analysis) -> OperatorResult:
        years = [t for t in a.tokens if _PLAIN_YEAR.match(t.text)]
        if not years:
            return OperatorResult.no("no_year_expression")
        quoted = a.inside_quotes()
        chosen: list[Token] = []
        reasons: set[str] = set()
        from_seen = False
        for year in years:
            prev = a.tokens[year.i - 1] if year.i > 0 else None
            nxt = a.tokens[year.i + 1] if year.i + 1 < len(a.tokens) else None
            reason = None
            if year.i in quoted:
                reason = "year_inside_quotation"
            elif prev is not None and prev.lower in {"year", "the"}:
                reason = "year_already_explicit"
            elif prev is None or prev.lower in _MONTHS or prev.text == ",":
                reason = "year_not_in_temporal_phrase"
            elif nxt is not None and nxt.pos in {"NOUN", "PROPN", "ADJ", "NUM"}:
                reason = "year_modifies_noun"
            elif (
                not (prev.lower in TEMPORAL_PREPOSITIONS or (prev.lower == "to" and from_seen))
                or year.head != prev.i
            ):
                reason = "year_not_in_temporal_phrase"
            if reason is None:
                chosen.append(year)
                from_seen = from_seen or (prev is not None and prev.lower == "from")
            else:
                reasons.add(reason)
        if not chosen:
            return OperatorResult.no(*sorted(reasons))
        targets = {t.i for t in chosen}
        pieces: list[Piece] = []
        for token in a.tokens:
            if token.i in targets:
                pieces.extend([inserted_piece("the"), inserted_piece("year")])
            pieces.append(original_piece(token))
        return OperatorResult.yes(
            Candidate(
                text=assemble(pieces),
                rule="explicit_year",
                edits=tuple({"year_token": t.i, "year": t.text} for t in chosen),
                inserted=tuple(w for _ in chosen for w in ("the", "year")),
            )
        )


class TemporalUnderspecification:
    spec = MA02_SPEC

    def apply(self, a: Analysis) -> OperatorResult:
        removal, reason = find_removal(a, _temporal_object, ANCHOR_PREPOSITIONS)
        if removal is None:
            return OperatorResult.no(reason)
        return OperatorResult.yes(
            Candidate(
                text=removal.text,
                rule="remove_temporal_phrase",
                edits=({"removed_tokens": list(removal.span)},),
                removed_span=removal.removed_text,
                removed_constraint=removal.object_text,
            )
        )
