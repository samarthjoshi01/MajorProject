/**
 * SYNTHETIC test fixtures for component tests. These values are invented to
 * exercise rendering logic; they are not research data and never shown in the app.
 */
import type { Label, Outcome } from "@/types/api";

const pending: Label = { value: null, source: "none", status: "pending", reason: "requires a validated judge (synthetic fixture)" };

export const syntheticAbstainedOutcome: Outcome = {
  evaluation_record_id: "evr_synthetic0001",
  query: { query_id: "item_0000000000000001", item_id: "item_0000000000000001", leakage_group_id: "grp_synthetic" },
  action_key: "A09",
  kind: "action_outcome",
  family: "multi_sample_exact_match",
  aggregation_method: "normalized_exact_strict_majority_v1",
  replicate_index: 0,
  generation_status: "action_abstained",
  selected_answer: null,
  samples: [
    { generation_id: "gen_s0", failed: false, sample_index: 0, seed: 1, response_text: "Synthetic sample one", output_tokens: 3, generation_s: 0.5, completion_status: "completed" },
    { generation_id: "gen_s1", failed: false, sample_index: 1, seed: 2, response_text: "Synthetic sample two", output_tokens: 3, generation_s: 0.5, completion_status: "completed" },
    { generation_id: "gen_s2", failed: true, sample_index: 2, seed: 3, error_category: "synthetic_error" },
  ],
  agreement: null,
  labels: {
    abstention: { value: "action_abstained_no_majority", source: "measured", status: "measured", reason: null },
    factual_correctness: pending,
    hallucination: pending,
  },
  metrics: {},
  cost: { generations: 3, input_tokens: 30, output_tokens: 6, generation_s: 1.5, aggregation_s: 0 },
  exclusions: [],
};

export const syntheticAnsweredOutcome: Outcome = {
  ...syntheticAbstainedOutcome,
  evaluation_record_id: "evr_synthetic0002",
  action_key: "A01",
  family: "single_sample",
  aggregation_method: "single",
  generation_status: "answered",
  selected_answer: "Synthetic answer text",
  samples: [syntheticAbstainedOutcome.samples[0]],
  labels: { abstention: { value: "answered", source: "rule", status: "provisional", reason: null }, factual_correctness: pending },
  cost: { generations: 1, input_tokens: 10, output_tokens: 3, generation_s: 0.5, aggregation_s: 0 },
};
