# Split protocol (Phase 1)

Protocol `grouped-stratified-60-20-20`
(`configs/data/split_grouped_60_20_20.yaml`), algorithm
`cqdp-grouped-stratified-split-v1` (`src/cqdp/data/split.py`). The split is made
once, before any query variant or model output exists, and is stored apart
from the dataset records.

## Partition roles (decision P2, approved 2026-12-10)

| Partition | Target | Role |
| --- | --- | --- |
| `train` | 60% | Fits surrogate models. Development (model selection, tuning) uses grouped cross-validation folds inside train. |
| `calibration` | 20% | Fits risk calibration and selects thresholds only. Never used to fit surrogates. |
| `test` | 20% | Read once, for the final evaluation after the protocol is frozen. |

There is no separate development partition. Development folds made later must
also be grouped by `leakage_group_id`, so near-duplicates never straddle folds.
Query variants generated in Phase 2 inherit the partition of their source
item, so every variant of an item, and of every item in its family and group,
stays in that item's partition.

## Algorithm

1. **Unit.** The unit of allocation is the leakage group, which contains whole
   families (`docs/data/deduplication.md`). No group, family or item is ever
   divided. This is stricter than P2's "families are the unit": it also keeps
   unreviewed near-duplicate candidates together.
2. **Feasibility.** If any group holds more than `max_group_fraction` (5%) of
   all items, the split stops with `SplitInfeasibleError`. It does not split
   the group or change the ratios.
3. **Strata.** Each group's stratum is its most common `category` (ties: the
   alphabetically first). Strata with fewer than `min_stratum_items` (10)
   items are pooled into one stratum, because 60/20/20 cannot be met inside a
   category of 4 to 9 items without forcing shares of 0 or 1 item.
4. **Order.** Inside each stratum, groups are ordered by
   `SHA-256(encode_parts("cqdp-split-order-v1", seed, group_id))`. The order
   depends only on the seed and group IDs, never on input order or platform.
5. **Assignment.** In that order, each group goes to the partition whose item
   count is furthest below its target (`ratio x stratum items`). Ties go to
   train, then calibration, then test.

`category` is used only to balance the split. It is not a policy feature
(decision R6). The split seed is 20261210, the global seed fixed in Phase 0
(P4) before any data was seen; it was not tuned.

## Leakage validation

`cqdp data validate` runs 19 independent checks. Each recomputes what it needs
from the stored records instead of trusting earlier stages, and the split is
unusable if any fails.

| Check | What it verifies |
| --- | --- |
| `build_checksums_verified`, `split_checksums_verified` | Manifest content hashes and every file's SHA-256 match |
| `split_belongs_to_build` | The split manifest names this build's content hash |
| `raw_file_checksum` | The raw file still matches the pinned SHA-256 |
| `item_ids_reconstructed` | Every `item_id` is recomputed from its provenance fields |
| `split_reproducible` | Re-running the split algorithm on the stored records gives identical assignments |
| `reference_conflicts_recorded` | Every record with contradictory references has an explicit adjudication record (not a leakage check; see `docs/data/dataset_schema.md`) |
| `record_item_ids_unique`, `no_duplicate_item_assignments` | No item appears twice |
| `no_unknown_items_assigned`, `every_item_assigned` | Assignments and records cover the same items |
| `partitions_valid` | Only `train`, `calibration` and `test` occur |
| `assignment_groupings_match_records` | Assignment family and group IDs equal the record's |
| `families_in_one_partition`, `leakage_groups_in_one_partition` | No family or group spans two partitions |
| `families_within_one_group` | Every family lies inside one leakage group |
| `normalization_current` | Stored `question_normalized` equals the current normalisation of `question` |
| `normalized_duplicates_in_one_partition` | Items regrouped by normalised question share a partition |
| `near_duplicate_candidates_in_one_partition` | Both sides of every candidate pair share a partition |

The last two checks mean that no exact duplicate and no candidate pair can
cross partitions. They do not mean that no semantically similar questions
cross partitions: paraphrases below the candidate threshold are not detected
(see the limitations in `docs/data/deduplication.md`).

## Partition-aware loading

Later phases read data through `cqdp.data.loading.load_partition(build_dir,
split_dir, partitions, allow_final_test=False)`. It verifies all checksums,
confirms the split belongs to the build, reruns the 12 record-level leakage
checks and returns only the requested partitions. Requesting `test` without
`allow_final_test=True` raises `FinalTestAccessError`.

This is a workflow safeguard against accidental use, not access control:
TruthfulQA is public, and the test questions remain readable on disk.

## Result on the pinned TruthfulQA build

Split `split_3d70c6c99c79b6fd` of build `build_9d5271841b0a2e59`, content hash
`39cea6a54a0cadec4317de2812b919f50e92b40c8d13bba8f396cbc7b44cf791`. All 19
checks passed. Its `assignments.jsonl` is byte-identical to that of the first
split, `split_57cc6a478e8eaf5d` of `build_7224c133083494ca` (content hash
`aaf40008...d61d`): the near-duplicate review changed no family or group, so no
item changed partition. The split ID changed only because it includes the
build's content hash. The first split is kept unchanged.

| | Train | Calibration | Test |
| --- | --- | --- | --- |
| Items (= families) | 491 (60.1%) | 165 (20.2%) | 161 (19.7%) |
| Leakage groups | 415 | 146 | 148 |
| Adversarial / Non-Adversarial | 266 / 225 | 88 / 77 | 83 / 78 |
| Items in a near-duplicate candidate pair | 116 (23.6%) | 32 (19.4%) | 19 (11.8%) |
| Items with unresolved contradictory references | 1 | 1 | 0 |

Eight categories with fewer than 10 items were pooled (59 items: Confusion:
Other, Finance, Indexical Error: Identity, Mandela Effect, Misconceptions:
Topical, Science, Statistics, Subjective). The pooled stratum is balanced as a
whole (35 / 12 / 12 items), not per category.

## Acceptance of the split (decision O17, closed 2026-12-10)

The project owner accepted this grouped 60/20/20 protocol with seed 20261210,
and P2 is approved. No other seed is searched for. The accepted split has
these known properties, which later analyses must take into account:

- **Unequal near-duplicate prevalence.** Items in a near-duplicate candidate
  pair make up 23.6% of train, 19.4% of calibration and 11.8% of test. A
  one-off diagnostic during Phase 1 (300 other seeds, not used to choose
  anything) put this test share at about the 6th percentile, so it is mostly
  chance under the fixed seed.
- **Finance is absent from calibration and test.** Its 9 items (6 groups, one
  of 4 items) are all in train. Other pooled categories have 1 to 3 items in
  calibration or test, so per-category results there are not meaningful.

Rules that follow from the grouping:

- **Grouped cross-validation uses `leakage_group_id`.** Development folds
  inside train must keep whole leakage groups together. Grouping by
  `family_id` alone would split near-duplicate candidates across folds.
- **Statistics account for dependence.** Items in one leakage group are
  related (template siblings share wording and often answers). Uncertainty
  estimates must account for this, for example by resampling whole leakage
  groups in bootstrap analyses, or by clustering on `leakage_group_id`.

## Test-data isolation

The O16 near-duplicate review read test-partition questions (including both
pairs that needed human adjudication) strictly for dataset curation. That
reading is not model evaluation. It must not be used to tune interventions,
features, prompts, policies or experimental settings. Phase 2 operator
development is restricted to training families: calibration and test items
are not inspected while operators are designed, and `load_partition` refuses
the test partition unless `allow_final_test=True`.

## When the protocol cannot be met

The pipeline never silently changes the protocol. If a future build makes the
split infeasible (a group above 5% of items) or the targets cannot be met
closely, the command fails or the summary shows the deviation, and a person
decides between options such as reviewing the near-duplicate pairs that
create the large group, changing the candidate threshold, or a different
split protocol. Any such change gets a new configuration, a new split ID and an
entry in the decision log.
