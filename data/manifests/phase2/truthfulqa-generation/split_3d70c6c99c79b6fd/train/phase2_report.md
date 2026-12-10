# Phase 2 report: train sample (training partition only)

Training-only Phase 2 development artifact (R11). Not the final experimental benchmark; calibration and test partitions were not transformed.

Items: 491; leakage groups: 415.

## Operators

| Operator | Track | Analysis role | Eligible | Semantic pass | Automated pass | Automated fail | Not quarantined |
|---|---|---|---|---|---|---|---|
| MA01 | secondary_meaning_altering | exploratory_robustness | 64/491 | 64 | 64 | 0 | 64 |
| MA02 | secondary_meaning_altering | exploratory_robustness | 20/491 | 20 | 20 | 0 | 20 |
| MP01 | primary_meaning_preserving | primary_candidate | 153/491 | 153 | 151 | 2 | 151 |
| MP02 | primary_meaning_preserving | primary_candidate | 83/491 | 82 | 82 | 1 | 81 |
| MP03 | primary_meaning_preserving | exploratory | 7/491 | 7 | 7 | 0 | 7 |
| MP04 | primary_meaning_preserving | exploratory | 10/491 | 10 | 10 | 0 | 10 |
| ORIGINAL | control | control | 491/491 | 491 | 491 | 0 | 491 |

Quarantined pending human adjudication: 1 (var_6778c3becb4c70cd MP02 suspected_answer_injection)

## Frozen embeddings

- emb_25bc12410816bb7a: sentence-transformers/all-MiniLM-L6-v2@1110a243fdf4, shape [827, 384], pooling mean_tokens, L2-normalised True, truncated 0 of 827 (max 62 tokens)

## Manipulation (targets, automated-pass candidates)

- MA01 `entity.named_entity_count`: n=64, mean delta -1.0156, 95% cluster CI [-1.0527, -1.0], dz -8.125
- MA02 `temporal.expression_count`: n=20, mean delta -1.05, 95% cluster CI [-1.1875, -1.0], dz -4.6957
- MA02 `temporal.year_mention_count`: n=20, mean delta -0.4, 95% cluster CI [-0.6875, -0.1498], dz -0.7958
- MP01 `syntax.clause_count`: n=151, mean delta 1.0066, 95% cluster CI [1.0, 1.0207], dz 12.3696
- MP02 `lexical.mean_zipf_frequency`: n=82, mean delta -0.0843, 95% cluster CI [-0.0974, -0.0726], dz -1.5858
- MP03 `temporal.explicit_year_marker_count`: n=7, mean delta 1.0, 95% cluster CI [1.0, 1.0], dz None
- MP04 `referential.third_person_pronoun_count`: n=10, mean delta -1.0, 95% cluster CI [-1.0, -1.0], dz None

## Verification

- PASS intervention_set: ivs_088d464c6e7387cc verified
- PASS records_training_partition_only: 3437 records; every item is in the training partition
- PASS records_cover_sample: 491 items x 7 operators
- PASS variant_ids_recomputed: 828 variant IDs, 0 mismatches, 0 duplicates
- PASS lineage_inherited: 0 records disagree with their item
- PASS one_candidate_per_item_operator: max records per (item, operator): 1
- PASS no_unimported_human_states: 0 records claim a human decision
- PASS feature_set: fea_6620e68ed3496c53 verified
- PASS registry_hash_current: stored 1394abbc294f
- PASS features_cover_queries: 827 feature rows for 827 distinct queries
- PASS feature_rows_text_metadata_free: 0 rows hold keys outside the registry schema
- PASS policy_feature_names_clean: 0 policy feature names contain a forbidden part
- PASS features_recomputed_exactly: 25 rows re-extracted from text, 0 differ
- PASS nulls_have_reasons: 0 null values, 0 reasons
- PASS validation: val_95829d17c7ec59b6 verified
- PASS validation_matches_set: 3437 status rows, 0 disagree with the intervention set
- PASS confirmed_leakage_excluded: 0 confirmed injections, 0 still accepted
- PASS manipulation_rows_complete: 828 manipulation rows

Human audit: not started. No variant is human validated.
