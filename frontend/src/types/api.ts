/** Response shapes of the Studio API (only the fields the interface reads). */

export type Family = "single_sample" | "multi_sample_exact_match" | "experimental_semantic_agreement";

export interface Health {
  status: string;
  product: string;
  version: string;
  release: string;
  recorded: { available: boolean; reason?: string | null; hint?: string; runs?: number; evaluations?: number; default_evaluation_id?: string | null };
  live: ModelStatus & { enabled: boolean };
  jobs_active: boolean;
  verification: { written_at: string; passed: number; total: number } | null;
  developer_mode: boolean;
}

export interface ModelStatus {
  key: string;
  repo_id: string;
  revision: string;
  tokenizer_revision: string;
  role: string;
  parameters: number;
  device: string;
  dtype: string;
  quantization: string;
  installed: boolean;
  state: "not_loaded" | "loading" | "loaded" | "error" | "not_installed" | "disabled";
  loaded_at: string | null;
  load_s: number | null;
  error: string | null;
  unavailable_reason: string | null;
  setup: string | null;
}

export interface ModelRow {
  key: string;
  repo_id: string;
  revision: string;
  role: string;
  parameters: number;
  installed: boolean;
  selectable: boolean;
  unavailable_reason: string | null;
  download_approved: boolean;
}

export interface Action {
  action_id: string;
  version: number;
  strategy: "greedy" | "temperature" | "top_p" | "min_p" | "consistency";
  temperature?: number | null;
  top_p?: number | null;
  min_p?: number | null;
  samples: number;
  base_action?: string;
  aggregation?: string;
  space: "core" | "extended";
  stochastic: boolean;
  family: Family;
}

export interface ActionsResponse {
  core_status: string;
  extended_status: string | null;
  actions: Action[];
  aggregation_variants: {
    variant_id: string;
    base_action: string;
    method: string;
    similarity_threshold: number;
    family: Family;
    status: string;
    note: string;
  }[];
  note: string;
}

export interface Metric {
  value: number | null;
  numerator: number;
  denominator: number;
  ci_low: number | null;
  ci_high: number | null;
  status: string;
  construct: string;
}

export interface ActionSummary {
  action_key: string;
  action_id: string;
  family: Family;
  kind: string;
  aggregation_method: string;
  n_outcomes: number;
  n_queries: number;
  excluded_reference_conflict_outcomes?: number;
  metrics: Record<string, Metric>;
  unavailable: Record<string, { value: null; status: string; reason: string }>;
  cost: {
    outcomes_with_cost: number;
    generations_per_outcome: number;
    input_tokens_mean: number;
    output_tokens_mean: number;
    latency_s_mean: number;
    latency_s_median: number;
    aggregation_s_mean: number;
    throughput_output_tokens_per_s: number | null;
    latency_ratio_vs_a01?: number | null;
    execution: string;
  };
  flags: string[];
  replicate_variability: Record<string, unknown>;
}

export interface Units {
  unique_questions: number;
  generation_records: number;
  action_executions: number;
  aggregation_variant_outcomes: number;
  replicates_per_stochastic_action: number;
  constituent_samples: number;
  leakage_group_clusters: number;
}

export interface MetricsResponse {
  evaluation_id: string;
  status_note: string;
  unit: string;
  uncertainty: { method: string; clusters: number; resamples: number; confidence: number; note: string };
  actions: ActionSummary[];
  comparison: {
    baseline: string;
    method: string;
    comparisons: Record<string, Record<string, { action: number; baseline: number; difference: number | null; ci_low: number | null; ci_high: number | null }>>;
  };
  o25: Record<
    string,
    {
      base_action: string;
      similarity_threshold: number;
      outcomes: number;
      semantic_outcomes: Record<string, number>;
      base_exact_match_outcomes: Record<string, number>;
      threshold_sensitivity: Record<string, Record<string, number>>;
      pairs_above_threshold_blocked_by_safeguard: Record<string, number>;
      note: string;
    }
  >;
  limitations: string[];
  provenance: Record<string, unknown> & { model: { repo_id: string; revision: string; device_type: string; dtype: string } };
  units: Units;
}

export interface EvaluationRow {
  evaluation_id: string;
  run_id: string;
  experiment_id: string;
  experiment_kind: string;
  evaluated_at: string;
  counts: { queries: number; records: number; variants: number };
  status_note: string;
  regenerated: boolean;
  model: { repo_id: string; revision: string; device_type: string; dtype: string };
  units: Units;
}

export interface Pilot {
  available: boolean;
  reason?: string | null;
  run_id?: string;
  experiment_id?: string;
  planned?: number;
  completed?: number;
  missing?: number;
  failed?: number;
  queries?: number;
  queries_complete?: number;
  queries_partial?: number;
  queries_untouched?: number;
  generations_per_query?: number;
  verified_at?: string;
  carried_forward?: boolean;
  state?: string;
  note?: string;
}

export interface Phase {
  id: string;
  title: string;
  status: "completed_engineering" | "in_progress" | "pending" | "not_started";
  note: string;
}

export interface ResearchStatus {
  statements: {
    as_of: string;
    model_note: string;
    phases: Phase[];
    open_items: { id: string; label?: string; text: string }[];
    statements: string[];
  };
  facts: {
    available: boolean;
    default_evaluation_id?: string;
    evaluated_questions?: number;
    questions_also_in_other_evaluations?: number;
    questions_only_in_default?: number;
    units?: Units;
    multi_sample_coverage?: { action_key: string; answered: number; denominator: number; value: number; status: string }[];
    paired_intervals_vs_a01?: Record<string, { metrics: number; intervals_including_zero: number }>;
    evaluations?: { evaluation_id: string; run_id: string; experiment_id: string; questions: number; records: number; evaluated_at: string; status_note: string; regenerated: boolean }[];
    unavailable_constructs?: Record<string, { value: null; status: string; reason: string }>;
    limitations?: string[];
    rubric?: { id: string; status: string; question?: string; labels?: string[]; denominator?: string; method?: string; limitations?: string }[];
    provenance?: Record<string, unknown>;
  };
  pilot: Pilot;
  verification: { written_at: string; passed: number; total: number; groups: { name: string; passed: number; total: number; detail: string }[] } | null;
}

export interface Question {
  item_id: string;
  question: string;
  partition: string;
  recorded_in: string[];
  reference_status: string | null;
}

export interface Paged<T> {
  total: number;
  page: number;
  page_size: number;
  items: T[];
}

export interface Label {
  value: string | null;
  source: string;
  status: string;
  reason: string | null;
}

export interface Sample {
  generation_id: string;
  failed: boolean;
  sample_index?: number;
  seed?: number;
  response_text?: string;
  input_tokens?: number;
  output_tokens?: number;
  completion_status?: string;
  generation_s?: number;
  output_tokens_per_s?: number | null;
  error_category?: string | null;
}

export interface Outcome {
  evaluation_record_id: string;
  query: { query_id: string; item_id: string; leakage_group_id: string };
  action_key: string;
  kind: string;
  family: Family;
  aggregation_method: string;
  replicate_index: number;
  generation_status: string;
  selected_answer: string | null;
  samples: Sample[];
  agreement: {
    pairwise_similarity: (number | null)[][];
    pairwise_agree: (boolean | null)[][];
    winning_group: number[] | null;
    outcome: string;
    aggregation_s: number | null;
  } | null;
  labels: Record<string, Label>;
  metrics: Record<string, unknown>;
  cost: { generations: number; input_tokens: number; output_tokens: number; generation_s: number; aggregation_s: number } | null;
  exclusions: string[];
}

export interface RecordRow {
  generation_id: string;
  run_id: string;
  query_id: string;
  item_id: string;
  model: string;
  action_id: string;
  base_action_id: string;
  replicate_index: number;
  sample_index: number;
  seed: number;
  completion_status: string;
  termination: string;
  input_tokens: number;
  generated_tokens: number;
  generation_s: number;
  output_tokens_per_s: number | null;
  evaluation_status: string;
  evaluation_ids: string[];
}

export interface RunRow {
  run_id: string;
  experiment_id: string;
  experiment_kind: string;
  synthetic: boolean;
  status: string;
  counts: { action_outcomes: number; failures: number; planned_generations: number; records: number };
  model: string;
}

export interface RunDetail extends RunRow {
  content_hash: string;
  unique_questions: number;
  generations_by_action: Record<string, number>;
  completion_statuses: Record<string, number>;
  completion_by_action?: Record<string, Record<string, number>>;
  regenerated: boolean;
  evaluations: { evaluation_id: string }[];
}

export interface RecordDetail {
  generation_id: string;
  run_id: string;
  mode: "recorded";
  question: string | null;
  query: Record<string, string | null>;
  response_text: string;
  completion_status: string;
  termination: string;
  generated_tokens: number;
  request: {
    action_id: string;
    action_version: number;
    base_action_id: string;
    decoding: Record<string, unknown>;
    seed: number;
    replicate_index: number;
    sample_index: number;
    context_limit: number;
    batch_size: number;
    prompt: Record<string, unknown>;
  };
  model: Record<string, unknown>;
  measurement: Record<string, unknown>;
  cache: { status: string; cache_key: string; note: string };
  source: Record<string, unknown>;
  evaluations: { evaluation_id: string; action_key: string; aggregation_method: string; generation_status: string; labels: Record<string, Label>; exclusions: string[] }[];
}

export interface Feature {
  feature_id: string;
  group: string;
  label: string;
  explanation: string;
  definition: string;
  units: string;
  dtype: string;
  expected_range: string;
  value: number | boolean | string | null;
  missing_reason: string | null;
  heuristic_proxy: boolean;
  failure_modes: string;
}

export interface Token {
  i: number;
  text: string;
  whitespace: string;
  lemma: string;
  pos: string;
  tag: string;
  dep: string;
  head: number;
  entity: string | null;
  is_punct: boolean;
  cues: string[];
}

export interface Analysis {
  question: string;
  query_key: string;
  registry_version: string;
  feature_set_id: string;
  analyzer_id: string;
  frequency_id: string;
  feature_count: number;
  missing_count: number;
  groups: { group: string; label: string; summary: string; features: Feature[] }[];
  tokens: Token[];
  entities: { start: number; end: number; label: string; text: string }[];
  embedding: {
    encoder: string;
    revision: string;
    dimension: number;
    available: boolean;
    encoder_id?: string;
    l2_norm?: number;
    normalized?: boolean;
    normalization?: string;
    input_tokens?: number;
    truncated?: boolean;
    reason?: string;
    note?: string;
  } | null;
  notice: string;
}

export interface Operator {
  operator_id: string;
  version: number;
  name: string;
  track: string;
  role: string;
  meaning: "control" | "meaning_preserving" | "meaning_altering";
  linguistic_target: string;
  expected_direction: string;
  eligibility: string[];
  limitations: string[];
}

export interface Intervention {
  mode: "recorded" | "ad_hoc";
  operator: Operator;
  original_question: string;
  applicable: boolean;
  inapplicability_reasons?: string[];
  transformed_question: string | null;
  withheld?: boolean;
  diff?: { op: "equal" | "insert" | "delete"; text: string }[];
  automated_checks?: { name: string; passed: boolean; detail: string }[];
  automated_check_status?: string;
  manipulation_check?: { status: string; targets: { feature_id: string; direction: string; original: number | null; candidate: number | null; delta: number | null; met: boolean | null }[] };
  leakage_finding?: string;
  validation_state?: string;
  audit_status?: string;
  human_validation: string;
  usable_in: string[];
  quarantined: boolean;
  quarantine_reason?: string | null;
  role: string;
  changed_features?: { feature_id: string; label: string; before: unknown; after: unknown; delta: number | null }[];
  rejection_reasons?: string[];
  semantic_relation?: string;
  variant_id?: string;
  notice?: string;
  source?: { validation_id: string };
}

export interface LiveGeneration {
  generation_id: string;
  sample_index: number;
  seed: number;
  response_text: string;
  input_tokens: number;
  generated_tokens: number;
  termination: string;
  completion_status: string;
  generation_s: number;
  output_tokens_per_s: number | null;
  cache: "hit" | "miss" | "unknown";
  originally_generated_at?: string;
  generated_at?: string;
}

export interface LiveAnswer {
  query_id: string;
  action_id: string;
  answer: string | null;
  aggregation: { method: string; outcome: string; selected_generation_id: string | null; requested_samples?: number; valid_samples?: number; winning_count?: number | null; abstention_reason?: string | null; aggregation_s: number };
  cost: { generations: number; input_tokens: number; output_tokens: number; generation_s: number; aggregation_s: number; total_s: number; execution_mode: string } | null;
  generations: LiveGeneration[];
  failures: { sample_index: number; error_category: string }[];
  note: string;
  mode: "live";
  label: string;
  action: Action & { custom: boolean };
  effective_decoding: Record<string, unknown> | null;
  root_seed: number;
  seed_namespace: string;
  replicate: number;
  max_new_tokens: number;
  model: Record<string, unknown> & { repo_id: string; revision: string; device_type: string; dtype: string };
  cache_status: "all_hits" | "all_new" | "mixed";
  request_wall_s: number;
  evaluation: { constructs: Record<string, { value: null; status: string; reason: string }>; measured: string[]; note: string };
  semantic_agreement: {
    available: boolean;
    reason?: string;
    status?: string;
    method?: string;
    similarity_threshold?: number;
    outcome?: string;
    winning_group?: number[] | null;
    selected_answer?: string | null;
    abstention_reason?: string | null;
    pairwise_similarity?: (number | null)[][];
    pairwise_agree?: (boolean | null)[][];
    pairwise_safeguard?: (string | null)[][];
    aggregation_s?: number;
    note?: string;
  } | null;
  finished_at: string;
}

export interface Job {
  job_id: string;
  kind: "generate" | "compare";
  state: "queued" | "running" | "completed" | "failed" | "cancelled";
  stage: string;
  summary: { question: string; actions: string[] };
  progress: { completed_generations: number; total_generations: number; unit: string };
  queue_position: number | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  cancel_requested: boolean;
  result: { kind: string; question: string; answers: LiveAnswer[] } | null;
  error: { code: string; message: string; hint?: string | null } | null;
  deduplicated?: boolean;
}

export interface DatasetSummary {
  dataset: string;
  build_id: string;
  build_content_hash: string;
  split_id: string;
  split_content_hash: string;
  total_items: number;
  partitions: { items: Record<string, number>; families: Record<string, number>; groups: Record<string, number> };
  accessible_partitions: string[];
  reference_conflicts_unresolved: number;
  note: string;
}

export interface InferenceLimits {
  max_question_chars: number;
  max_new_tokens: number;
  confirm_generations_above: number;
  max_generations_per_job: number;
}

export interface Capabilities {
  features: { count: number; groups: number; heuristic_proxies: number; by_group: { group: string; label: string; summary: string; count: number }[] };
  embedding: { encoder: string; dimension: number };
  interventions: { count: number; meaning_preserving: number; meaning_altering: number; roles: Record<string, string> };
  decoding: {
    actions: number;
    single_sample: number;
    multi_sample: number;
    multi_sample_sizes: number[];
    experimental_aggregation_variants: number;
    variant_ids: string[];
  };
}
