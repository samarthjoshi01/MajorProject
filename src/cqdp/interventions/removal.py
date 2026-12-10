"""Shared helper of the meaning-altering operators: delete one prepositional phrase."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from cqdp.features.lexicons import WH_WORDS
from cqdp.nlp.analysis import WH_TAGS, Analysis, Piece, Token, assemble, original_piece


@dataclass(frozen=True)
class Removal:
    text: str
    span: tuple[int, int]  # removed token span, end exclusive (commas included)
    removed_text: str
    object_text: str


def _contiguous(indices: list[int]) -> bool:
    return indices == list(range(indices[0], indices[-1] + 1))


def _has_content(a: Analysis, keep: list[int], root: Token) -> bool:
    kept = [a.tokens[i] for i in keep if a.tokens[i].is_word]
    content = [t for t in kept if t.pos in {"NOUN", "PROPN", "VERB", "ADJ", "NUM"}]
    return len(kept) >= 3 and bool(content) and root.i in keep


def find_removal(
    a: Analysis,
    is_target: Callable[[Analysis, Token], str | None],
    prepositions: frozenset[str],
) -> tuple[Removal | None, str]:
    """Remove the leftmost removable PP headed by one of ``prepositions`` whose object
    satisfies ``is_target``.

    ``is_target`` returns the text of the targeted constraint or ``None``. Phrases
    headed by any other preposition (for example 'of' or the duration 'for') are
    skipped, because removing them would delete an argument rather than a constraint.
    Returns the removal, or ``None`` with the reason it was not possible.
    """
    if len(a.sentences) != 1:
        return None, "not_single_sentence"
    if not a.text.endswith("?"):
        return None, "not_a_question"
    quoted = a.inside_quotes()
    roots = [t for t in a.tokens if t.head == t.i and t.is_word]
    root = roots[0]
    found_target = False
    other_preposition = False
    for prep in a.tokens:
        if prep.dep != "prep":
            continue
        objects = [c for c in a.children(prep.i) if c.dep == "pobj"]
        if not objects:
            continue
        target_text = is_target(a, objects[0])
        if target_text is None:
            continue
        if prep.lower not in prepositions:
            other_preposition = True
            continue
        found_target = True
        span = a.subtree(prep.i)
        if not _contiguous(span) or any(i in quoted for i in span):
            continue
        if any(a.tokens[i].tag in WH_TAGS and a.tokens[i].lower in WH_WORDS for i in span):
            continue
        start, end = span[0], span[-1] + 1
        if (start == 0 and end < len(a.tokens) and a.tokens[end].text == ",") or (
            start > 0
            and a.tokens[start - 1].text == ","
            and end < len(a.tokens)
            and (a.tokens[end].text == ",")
        ):
            end += 1
        keep = [i for i in range(len(a.tokens)) if not start <= i < end]
        if not _has_content(a, keep, root):
            return None, "removal_leaves_insufficient_question"
        pieces: list[Piece] = [original_piece(a.tokens[i]) for i in keep]
        if start == 0 and pieces:
            text, ws, index = pieces[0]
            pieces[0] = (text[:1].upper() + text[1:], ws, index)
        removed = assemble([original_piece(a.tokens[i]) for i in range(start, end)])
        return Removal(assemble(pieces), (start, end), removed, target_text), "removed"
    if found_target:
        return None, "target_not_in_removable_phrase"
    return None, (
        "constraint_preposition_not_eligible" if other_preposition else "no_target_constraint"
    )
