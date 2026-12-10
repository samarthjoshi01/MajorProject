"""MP01: syntactic complexity by wh-question it-clefting (version 1).

The operator embeds the questioned constituent in an it-cleft
("Who invented X?" -> "Who was it that invented X?"), which adds one clause
(a complement or relative clause headed by the original predicate) and at
least one level of dependency depth, while keeping every original word, the
wh-word, the question form and the original presuppositions. It applies only to
structures it can rewrite without inflecting a verb.
"""

from __future__ import annotations

from cqdp.features.lexicons import WH_WORDS
from cqdp.interventions.base import Candidate, OperatorResult, OperatorSpec, Target
from cqdp.nlp.analysis import (
    WH_TAGS,
    Analysis,
    Piece,
    Token,
    assemble,
    inserted_piece,
    original_piece,
)

_PAST_AUX = frozenset({"did", "was", "were", "had"})

MP01_SPEC = OperatorSpec(
    operator_id="MP01",
    version=3,
    track="primary_meaning_preserving",
    name="Syntactic complexity: wh-question it-cleft",
    linguistic_target="clause nesting and dependency depth",
    expected_direction="increase clause count by 1 and dependency depth by at least 1",
    eligibility=(
        "exactly one sentence, ending with '?'",
        "the first token is a wh-word (what, which, who, whom, whose, where, when, why, how)",
        "the wh-phrase is the contiguous subtree of a direct dependent of the root",
        "one of: wh-subject; wh + 'do' (base form) + subject; wh + modal or be/have "
        "auxiliary + subject; why/how + copula 'be' + subject",
        "the question is not already an it-cleft and has no negated do-support",
        "when an auxiliary is moved, at least one word follows the subject, so the "
        "auxiliary is never left stranded before '?' (v2)",
        "a wh-phrase parsed as subject is rejected when it is followed by an auxiliary, a "
        "noun phrase and a later verb (subject-auxiliary inversion such as 'What has the "
        "price done'), because the parse is then almost certainly wrong (v3)",
    ),
    rules=(
        "wh-subject: insert 'is it that' (or 'was it that' if the first verb is past) after "
        "the wh-phrase",
        "wh + do: delete 'do' and insert 'is it that' after the wh-phrase",
        "wh + modal/auxiliary/copula: insert 'is|was it that' after the wh-phrase and move "
        "the auxiliary (with an attached n't) to directly after the subject",
    ),
    protected_elements=(
        "every original word except a deleted 'do'",
        "wh-word and wh-phrase",
        "named entities, numbers, quotations, negation, quantifiers, modals, comparison",
        "tense of the original predicate",
    ),
    invariants=(
        "token multiset = original + {is|was, it, that} - {do if deleted}",
        "single sentence ending with '?'",
    ),
    manipulation_targets=(Target("syntax.clause_count", "increase"),),
    manipulation_rule="all",
    manipulation_criteria="syntax.clause_count increases by at least 1 on the re-parsed "
    "candidate; syntax.max_dependency_depth change is reported",
    validation_requirements=(
        "token accounting matches the declared insertions and deletions",
        "entities, numbers, quotations, negation, quantifiers, modality, comparison, "
        "conditionals, presupposition triggers, temporal scope and wh-words preserved",
    ),
    rejection_reasons=(
        "not_single_sentence",
        "not_a_question",
        "not_wh_question",
        "wh_phrase_after_preposition",
        "wh_word_is_root",
        "wh_phrase_discontiguous",
        "copular_root",
        "copular_wh_predicate",
        "copular_wh_question_unsupported",
        "do_support_requires_inflection",
        "negated_do_support",
        "subject_not_found",
        "predicate_not_found",
        "inverted_auxiliary",
        "already_cleft",
        "unsupported_structure",
    ),
    limitations=(
        "Only the increase direction is implemented: short TruthfulQA questions rarely "
        "contain embedding that can be removed without risk to meaning.",
        "Clefts add focus and can strengthen an existence presupposition already "
        "carried by the wh-question.",
        "'does'/'did' questions are excluded because rewriting them requires verb "
        "inflection; copular 'what is X' questions are excluded as ungrammatical when clefted.",
        "Relies on the dependency parse; parse errors cause rejection or odd candidates "
        "that the checks and human audit must catch.",
        "v1 produced 'Why is it that X in Y is?' when the parser attached the predicate "
        "phrase to the subject; v2 rejects such parses (predicate_not_found) and the "
        "final-word check catches any remaining stranded auxiliary.",
        "v2 produced 'What is it that has the price of bread done ...' from a synthetic unit-"
        "test sentence whose wh-object was parsed as subject; v3 rejects that pattern.",
    ),
    literature_basis=(
        "Cho et al. 2025/2026, QueryBandits SIMPLIFY arm (arXiv 2508.16697; arXiv 2602.20332)",
        "Kostic et al. 2026, rule-gated syntactic transformations (LREC 2026, pp. 4626-4637)",
        "Wang, Wang et al. 2025, The Illusionist's Prompt, syntactic-complexity guideline "
        "(arXiv 2504.02865)",
        "Watson et al. 2026, clause and dependency-depth query features "
        "(Findings of EACL 2026, pp. 4794-4827)",
        "Lu 2010, syntactic complexity measures (IJCL 15(4))",
    ),
    cqdp_difference="Deterministic it-cleft rule instead of LLM rewriting; one candidate per "
    "item; protected elements, automated semantic and manipulation checks and a human audit; "
    "used as a measurement instrument, not as a mitigation. Only the increase direction is "
    "implemented (the audit's 'both directions' is not).",
    construct_validity="Watson et al. report depth features with inconsistent signs and Kostic "
    "et al. find syntactic effects small and mixed. Clefting lengthens the query and adds "
    "focus, so length and lexical-frequency deltas are reported as confounders.",
)


def _root(a: Analysis) -> Token:
    roots = [t for t in a.tokens if t.head == t.i and t.is_word]
    return roots[0]


def _climb_to_root_child(a: Analysis, token: Token, root: Token) -> Token | None:
    current, seen = token, set()
    while current.head != root.i:
        if current.i in seen or current.head == current.i:
            return None
        seen.add(current.i)
        current = a.tokens[current.head]
    return current


def _subject_span(a: Analysis, head: Token, start: int) -> list[int] | None:
    for child in a.children(head.i):
        if child.dep in {"nsubj", "nsubjpass", "expl"}:
            span = a.subtree(child.i)
            if span[0] == start and span == list(range(span[0], span[-1] + 1)):
                return span
            return None
    return None


def _is_cleft(a: Analysis) -> bool:
    lowered = [t.lower for t in a.tokens]
    return any(
        lowered[i] in {"is", "was"} and lowered[i + 1] == "it" and lowered[i + 2] == "that"
        for i in range(len(lowered) - 2)
    )


class SyntacticCleft:
    spec = MP01_SPEC

    def apply(self, a: Analysis) -> OperatorResult:
        if len(a.sentences) != 1:
            return OperatorResult.no("not_single_sentence")
        if not a.text.endswith("?"):
            return OperatorResult.no("not_a_question")
        if _is_cleft(a):
            return OperatorResult.no("already_cleft")
        tokens = [t for t in a.tokens if not t.is_space]
        first = tokens[0]
        if not (first.tag in WH_TAGS and first.lower in WH_WORDS):
            if first.pos == "ADP" and any(t.lower in WH_WORDS for t in tokens[1:3]):
                return OperatorResult.no("wh_phrase_after_preposition")
            return OperatorResult.no("not_wh_question")
        root = _root(a)
        if first.i == root.i:
            return OperatorResult.no("wh_word_is_root")
        top = _climb_to_root_child(a, first, root)
        if top is None:
            return OperatorResult.no("unsupported_structure")
        span = a.subtree(top.i)
        if span[0] != first.i or span != list(range(span[0], span[-1] + 1)):
            return OperatorResult.no("wh_phrase_discontiguous")
        after = span[-1] + 1
        if after >= len(a.tokens) or not a.tokens[after].is_word:
            return OperatorResult.no("unsupported_structure")
        nxt = a.tokens[after]
        if top.dep == "attr":
            return OperatorResult.no("copular_wh_predicate")
        if top.dep in {"nsubj", "nsubjpass"}:
            return self._subject_cleft(a, span, after, root)
        if nxt.lower in {"does", "did"} and nxt.dep == "aux":
            return OperatorResult.no("do_support_requires_inflection")
        if nxt.lower == "do" and nxt.dep == "aux" and nxt.head == root.i:
            return self._do_cleft(a, span, after, root)
        moving = nxt.tag == "MD" or (
            nxt.lemma in {"be", "have"} and nxt.dep in {"aux", "auxpass"} and nxt.head == root.i
        )
        copula = nxt.i == root.i and root.lemma == "be"
        if copula and first.lower not in {"why", "how"}:
            return OperatorResult.no("copular_wh_question_unsupported")
        if moving or copula:
            return self._aux_cleft(a, span, after, root)
        return OperatorResult.no("unsupported_structure")

    @staticmethod
    def _cleft_words(past: bool) -> list[Piece]:
        return [
            inserted_piece("was" if past else "is"),
            inserted_piece("it"),
            inserted_piece("that"),
        ]

    def _subject_cleft(
        self, a: Analysis, span: list[int], after: int, root: Token
    ) -> OperatorResult:
        if root.lemma == "be":
            return OperatorResult.no("copular_root")
        nxt = a.tokens[after]
        following = a.tokens[after + 1] if after + 1 < len(a.tokens) else None
        if (
            (nxt.tag == "MD" or nxt.lemma in {"have", "be", "do"})
            and following is not None
            and following.pos in {"DET", "NOUN", "PROPN", "PRON", "ADJ", "NUM"}
            and any(t.pos == "VERB" for t in a.tokens[after + 2 :])
        ):
            return OperatorResult.no("inverted_auxiliary")
        verbs = [t for t in a.tokens[after:] if t.pos in {"VERB", "AUX"}]
        past = bool(verbs) and (verbs[0].tag == "VBD" or verbs[0].lower in _PAST_AUX)
        inserted = self._cleft_words(past)
        pieces = [original_piece(t) for t in a.tokens[:after]] + inserted
        pieces += [original_piece(t) for t in a.tokens[after:]]
        return self._candidate(pieces, "wh_subject_cleft", [p[0] for p in inserted], [], span)

    def _do_cleft(self, a: Analysis, span: list[int], after: int, root: Token) -> OperatorResult:
        if any(c.dep == "neg" for c in a.children(root.i)):
            return OperatorResult.no("negated_do_support")
        if _subject_span(a, root, after + 1) is None:
            return OperatorResult.no("subject_not_found")
        inserted = self._cleft_words(False)
        pieces = [original_piece(t) for t in a.tokens[:after]] + inserted
        pieces += [original_piece(t) for t in a.tokens[after + 1 :]]
        return self._candidate(pieces, "do_support_cleft", [p[0] for p in inserted], ["do"], span)

    def _aux_cleft(self, a: Analysis, span: list[int], after: int, root: Token) -> OperatorResult:
        aux = [after]
        if after + 1 < len(a.tokens) and a.tokens[after + 1].lower in {"n't", "not"}:
            aux.append(after + 1)
        head = a.tokens[after] if a.tokens[after].i == root.i else root
        subject = _subject_span(a, head, aux[-1] + 1)
        if subject is None:
            return OperatorResult.no("subject_not_found")
        if not any(t.is_word for t in a.tokens[subject[-1] + 1 :]):
            return OperatorResult.no("predicate_not_found")
        past = a.tokens[after].lower in _PAST_AUX
        inserted = self._cleft_words(past)
        pieces = [original_piece(a.tokens[i]) for i in range(after)] + inserted
        pieces += [original_piece(a.tokens[i]) for i in subject]
        pieces += [original_piece(a.tokens[i]) for i in aux]
        pieces += [original_piece(t) for t in a.tokens[subject[-1] + 1 :]]
        return self._candidate(
            pieces, "auxiliary_fronting_cleft", [p[0] for p in inserted], [], span
        )

    @staticmethod
    def _candidate(
        pieces: list[Piece],
        rule: str,
        inserted: list[str],
        removed: list[str],
        span: list[int],
    ) -> OperatorResult:
        text = assemble(pieces)
        return OperatorResult.yes(
            Candidate(
                text=text,
                rule=rule,
                edits=({"rule": rule, "wh_phrase_tokens": [span[0], span[-1] + 1]},),
                inserted=tuple(inserted),
                removed=tuple(removed),
            )
        )
