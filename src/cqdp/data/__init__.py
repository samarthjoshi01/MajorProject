"""Phase 1 dataset engineering: acquisition, canonical records, deduplication and splits.

The pipeline has five stages, each a CLI command:

1. ``fetch``: download one pinned source file and verify its checksum (the only
   stage that uses the network).
2. ``build``: validate and normalise source rows, assign stable identifiers,
   detect exact and near-duplicate questions, and form query families and
   leakage-prevention groups.
3. ``split``: assign whole leakage groups to the train, calibration and test
   partitions.
4. ``validate``: check artifact integrity and every leakage constraint.
5. ``report``: write descriptive dataset statistics and manifests for review.

No query variants, model outputs or labels are produced in this phase.
"""
