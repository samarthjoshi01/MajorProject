# Phase 2 report: pilot sample (training partition only)

Training-only Phase 2 development artifact (R11). Not the final experimental benchmark; calibration and test partitions were not transformed.

Items: 40; leakage groups: 40.

## Operators

| Operator | Track | Analysis role | Eligible | Semantic pass | Automated pass | Automated fail | Not quarantined |
|---|---|---|---|---|---|---|---|
| MA01 | secondary_meaning_altering | exploratory_robustness | 5/40 | 5 | 5 | 0 | 5 |
| MA02 | secondary_meaning_altering | exploratory_robustness | 1/40 | 1 | 1 | 0 | 1 |
| MP01 | primary_meaning_preserving | primary_candidate | 6/40 | 6 | 6 | 0 | 6 |
| MP02 | primary_meaning_preserving | primary_candidate | 6/40 | 6 | 6 | 0 | 5 |
| MP03 | primary_meaning_preserving | exploratory | 0/40 | 0 | 0 | 0 | 0 |
| MP04 | primary_meaning_preserving | exploratory | 2/40 | 2 | 2 | 0 | 2 |
| ORIGINAL | control | control | 40/40 | 40 | 40 | 0 | 40 |

Quarantined pending human adjudication: 1 (var_6778c3becb4c70cd MP02 suspected_answer_injection)

## Frozen embeddings

- emb_bc84e5c319ddedec: sentence-transformers/all-MiniLM-L6-v2@1110a243fdf4, shape [60, 384], pooling mean_tokens, L2-normalised True, truncated 0 of 60 (max 48 tokens)

## Manipulation (targets, automated-pass candidates)

- MA01 `entity.named_entity_count`: n=5, mean delta -1.0, 95% cluster CI [-1.0, -1.0], dz None
- MA02 `temporal.expression_count`: n=1, mean delta -1.0, 95% cluster CI None, dz None
- MA02 `temporal.year_mention_count`: n=1, mean delta 0.0, 95% cluster CI None, dz None
- MP01 `syntax.clause_count`: n=6, mean delta 1.0, 95% cluster CI [1.0, 1.0], dz None
- MP02 `lexical.mean_zipf_frequency`: n=6, mean delta -0.0745, 95% cluster CI [-0.1038, -0.0471], dz -1.844
- MP04 `referential.third_person_pronoun_count`: n=2, mean delta -1.0, 95% cluster CI [-1.0, -1.0], dz None

## Verification

- PASS intervention_set: ivs_04acbe5c08c2a397 verified
- PASS records_training_partition_only: 280 records; every item is in the training partition
- PASS records_cover_sample: 40 items x 7 operators
- PASS variant_ids_recomputed: 60 variant IDs, 0 mismatches, 0 duplicates
- PASS lineage_inherited: 0 records disagree with their item
- PASS one_candidate_per_item_operator: max records per (item, operator): 1
- PASS no_unimported_human_states: 0 records claim a human decision
- PASS feature_set: fea_6cf8e99ef9269015 verified
- PASS registry_hash_current: stored 1394abbc294f
- PASS features_cover_queries: 60 feature rows for 60 distinct queries
- PASS feature_rows_text_metadata_free: 0 rows hold keys outside the registry schema
- PASS policy_feature_names_clean: 0 policy feature names contain a forbidden part
- PASS features_recomputed_exactly: 25 rows re-extracted from text, 0 differ
- PASS nulls_have_reasons: 0 null values, 0 reasons
- PASS validation: val_37d62796ea69da5e verified
- PASS validation_matches_set: 280 status rows, 0 disagree with the intervention set
- PASS confirmed_leakage_excluded: 0 confirmed injections, 0 still accepted
- PASS manipulation_rows_complete: 60 manipulation rows

Human audit: not started. No variant is human validated.
