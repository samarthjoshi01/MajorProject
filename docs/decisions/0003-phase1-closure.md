# ADR 0003: Phase 1 closure corrections

- Status: Accepted (Phase 1 closure tasks of 2026-12-10); closure approved on 2026-12-10, merged into `main`
- Date: 2026-12-10
- Scope: targeted corrections after the independent Phase 1 review; the pipeline is not rebuilt

## Context

The independent review conditionally approved the Phase 1 architecture and
implementation and asked for targeted closure work: human adjudication of the
145 near-duplicate pairs (O16), acceptance of the split (O17), a plan for Git
history privacy (O18), and four source corrections: semantic family
consistency, identifier collision detection, an explicit record for
contradictory references, and test-data isolation.

## Decisions

1. **Contradictory review decisions stop the build.** `same_question` decisions
   compose through union-find. After they are applied, any `distinct` decision
   between two clusters in the same family raises `DeduplicationError`, naming
   both items and the shortest chain of `same_question` decisions joining them.
   Nothing is merged silently. Leakage groups are computed exactly as before.
2. **Identifier collisions are detected before insertion.** Cluster, pair,
   family and leakage-group IDs pass through one insert function that refuses
   an ID already present. Item IDs were already checked before insertion in
   the build. The earlier post-hoc check on dictionary keys could not see an
   overwrite and was removed. Regression tests simulate a collision for each
   namespace and for item IDs.
3. **Contradictory references are recorded, not repaired.** Records whose
   references contradict each other (`answer_in_correct_and_incorrect`,
   `best_answer_not_in_correct`) keep their published references, get the
   `reference_conflict_unresolved` flag and a row in the build's
   `reference_adjudications.jsonl`. The review file must hold an explicit
   `unresolved` entry for each (checked by `cqdp data validate`), and entries
   that do not match the build stop it. `cqdp.data.references` provides
   `require_resolved_references` and `separate_unresolved_references`, which
   any label-producing stage must use. Only the `unresolved` status exists.
4. **Review files carry provenance.** The method (`human_review` or
   `human_confirmation_of_ai_screening`), the confirming role (not a name), the
   date, the reviewed build and file checksum, and for screening the screening
   file's checksum. AI-assisted screening is never a decision on its own.
   Each decision may name its `pair_id` (verified against the computed pair)
   and its `basis`.
5. **Version bumps.** Builds now contain an extra file and flag, so the build
   ID scheme moved to `cqdp-dataset-build-v2`; the review file gained fields,
   so its hash scheme moved to `cqdp-curation-reviews-v2`. Item, cluster,
   family, group, pair and split schemes are unchanged.
6. **O16 outcome.** All 145 pairs confirmed `distinct` by the project owner
   (review file `configs/data/reviews/truthfulqa_generation_review_v1.yaml`).
   The new build `build_9d5271841b0a2e59` and split `split_3d70c6c99c79b6fd`
   have the same item, family and group IDs as before and byte-identical
   partition assignments.
7. **O17 outcome.** The grouped 60/20/20 protocol and seed 20261210 are
   accepted and P2 approved. No seed search. Grouped cross-validation uses
   `leakage_group_id`, and statistics account for dependence between related
   items (R12).
8. **Test-data isolation (R11).** The near-duplicate review read test questions
   for curation only. Phase 2 operator development uses training families only.
9. **Coverage wording.** Reports state "total coverage with branch measurement
   enabled", which is what pytest-cov reports with `branch = true`.

## Consequences

- Earlier artifacts (`build_7224c133083494ca`, `split_57cc6a478e8eaf5d` and its
  report bundle) remain valid, verifiable and unchanged; they are reproducible
  from commit `19cd7f1` (`deadb53` before the O18 history cleanup), not from
  later code.
- A future `same_question` decision, or a resolution of a contradictory
  reference, needs a new review-file version, which creates a new build and
  split with new IDs.
- The O18 history cleanup ran on 2026-12-10 after the project owner's
  authorisation. It changed every commit hash but no file, so commit hashes
  recorded before it (earlier PROGRESS entries, the `git` fields of report
  manifests) are pre-rewrite identifiers, read through the private
  old-to-new mapping.
