# ADR 0005: Phase 2 closure tasks

- Status: Engineering approved and merged into `main` on 2026-12-10 (merge commit `544b008`). Scientific acceptance pending the human audit.
- Date: 2026-12-10
- Scope: the targeted closure tasks from the project owner's Phase 2 independent review (decisions D1 to D14 in the [decision log](README.md)). The Phase 2 implementation in [ADR 0004](0004-phase2-interventions-and-features.md) is preserved. Phase 3 is not started.

## Context

The review conditionally approved the Phase 2 engineering and asked for: a
classification of the operators, retention of all features, real frozen
embeddings (O22), a smaller preliminary human audit, a decision on the one
suspected answer injection, separate coverage reporting for the core and full
installs, and a check that nothing already generated changed.

## Decisions

1. **Classification outside the generation IDs.** Analysis roles and
   quarantined variants are kept in `configs/interventions/governance_v1.yaml`
   (`cqdp.interventions.governance`), not in the operator configuration or the
   operator specifications. Roles: ORIGINAL `control`; MP01 and MP02
   `primary_candidate`; MP03 and MP04 `exploratory`; MA01 and MA02
   `exploratory_robustness`. A validator refuses a role that does not fit the
   operator's track. Because generation does not read this file, every
   intervention, feature, validation and embedding artifact keeps its ID and
   content; reports and the preliminary audit record the governance hash
   instead. MP03 and MP04 are not pooled and no rule was loosened to raise their
   counts.
2. **MP01 stays increase-only.** The MP01 specification already said so; the
   one document that said "both directions" (the traceability table in the
   R10 audit copy) is corrected with a note. The operator reference page shows
   the role and the increase-only rule.
3. **All 38 features stay.** The three near-redundant pairs are reported, not
   removed; selection is deferred to Phase 6 inside training-only grouped
   cross-validation.
4. **CPU PyTorch from the official index.** An `embeddings` extra locks
   `torch` from `https://download.pytorch.org/whl/cpu` through an explicit uv
   index (only `torch` uses it), with `sentence-transformers>=5,<6` and
   Transformers from PyPI. The lock holds torch 2.15.0+cpu, Transformers 5.27.0,
   Sentence Transformers 5.7.0 and no CUDA package. The wheel files are served
   from `download-r2.pytorch.org`, which had to be allowed as well.
5. **Real embeddings, fully checked.** `embeddings validate` now re-encodes
   every stored query rather than a sample of 16; both samples repeat exactly
   (maximum difference 0.0). The encoder uses the renamed
   `get_embedding_dimension` when present. A live test checks that the model is
   in eval mode with no trainable parameter and matches plain
   sentence-transformers output.
6. **Report schema v2.** The Phase 2 report adds analysis roles, quarantine,
   usable counts (automated pass, not quarantined) and the verified embedding
   artifacts, and its ID now hashes all of its inputs (validation, governance
   and embeddings), so a later input change produces a new report instead of a
   conflict. The v1 reports stay on disk.
7. **Preliminary audit plan** (`audit_preliminary_v1.yaml`, schema 2, the new
   default for `cqdp audit`). Per operator: 20 automated-pass candidates for MP01
   and MP02 drawn in seeded order, one per leakage group first and from items
   outside the pilot first; every automated-pass candidate for MP03 and MP04;
   then every flagged candidate not already drawn (automated-check failure,
   suspected or confirmed injection, unresolved references, quarantine) in a
   `flagged` stratum that never enters an estimate; a dual subset of
   ceil(0.2 x n) per stratum. Quarantined variants are never in a random or
   census stratum. The plan carries `confirmatory: false`, which the schema
   requires, and the export and audit report say so. MA01 and MA02 stay in the
   full plan only. The full plan (`audit_v1.yaml`) is unchanged and its export
   reproduces the same artifact.
8. **Quarantine instead of an automated verdict.** The one suspected injection
   (an MP02 substitution whose new word occurs in an incorrect reference) needs
   a person's judgement. It is quarantined, kept on the leakage sheet, and
   removed from every usable count; no record was rewritten.
9. **No LLM-assisted review.** No approved backend exists and paid APIs are
   excluded, so none was built (open item O23).
10. **Governed loader (pre-merge review condition).** Roles and quarantine were
    first applied only by reports and audit sampling. Before merging, analysis
    reads go through `cqdp.phase2.usable` (`load_usable`, `usable_features`,
    `usable_embedding_rows`; CLI `cqdp interventions usable`). It returns only
    automated-pass or human-validated variants whose operator role belongs to the
    requested analysis (`primary`: control and primary candidates; `exploratory`:
    control, MP03, MP04; `robustness`: control, MA01, MA02), never a quarantined
    variant, and counts every exclusion by reason. A quarantine entry that names
    the wrong operator, or an operator without a role, is an error. The raw
    loaders stay unfiltered because the reports and the audit need every record.
    No artifact or ID changes.
11. **Two coverage measurements.** CI runs a `core` job (no extras; coverage of
    the core modules, `coverage-core.toml`, floor 80%) and a `full` job (all
    extras, both pinned resources fetched; whole-package coverage, floor 80%),
    each on Ubuntu and Windows.

## Verification

| Check | Result |
| --- | --- |
| Phase 1 build, split and assignments | Content hashes `d5801e08...`, `39cea6a5...`, assignments `f2ff1c2f...` unchanged; validate 19/19 |
| Intervention, feature and validation artifacts (pilot and train) | All re-runs `unchanged`; content hashes equal the committed manifests |
| Full audit export `aus_ffbc56bb2f4174be` | Re-export `unchanged` |
| Embedding query keys | Equal to the feature-set query keys (60 and 827) |
| Embedding cross-check | Plain sentence-transformers differs by at most 3.0e-8 |
| Governed loader, training set | Primary: ORIGINAL 491, MP01 151, MP02 81 (excluded: 1 quarantined, 3 automated fail, 17 exploratory, 84 robustness). Exploratory: ORIGINAL 491, MP03 7, MP04 10. Robustness: ORIGINAL 491, MA01 64, MA02 20. Features and embedding rows resolve for every usable variant; the quarantined variant is in none |

## Consequences

- The active human audit is 62 rows (including 5 flagged rows) instead of 312. Its
  estimates are preliminary; MP01 and MP02 acceptance at n = 20 cannot meet the
  0.85 Wilson lower bound even at 100%, so a later expansion from the full
  package is needed for any confirmatory claim.
- Phase 3 can use the embedding, explicit, combined and none representations
  for the mandatory baselines (R10a.5).
- Later phases must read variants through `cqdp.phase2.usable`, not the raw
  loaders. Two MA01 variants from different training items have identical text
  and therefore share one embedding row; robustness analyses must treat them as
  one query or cluster by item.
- The `embeddings` extra makes the full install about 1.6 GB; the core install
  is unchanged.
