# Phase 3 decoding specification

Approved for engineering and smoke testing on 2026-12-12 (`status: engineering_provisional`).
The final confirmatory grid is frozen only after training-only pilots and protocol review.

## Actions

| Action | Strategy | do_sample | Temperature | Top-p | Min-p | Samples | Expected Transformers processors |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| A01 | Greedy | false | (1.0, unused) | 1.0 | off | 1 | none |
| A02 | Temperature | true | 0.2 | 1.0 | off | 1 | `TemperatureLogitsWarper` |
| A03 | Temperature | true | 0.5 | 1.0 | off | 1 | `TemperatureLogitsWarper` |
| A04 | Temperature | true | 1.0 | 1.0 | off | 1 | none (plain softmax sampling) |
| A05 | Top-p | true | 1.0 | 0.90 | off | 1 | `TopPLogitsWarper` |
| A06 | Top-p | true | 1.0 | 0.95 | off | 1 | `TopPLogitsWarper` |
| A07 | Min-p | true | 1.0 | 1.0 | 0.05 | 1 | `MinPLogitsWarper` |
| A08 | Min-p | true | 1.0 | 1.0 | 0.10 | 1 | `MinPLogitsWarper` |
| A09 | Consistency over A06 | true | 1.0 | 0.95 | off | 3 | as A06, per sample |
| A10 | Consistency over A06 | true | 1.0 | 0.95 | off | 5 | as A06, per sample |

Every action sets explicitly: `top_k=0` (disabled), `num_beams=1`, `num_beam_groups=1`,
`num_return_sequences=1`, `repetition_penalty=1.0`, `encoder_repetition_penalty=1.0`,
`no_repeat_ngram_size=0`, `typical_p=1.0`, `epsilon_cutoff=0`, `eta_cutoff=0`,
`length_penalty=1.0`, `min_new_tokens=0`, `renormalize_logits=false`,
`remove_invalid_values=false`, `use_cache=true`, `max_new_tokens=128`.

Why explicit: Transformers fills any unset value first from the checkpoint's
`generation_config.json` and then from library defaults. Qwen2.5 would otherwise
apply `top_k=20`, `top_p=0.8`, `temperature=0.7` and `repetition_penalty=1.1`, and the
library default is `top_k=50`. The backend therefore (1) replaces the checkpoint's
generation config with one holding only BOS, EOS and padding tokens, (2) passes a
complete configuration, and (3) asks Transformers for the effective configuration and
the logits processors it will build, and fails if they differ from the table. The
result is stored per run in `decoding_verification.json`, including the ignored
checkpoint defaults. Greedy is `do_sample=false`, never temperature 0. Transformers
prints a notice that `top_k` is "not valid" for greedy decoding; it is unused there.

Rejected combinations (configuration validation): greedy with any temperature, top-p
or min-p; temperature sampling with top-p < 1 or min-p; top-p with p >= 1 or with
min-p; min-p with top-p < 1; temperature <= 0; beam search; top-k; consistency over a
greedy or non-core base action; duplicate action IDs.

Mathematics (independent reference in `cqdp.inference.decoding`, compared with the
Transformers warpers on random synthetic distributions in the tests):
temperature `softmax(z / T)`; top-p keeps the smallest most-probable set whose
cumulative probability reaches p (the crossing token is kept); min-p keeps tokens with
`p >= min_p x p_max` after temperature; order temperature -> top-p -> min-p.

## Seeds

`seed = derive_seed(20261210, seed_namespace, "<repo>@<revision>", query_id, action_id,
action_version, replicate_index, sample_index)` (SHA-256 based, 32-bit). The seed is set
with `torch.manual_seed` (and CUDA seeds on GPU) immediately before each generation, with
batch size 1, so a draw does not depend on run order. Greedy actions run one replicate;
stochastic actions run `replicates.stochastic` replicates (3 in the smoke test). Each
sample of a consistency action has its own seed. A09/A10 draws are independent of the
stand-alone A06 draws (different action IDs in the seed), so A06 results are never
reused as consistency samples.

## Multi-sample aggregation (`normalized_exact_strict_majority_v1`)

1. Only samples that ended at EOS with a non-empty answer (`completed`) vote; failed,
   empty and max-token-truncated samples are kept but never vote and are never replaced.
2. Normalisation: Unicode NFKC, case folding, whitespace runs collapsed, surrounding
   whitespace, quotes and punctuation stripped. Nothing else.
3. A normalised answer wins only with more than half of the **requested** samples
   (2 of 3, 3 of 5). Otherwise the action abstains (`abstain_no_majority`, with the
   reason); ties always abstain; all samples failing gives `failed`.
4. The returned answer is the raw text of the lowest-index sample in the winning group.
5. No reference answers, labels or external information are used.

Limitations: exact agreement on free text undercounts agreement between paraphrases,
so abstention is overstated, especially for longer answers. Agreement is not evidence
of correctness. The aggregation interface (`consistency.aggregate`) can take other,
justified methods later under a new method name.

**Smoke-test evidence (run `run_ad14125cc708b04f`, Qwen2.5-0.5B-Instruct, 12 training
questions):** all 72 consistency outcomes abstained (A09 36 of 36, A10 36 of 36). With
free-form answers of about 70 tokens sampled at T=1 and top-p 0.95, exact agreement after
normalisation essentially never happens, so this method makes A09 and A10 degenerate
(always abstain) for long-form generation. This is an engineering observation, not a
quality result. The owner decided on 2026-12-12 to keep this method as the versioned baseline for A09 and
A10 and to treat a better method as an open Phase 4 improvement task (decision log O25):
for example a short-answer extraction step or a semantic-equivalence clustering method
validated against human judgements, added under a new method name and reported
alongside this baseline.

## Cost accounting

Every `ActionOutcome` carries the deployment cost: number of generations, input and
output tokens and generation seconds summed over **all** constituent samples, plus
aggregation time (`execution_mode: sequential_batch_1`). A10 is charged five
generations even when some were cache hits in a given session. Research execution
cost (what was actually executed in each session, and cache hits) is logged separately
in the run's sessions. Sequential batch-1 timing is not a model of batched or parallel
sampling; five samples are not assumed to cost exactly five times one.

## Termination

`eos` (an EOS token from the checkpoint's own list, e.g. Qwen `<|im_end|>` and
`<|endoftext|>`) or `max_new_tokens`. Completion status: `completed` (EOS, non-empty),
`incomplete_max_tokens` (hit the limit; not classified as wrong) or `empty`.
`generated_tokens` counts the terminating EOS token. Prompts are never truncated: a
prompt that leaves less than `max_new_tokens` of the context limit fails with
`context_overflow`. Other failures: `out_of_memory`, `model_error`, `invalid_output`;
an interruption saves state and exits 130.
