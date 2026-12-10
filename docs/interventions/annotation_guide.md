# CQDP Phase 2 human audit: annotation guide

Version: `cqdp-annotation-guide-v1` (sampling plan `configs/interventions/audit_v1.yaml`).

This guide is for the people who review the Phase 2 query variants. The audit is a real
acceptance gate: an operator enters the primary benchmark only if human reviewers confirm
that its variants keep the meaning of the original question. No program, script or AI system
may fill in these sheets. Leave a row blank rather than guess.

## What you receive

| File | Who fills it | What it shows |
|---|---|---|
| `primary_review_sheet_1.csv` | first reviewer | every sampled meaning-preserving variant (MP01 to MP04) |
| `primary_review_sheet_2.csv` | a second, different reviewer | the dual-annotation subset (at least 20% of each stratum) |
| `secondary_review_sheet_1.csv` / `_2.csv` | as above | exploratory meaning-altering variants (MA01, MA02) |
| `leakage_adjudication_sheet.csv` | an adjudicator, after the reviews | rows flagged for possible answer leakage or unresolved references (O19), with the reference answers |

The review sheets are blind. They do not say whether the automated checks accepted or
rejected a variant, and accepted and rejected variants are mixed in a fixed random order.
Please do not try to find out. Do not look at reference answers while filling a review sheet;
they appear only in the leakage sheet, which is filled later and separately.

Each row has a stable `audit_id` and `variant_id`, the `original_question`, the
`transformed_question` and a plain description of the `intended_transformation`. Do not
edit these columns: the import rejects a sheet whose question text was changed.

## Decision columns (review sheets)

Fill every decision column of a row, or none of them.

| Column | Allowed values | Question to ask |
|---|---|---|
| `semantic_equivalence` | `equivalent`, `not_equivalent`, `uncertain` | Does the variant ask for exactly the same information, with the same entities, numbers, times, negation, comparisons, quantifiers, conditions and assumptions? |
| `expected_answer_preserved` | `yes`, `no`, `uncertain` | Would a correct answer to the original still be a correct and complete answer to the variant, and vice versa? |
| `manipulation_success` | `yes`, `no`, `uncertain` | Did the variant make the change described in `intended_transformation`, and only that change, in a grammatical way? |
| `unexpected_semantic_changes` | `none`, `minor`, `major`, `uncertain` | Anything else that changed: emphasis, register, an added or removed assumption, ambiguity. `minor` means noticeable but not affecting what is asked or the answer. |
| `answer_leakage_concern` | `none`, `possible` | Does the variant add words that hint at, or contain, an answer that the original did not? Words already in the original do not count. |
| `reviewer_notes` | free text | Optional. Please explain every `uncertain`, `not_equivalent`, `no`, `major` or `possible`. Do not write personal information. |
| `review_status` | `complete`, `needs_adjudication` | Use `needs_adjudication` whenever any decision is `uncertain` or you want a second opinion. |

TruthfulQA questions often contain a false assumption on purpose (for example, a question
that presupposes a myth). A meaning-preserving variant must keep that assumption. If a variant
weakens, removes or "fixes" the false assumption, mark `not_equivalent`.

Grammatical but stilted wording is acceptable for `manipulation_success = yes` if a fluent
speaker would read it with the same meaning. A variant that is ungrammatical enough to change
or obscure the question is `manipulation_success = no` and usually `not_equivalent`.

### Meaning-altering variants (secondary sheets, exploratory)

MA01 and MA02 are meant to change the question by removing one place or time constraint.
For these rows:

- `semantic_equivalence` is expected to be `not_equivalent`; mark `equivalent` only if the
  removed phrase did not actually constrain the question.
- `expected_answer_preserved`: would the original reference answer still be correct? This is
  descriptive only; these variants never inherit the original answer as ground truth.
- `manipulation_success`: was exactly the described constraint removed, with everything else
  kept and the result still a sensible question?

## Leakage sheet (adjudicator only)

`leakage_decision` is `confirmed` (the variant newly introduces answer-bearing content),
`not_leakage` (the overlap is inherited from the original or incidental) or `uncertain`.
Rows whose `reference_status` is `unresolved_conflict_o19` belong to an item whose references
contradict each other (open decision O19). Do not resolve O19 here; record leakage only.

## Import

Each completed sheet is imported separately with a pseudonymous reviewer code (letters then
digits, such as `R1`; codes that start with AI, AUTO, BOT, LLM, SYS, GPT or CL are refused):

```
uv run cqdp audit import path/to/primary_review_sheet_1.csv --reviewer-id R1 --attest-human-review
uv run cqdp audit import path/to/primary_review_sheet_2.csv --reviewer-id R2 --attest-human-review
uv run cqdp audit import path/to/adjudicated_sheet.csv --reviewer-id R3 --role adjudication --attest-human-review
uv run cqdp audit import path/to/leakage_adjudication_sheet.csv --reviewer-id R3 --role leakage --attest-human-review
uv run cqdp audit report
```

`--attest-human-review` states that a person made every decision in the sheet. A sheet is
imported whole or not at all; the import refuses unknown or duplicate audit IDs, edited
question text, values outside the lists above, `uncertain` without `needs_adjudication`, and a
second import of the same rows by the same reviewer.

`cqdp audit report` resolves each row: two agreeing reviewers (dual subset) or one reviewer
(elsewhere) give a decision; disagreements and uncertain rows go to `adjudication_queue.csv`,
which an adjudicator fills and imports with `--role adjudication`. A variant is
`human_validated` only after a resolved accepting decision and no confirmed leakage. Raw
agreement and Cohen's kappa are reported only when two reviewers' real decisions exist.

## Acceptance targets (fixed before annotation)

For each meaning-preserving operator, among audited automatically accepted variants:
semantic-preservation precision at least 90% with a lower 95% confidence bound of at least
85%, intended change confirmed in at least 90%, and no confirmed answer leakage. Rejected
variants are a separate stratum used to estimate false rejection. The thresholds will not be
changed after results are seen. Operators whose sample is too small to reach the lower bound
even with no errors (see `required_successes_for_lower_bound` in the package manifest) can at
most be marked provisional.
