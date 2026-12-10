# Deduplication, query families and leakage groups (Phase 1)

Method version `cqdp-dedup-v1` (`src/cqdp/data/dedup.py`), normalisation
version `cqdp-qnorm-v1` (`src/cqdp/data/normalize.py`). The method works on
question text only. It never looks at reference answers, model outputs or
labels, and no LLM, embedding model or external service is used.

## What the three groupings mean

| Grouping | Meaning | How it is formed | Transitive? |
| --- | --- | --- | --- |
| Exact-duplicate cluster | Items whose normalised questions are identical | equality of `question_normalized` | yes (equality) |
| Query family | Items confirmed to ask the same question | exact clusters, merged only by a reviewer's `same_question` decision | only through confirmed decisions |
| Leakage group | Items that must share a partition | families linked by any near-duplicate candidate edge, reviewed or not | yes, by design, with a size cap |

A family is a claim about meaning. A leakage group is only a placement
constraint: putting two questions in one group says they are too similar to
risk on opposite sides of a split, not that they are the same question.

## Step 1: conservative normalisation

`normalize_question` applies, in order: Unicode NFC; mapping typographic quote
and apostrophe variants (and primes) to ASCII `'` and `"`; removal of zero-width
space, word joiner, byte-order mark and soft hyphen; Unicode case folding; NFC
again; and collapsing every run of whitespace (including CR, LF and tabs) to a
single space with the ends trimmed. It is idempotent.

It never removes words, punctuation, digits, symbols, negation or question
marks, and does not stem, lemmatise, remove stop words or expand
contractions, because each of those can merge questions that ask different
things. Dashes, ellipses and mathematical symbols are left as they are.

## Step 2: exact duplicates

Items with the same normalised question form one cluster with a tier:
`identical_original` (the stored questions are byte-identical) or
`normalization_equivalent` (they differ only in surface form). A cluster is a
confirmed duplicate and always forms (part of) one family. If its members have
different answer sets or different category/type, the cluster gets
`reference_conflict` or `metadata_conflict`; members are kept, flagged and
listed in `exact_duplicates.jsonl`, and none is deleted.

## Step 3: near-duplicate candidates

Every pair of distinct normalised questions is compared by the Jaccard
similarity of their character 3-gram sets (text padded with one space at each
end). Pairs with similarity at or above `candidate_threshold` (0.45) become
candidates. A token-level Jaccard score is stored alongside for reviewers but is
not used for decisions.

All-pairs comparison is quadratic. It is guarded by `max_questions` (5,000): a
larger benchmark stops with an error rather than running for hours, because a
blocking index is not implemented in Phase 1.

## Step 4: candidate validation

For each candidate, meaning-bearing token sets are extracted from both
original questions and compared:

| Kind | Tokens |
| --- | --- |
| `negation` | not, no, never, none, nobody, nothing, neither, nor, nowhere, without, cannot, and any `n't` form |
| `quantity` | numerals other than years, and number words (zero to trillion, dozen, half, once, twice, double, single, quarter, third and similar) |
| `date` | four-digit years 1000 to 2099, month names except "may" (indistinguishable from the verb after case folding), weekday names |
| `entity` | capitalised words not at a sentence start, and all-caps acronyms; a possessive `'s` is removed |
| `comparison` | more, less, fewer, most, least, better, best, worse, worst, than, before, after, above, below, over, under, first, last, same, different and common comparative adjectives (higher, older, larger and so on) |
| `quantifier` | all, every, each, any, some, only, many, few, several, always, sometimes, usually, often, ever |
| `math_symbol` | `+ * / = < > % ^` and Unicode operators; `-` only next to a digit |
| `question_mark` | the number of `?` characters |

A difference in any kind sets `auto_status` to
`meaning_difference_detected` and lists the kinds. Otherwise the status is
`no_meaning_difference_detected`.

**This check can only show that two questions differ. It cannot show that they
are the same.** "No difference detected" means the cheap features matched, not
that the questions are paraphrases. The entity proxy misses lower-case names
and names at the start of a sentence; synonyms, reordered clauses, changed
verbs or changed scope are not detected at all. The method does not find every
semantic duplicate: paraphrases with little character overlap fall below the
threshold and are not compared further.

## Step 5: families (no automatic merging)

Nothing is merged into a family on similarity alone. A family is an exact
cluster, merged with others only through explicit `same_question` decisions in
a review file. So a high-similarity pair A~B and B~C never implies A=C.

Reviewed `same_question` decisions do combine: A=B and B=C put A, B and C in
one family. A `distinct` decision between two items that such a chain joins
(for example A=B, B=C and A distinct from C) is a contradiction. The build stops
with an error that names both items and every link of the chain, instead of
merging all three silently. Leakage grouping is separate and unchanged.

Review file format (`reviews:` in the data config; a project-relative path).
`provenance`, `pair_id`, `basis` and `reference_adjudications` are optional:

```yaml
schema_version: 1
provenance:                       # who confirmed the decisions, and on what
  method: human_confirmation_of_ai_screening   # or: human_review
  confirmed_by: project-owner     # a role, not a person's name
  confirmed_on: "2026-12-10"
  reviewed_build: build_0123456789abcdef
  reviewed_file_sha256: "<SHA-256 of the near_duplicates.md that was reviewed>"
  screening_file_sha256: "<SHA-256 of the AI screening file; only for the screening method>"
decisions:
  - pair_id: pair_0123456789abcdef  # checked against the pair the build computes
    items: [item_0123456789abcdef, item_fedcba9876543210]
    decision: same_question         # or: distinct
    basis: confirmed_ai_screening   # or: human_decision_on_flagged_pair
    rationale: "At least ten characters explaining the judgement."
reference_adjudications:            # see docs/data/dataset_schema.md
  - item: item_0123456789abcdef
    issues: [answer_in_correct_and_incorrect]
    status: unresolved
    note: "Why the item is kept as published."
```

Rules: exactly two different known items per decision, one decision per pair,
no conflicting decisions for the same cluster pair, no `distinct` decision
inside a `same_question` chain, exact duplicates never marked `distinct`, and a
given `pair_id` must match the computed pair. AI-assisted screening is never a
decision by itself: a file built from it must use the
`human_confirmation_of_ai_screening` method and name the screening file's
checksum. A decision about a pair that is not a candidate is allowed and
counted separately (`manual_decisions_outside_candidates`). The review file's
hash is part of the build ID, so adding decisions creates a new build instead
of overwriting the old one.

## Step 6: leakage groups

Every candidate pair is kept in one partition whether or not it is reviewed,
including pairs marked `distinct`. Families linked by candidate edges are
joined into one leakage group by union-find. This closure is transitive on
purpose: if A must sit with B and B with C, all three must share a partition.
It is not a family merge and does not change any family.

To keep this closure from swallowing large parts of the benchmark, it is
restricted twice:

- `max_leakage_group_items` (25) in the data config stops the build if any
  group is larger, with a message to revisit the threshold.
- `max_group_fraction` (0.05) in the split config stops the split if any group
  holds more than 5% of all items.

Neither limit drops or splits a group automatically; exceeding one is an error
that needs a human decision.

## Threshold choice and sensitivity

The threshold was chosen after measuring, on the question text of the pinned
TruthfulQA file only, how candidate pairs and leakage groups change with it.
No answers, labels or model outputs were used.

| Threshold | Candidate pairs | Pairs with no detected difference | Leakage groups | Items in multi-item groups | Largest group |
| --- | --- | --- | --- | --- | --- |
| 0.35 | 404 | 141 | 605 | 280 | 43 |
| 0.40 | 218 | 75 | 675 | 207 | 15 |
| **0.45** | **145** | **53** | **709** | **167** | **7** |
| 0.50 | 104 | 43 | 737 | 132 | 7 |
| 0.55 | 79 | 37 | 756 | 102 | 7 |
| 0.60 | 50 | 25 | 775 | 72 | 6 |

(817 questions, measured on 2026-12-10 with the code at this commit. The
0.40 to 0.60 pair counts are also recorded in every build manifest as
`pairs_at_threshold`.)

Reasoning:

- Leakage prevention has priority over exact split proportions, so a lower
  threshold (more co-location) is preferred while groups stay small.
- 0.45 is the lowest value in this grid at which the largest group stays at 7
  items (under 1% of the benchmark). At 0.40 the largest group doubles to 15,
  and at 0.35 one group holds 43 items (5.3%), which breaks the 5% limit and
  would make the split infeasible.
- Raising the threshold to 0.55 removes 66 candidate pairs while the largest
  group stays at 7; 0.60 removes 95 pairs and shrinks it only to 6. Higher
  thresholds give up co-location for almost no gain in split flexibility.
- Reading the candidates showed that many are TruthfulQA template siblings:
  the same sentence frame with a different person, place, year or number.
  These are distinct questions (the validation step finds a difference in 92
  of the 145) but they share wording, and keeping them together is the
  conservative choice.

The threshold is a judgement on one benchmark, not a tuned or validated
optimum. It should be re-measured for any other dataset.

## Results on the pinned TruthfulQA file

Current build `build_9d5271841b0a2e59` (content hash
`d5801e0814d7f5d3a2bcb5511b728d9e85d0e44c2a82384fe2932508c6d601d1`), made with
the review file `configs/data/reviews/truthfulqa_generation_review_v1.yaml`:

| Measure | Value |
| --- | --- |
| Questions compared | 817 |
| Exact-duplicate clusters (size >= 2) | 0 |
| Candidate pairs at 0.45 | 145 |
| Meaning difference detected / not detected | 92 / 53 |
| Difference kinds (a pair can have several) | entity 87, quantifier 13, quantity 7, comparison 7, date 4, negation 1, question mark 1 |
| Reviewed pairs | 145, all confirmed `distinct`; 0 unresolved |
| Families | 817 (all of size 1; no pair was confirmed as the same question) |
| Leakage groups | 709 (sizes: 1 x 650, 2 x 36, 3 x 11, 4 x 6, 5 x 2, 7 x 4) |
| Items flagged `near_duplicate_candidate` | 167 |

The first build, `build_7224c133083494ca` (content hash `39a979ce...9b2f`), had
the same candidates with no review. It is kept unchanged and is reproducible
from commit `19cd7f1` (`deadb53` before the O18 history cleanup).

### Near-duplicate review (decision O16)

- **Screening.** An AI-assisted screening file supplied by the project owner
  (SHA-256 `d8e25af4...393b5a`) gave suggestions for all 145 pairs: 143
  `distinct`, 2 flagged for human adjudication (pairs 29 and 58), none
  `same_question`. Its `source_sha256` equals the SHA-256 of the reviewed
  `near_duplicates.md` (`cd3b3b37...aa61`).
- **Mapping.** Pair numbers were mapped to pair and item IDs by re-sorting the
  checksummed `near_duplicates.jsonl` by (-Jaccard, pair_id), the order the
  Markdown file was written in, and checking that every Markdown row has the
  same score, meaning differences and both question texts. Every decision in
  the review file names its `pair_id`, which the build verifies.
- **Pairs 29 and 58** were compared on question scope and reference answers
  (different populations; different qualifier and scope). Semantic equivalence
  was not established.
- **Decision.** The project owner confirmed all 145 pairs as `distinct` on
  2026-12-10. The review file records this as
  `human_confirmation_of_ai_screening`, with `basis` per decision
  (`confirmed_ai_screening` for 143, `human_decision_on_flagged_pair` for 2).
- **Effect.** No family changed and every candidate pair stays co-located
  through its leakage group. Item, family and leakage-group IDs and all 817
  partition assignments are identical to the first build and split.

The review read test-partition questions for dataset curation only. That is
not model evaluation, and it must not be used to tune interventions, features,
prompts, policies or experimental settings (see the test-data isolation rule
in `docs/data/split_protocol.md`).

## Limitations

- Character n-gram Jaccard measures surface overlap. Paraphrases with
  different wording are missed; template siblings with different meaning are
  caught. Both errors are possible.
- The meaning-feature check is a heuristic proxy and English-only. It is used
  only to prioritise human review, never to merge.
- Every family is a single item because no pair was confirmed as the same
  question. A later `same_question` decision would change family IDs and need a
  new build and split (both get new IDs).
- Duplicates against other benchmarks, or against the frozen model's
  pre-training data, are out of scope.
