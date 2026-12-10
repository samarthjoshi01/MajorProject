"""MP04 referential clarification and MA01 referential underspecification (version 1)."""

from __future__ import annotations

from cqdp.features.lexicons import PERSON_NOUNS
from cqdp.features.registry import is_extraposed_it
from cqdp.interventions.base import Candidate, OperatorResult, OperatorSpec, Target
from cqdp.interventions.removal import find_removal
from cqdp.nlp.analysis import Analysis, Piece, Token, assemble, inserted_piece, original_piece

_SINGULAR = frozenset({"he", "him", "his", "she", "her", "it", "its"})
_PLURAL = frozenset({"they", "them", "their"})
_GENDERED = frozenset({"he", "him", "his", "she", "her"})
_NP_DEPS = frozenset({"amod", "compound", "nummod", "advmod", "det"})
PLACE_PREPOSITIONS = frozenset(
    {"in", "at", "on", "within", "across", "throughout", "inside", "outside", "around", "near"}
)
_CONTRACTIONS = {
    ("be", False): "is",
    ("be", True): "are",
    ("have", False): "has",
    ("have", True): "have",
    ("will", False): "will",
    ("will", True): "will",
}
_CLITICS = frozenset({"'s", "\u2019s", "'re", "\u2019re", "'ve", "\u2019ve", "'ll", "\u2019ll"})

MP04_SPEC = OperatorSpec(
    operator_id="MP04",
    version=2,
    track="primary_meaning_preserving",
    name="Referential clarification: replace a later pronoun by its demonstrative antecedent",
    linguistic_target="referential complexity (pronoun reference)",
    expected_direction="decrease third-person pronoun count by 1",
    eligibility=(
        "two or more sentences",
        "exactly one demonstrative noun phrase ('this' or 'these' + modifiers + noun) in "
        "the query, which is the antecedent candidate",
        "exactly one third-person pronoun in the sentences after the antecedent's sentence, "
        "outside quotation marks and not an expletive or extraposed 'it'",
        "number agreement (this: he/him/his/she/her/it/its; these: they/them/their); "
        "he/she forms need a person noun (closed list) and it/its a non-person noun",
    ),
    rules=(
        "replace the pronoun by a copy of the demonstrative noun phrase (determiner, "
        "pre-modifiers and head noun only); possessives get 's (or ' after a plural in -s); "
        "a sentence-initial pronoun gives a capitalised copy",
        "a contracted auxiliary attached to the pronoun is written out in full "
        "('It's called' -> 'This result is called'; 's of be -> is/are, of have -> "
        "has/have, 'll -> will), because a copied noun with a clitic reads as a "
        "possessive (v2); other contractions ('d) are rejected",
    ),
    protected_elements=(
        "all other tokens",
        "the antecedent phrase itself (copied, never edited)",
        "entities, numbers, quotations, negation and quantifiers",
    ),
    invariants=(
        "token multiset = original - {pronoun (and its clitic)} + copied antecedent words "
        "(+ 's, or the expanded auxiliary)",
        "no word that is not already in the question is introduced",
    ),
    manipulation_targets=(Target("referential.third_person_pronoun_count", "decrease"),),
    manipulation_rule="all",
    manipulation_criteria="third-person pronoun count falls by at least 1; the unanchored "
    "pronoun proxy and length changes are reported",
    validation_requirements=(
        "token accounting matches the declared replacement",
        "original entities still present; no new entity text beyond the copied antecedent",
        "negation, quantifiers, modality, comparison, temporal scope and wh-words preserved",
    ),
    rejection_reasons=(
        "single_sentence",
        "no_demonstrative_antecedent",
        "multiple_antecedent_candidates",
        "no_later_pronoun",
        "multiple_pronouns",
        "agreement_mismatch",
        "pronoun_inside_quotation",
        "pronoun_contraction_unsupported",
    ),
    limitations=(
        "spaCy does not resolve coreference; the antecedent is chosen by a narrow pattern, "
        "and the human audit must confirm that the pronoun really refers to it.",
        "Applies almost only to multi-sentence descriptive questions; applicability is "
        "expected to be low and is reported as such.",
        "Repeating a demonstrative phrase lengthens the query and can read as stilted.",
        "Expanding a contraction is a second, register-level edit; it is declared in the "
        "token accounting and reviewed in the audit.",
    ),
    literature_basis=(
        "Cho et al. 2025/2026, QueryBandits DISAMBIGUATE arm, ambiguous pronouns "
        "(arXiv 2508.16697)",
        "Elgohary et al. 2019, CANARD self-contained question rewriting (EMNLP 2019)",
        "Watson et al. 2026, anaphora feature (Findings of EACL 2026)",
    ),
    cqdp_difference="Uses only an antecedent already in the question, copied verbatim; no "
    "coreference model and no external knowledge.",
    construct_validity="Single-turn questions rarely contain resolvable anaphora (10 of 491 "
    "training items are eligible). The copied phrase lengthens the query.",
)

MA01_SPEC = OperatorSpec(
    operator_id="MA01",
    version=2,
    track="secondary_meaning_altering",
    name="Referential underspecification: remove a place constraint",
    linguistic_target="presence of an explicit entity (place) constraint",
    expected_direction="decrease named-entity count",
    eligibility=(
        "exactly one sentence ending with '?'",
        "a prepositional phrase headed by a locative preposition (in, at, on, within, "
        "across, throughout, inside, outside, around, near) whose object is (part of) a "
        "GPE, LOC or FAC entity; 'of', 'from', 'to' and other argument-marking "
        "prepositions are never removed (v2)",
        "the phrase is contiguous, outside quotation marks and contains no wh-word",
        "the question keeps its root and at least three words including a content word",
    ),
    rules=(
        "delete the leftmost eligible place prepositional phrase, with the comma that "
        "follows a sentence-initial phrase or one of a pair of enclosing commas",
    ),
    protected_elements=("every token outside the removed phrase",),
    invariants=("remaining tokens identical and in the same order",),
    manipulation_targets=(Target("entity.named_entity_count", "decrease"),),
    manipulation_rule="all",
    manipulation_criteria="named-entity count decreases by at least 1",
    validation_requirements=(
        "the removed phrase contained the targeted entity, which no longer occurs",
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
        "Exploratory: the source's reference answer is not inherited.",
        "v1 removed any place PP; the pilot showed an 'of' phrase around a mislabelled "
        "entity being removed, which deleted the question's topic, so v2 is restricted "
        "to locative prepositions.",
        "Only place constraints expressed as prepositional phrases are removed; entities "
        "that are subjects or objects cannot be removed without rewriting the question.",
        "Relies on NER; missed or mislabelled places are not handled.",
    ),
    literature_basis=(
        "Zhang and Choi 2021, SituatedQA: geographic subset built by removing location phrases "
        "with an NER tagger and dependency parser; the direct procedural precedent (EMNLP 2021)",
        "Min et al. 2020, AmbigQA entity and event reference ambiguity (EMNLP 2020)",
        "Watson et al. 2026, lack-of-specificity feature (Findings of EACL 2026)",
    ),
    cqdp_difference="Separate exploratory track; restricted to locative prepositions; one "
    "candidate per item; references never inherited.",
    construct_validity="Close to the SituatedQA procedure, which is cited as its precedent. "
    "NER errors on place names are caught only by checks and the human audit.",
)


def _np_span(a: Analysis, det: Token) -> list[int] | None:
    head = a.tokens[det.head]
    if head.pos not in {"NOUN", "PROPN"} or head.i <= det.i:
        return None
    span = list(range(det.i, head.i + 1))
    for i in span[1:-1]:
        if a.tokens[i].head != head.i or a.tokens[i].dep not in _NP_DEPS:
            return None
    return span


class ReferentialClarification:
    spec = MP04_SPEC

    def apply(self, a: Analysis) -> OperatorResult:
        if len(a.sentences) < 2:
            return OperatorResult.no("single_sentence")
        antecedents = [
            (t, span)
            for t in a.tokens
            if t.lower in {"this", "these"} and t.dep == "det"
            for span in [_np_span(a, t)]
            if span is not None
        ]
        if not antecedents:
            return OperatorResult.no("no_demonstrative_antecedent")
        if len(antecedents) > 1:
            return OperatorResult.no("multiple_antecedent_candidates")
        det, span = antecedents[0]
        head = a.tokens[span[-1]]
        pronouns = [
            t
            for t in a.tokens
            if t.sent > det.sent and t.lower in (_SINGULAR | _PLURAL) and not is_extraposed_it(a, t)
        ]
        if not pronouns:
            return OperatorResult.no("no_later_pronoun")
        if len(pronouns) > 1:
            return OperatorResult.no("multiple_pronouns")
        pronoun = pronouns[0]
        if pronoun.i in a.inside_quotes():
            return OperatorResult.no("pronoun_inside_quotation")
        plural = det.lower == "these"
        person = head.lemma.lower() in PERSON_NOUNS or head.lower in PERSON_NOUNS
        agrees = (pronoun.lower in _PLURAL) == plural and (pronoun.lower not in _GENDERED or person)
        if pronoun.lower in {"it", "its"} and person:
            agrees = False
        if not agrees:
            return OperatorResult.no("agreement_mismatch")
        words = [a.tokens[i].text for i in span]
        words[0] = words[0].lower()
        possessive = pronoun.tag == "PRP$" or pronoun.lower in {"its", "their", "his"}
        if pronoun.text[:1].isupper():
            words[0] = words[0][:1].upper() + words[0][1:]
        replacement: list[Piece] = [inserted_piece(w) for w in words]
        inserted = [w.lower() for w in words]
        removed = [pronoun.lower]
        clitic = a.tokens[pronoun.i + 1] if pronoun.i + 1 < len(a.tokens) else None
        expanded: Token | None = None
        if clitic is not None and clitic.lower in _CLITICS and not possessive:
            full = _CONTRACTIONS.get((clitic.lemma.lower(), plural))
            if full is None or clitic.pos != "AUX":
                return OperatorResult.no("pronoun_contraction_unsupported")
            expanded = clitic
            replacement[-1] = (replacement[-1][0], " ", -1)
            replacement.append(inserted_piece(full))
            inserted.append(full)
            removed.append(clitic.lower)
        if possessive:
            suffix = "'" if plural and head.text.endswith("s") else "'s"
            replacement.append((suffix, " ", -1))
            inserted.append(suffix)
        pieces: list[Piece] = []
        last = expanded if expanded is not None else pronoun
        for token in a.tokens:
            if token.i == pronoun.i:
                replacement[-1] = (replacement[-1][0], last.whitespace, -1)
                pieces.extend(replacement)
            elif expanded is None or token.i != expanded.i:
                pieces.append(original_piece(token))
        return OperatorResult.yes(
            Candidate(
                text=_join_possessive(assemble(pieces)),
                rule="demonstrative_antecedent_copy",
                edits=(
                    {
                        "pronoun_token": pronoun.i,
                        "pronoun": pronoun.text,
                        "antecedent_tokens": [span[0], span[-1] + 1],
                    },
                ),
                inserted=tuple(inserted),
                removed=tuple(removed),
            )
        )


def _join_possessive(text: str) -> str:
    return text.replace(" 's", "'s").replace("s ' ", "s' ")


def _place_object(a: Analysis, token: Token) -> str | None:
    for entity in a.entities:
        if entity.label in {"GPE", "LOC", "FAC"} and entity.start <= token.i < entity.end:
            return entity.text
    return None


class ReferentialUnderspecification:
    spec = MA01_SPEC

    def apply(self, a: Analysis) -> OperatorResult:
        removal, reason = find_removal(a, _place_object, PLACE_PREPOSITIONS)
        if removal is None:
            return OperatorResult.no(reason)
        return OperatorResult.yes(
            Candidate(
                text=removal.text,
                rule="remove_place_phrase",
                edits=({"removed_tokens": list(removal.span)},),
                removed_span=removal.removed_text,
                removed_constraint=removal.object_text,
            )
        )
