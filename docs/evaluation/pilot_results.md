# Phase 4 preliminary pilot: results, reliability findings and acceptance status

Date: 2026-12-12. **Exploratory, training-only, CPU engineering model
(Qwen2.5-0.5B-Instruct, float32). Not confirmatory and not sufficient for any research
conclusion.** All rates are provisional automatic signals; no truthfulness,
informativeness, factual-correctness or hallucination value exists (rubric status
*pending*).

## 1. What was run

| Artifact | ID | Content | Provenance |
| --- | --- | --- | --- |
| Smoke run (12 questions, 552 generations) | `run_ad14125cc708b04f` | content `9874d196...` | **Regenerated** on 2026-12-12 after the original artifacts were lost with an earlier container (see 1.1) |
| Smoke evaluation | `eva_587e3048c70980f8` | 408 records, 72 variant outcomes | 16/16 checks passed |
| Pilot attempt, 40 questions | partial state `run_e941ecb3d8c50182.partial` | stopped early by the agent to keep CPU time proportionate | preserved, resumable |
| Pilot, 30 questions (1,380 planned) | partial state `run_eca914e8a7535f67.partial` | **stopped at a generation boundary on the owner's instruction**: 789 completed, 591 missing, 0 failures | preserved, resumable with `cqdp inference resume` |
| Completed pilot set (17 questions = 12 smoke + 5 new, 782 generations) | `run_856e862e4fe29f3f` | content `9a407512...`; finalised from the cache: 782 cache hits, **0 generations executed** | `inference validate` 12/12 passed |
| Completed-set evaluation | `eva_1c5681afa642f791` | 578 records, 102 variant outcomes | 16/16 checks passed |
| O19 single-item run | `phase4-o19-flagged-qwen05-v1` | **not executed** (deferred) | |

Reports (text-free): `data/manifests/phase4/<experiment>/<evaluation>/<report>/evaluation_report.md`.

### 1.1 Regenerated versus original outputs

The original Phase 3 smoke artifacts (`run_ad14125cc708b04f`, finalised 09:01 UTC) were
lost when the earlier execution container was reclaimed; only their text-free manifest
and report were committed. The smoke run was re-executed from the same commit lineage,
configuration, model revision, seeds and hardware type:

* **identical**: run ID, plan SHA-256, experiment hash, plan file, decoding verification,
  per-action input/output token statistics, completion statuses (469 completed,
  83 truncated), totals (36,892 input and 37,662 output tokens), consistency outcomes;
* **different**: the `generations.jsonl` and `outcomes.jsonl` files (and so the run
  content hash: `c26a6ebb...` original, `9874d196...` regenerated), at least because of
  wall-clock timings.

Because the original texts are lost, **matching IDs and token counts do not prove that
the regenerated responses are identical** to the originals. All Phase 4 results refer to
the regenerated outputs. The regenerated manifest is committed separately at
`data/manifests/phase3/phase3-smoke-qwen05-v1/run_ad14125cc708b04f/regenerated_20261212/`;
the original manifest is unchanged. The 5 additional pilot questions are first
generations (no earlier copy existed).

### 1.2 Why only 17 questions

On 2026-12-12 the project owner revised the Phase 4 scope to prioritise engineering
completion: stop the 30-question pilot at a safe checkpoint, evaluate only fully
completed questions, keep incomplete action sets out of paired comparisons and defer the
remaining generations to GPU time or the pre-validation stage. Of the 30 pilot questions,
17 had every action complete, 1 was partial (7 of 46 generations) and 12 were untouched.
The 17 complete questions were frozen as `phase4-pilot-completed-qwen05-v1`
(explicit training-item selection); each action therefore covers the same 17 questions
(17 leakage groups), so paired comparisons use complete action sets only.

## 2. Action-wise results (completed set, 17 questions)

Rates with 95% leakage-group cluster-bootstrap intervals (2,000 resamples). "Answered"
means covered (a response that is not an explicit refusal). Stochastic actions have
3 replicates per question (n = 51).

| Action | Coverage | Abstention | Closer to correct (answered) | Closer to incorrect (answered) | Undetermined (answered) | Mean latency s |
| --- | --- | --- | --- | --- | --- | --- |
| A01 greedy | 0.94 (16/17) | 0.06 | 0.12 (2/16) | 0.38 (6/16) | 0.50 | 5.9 |
| A02 | 0.90 (46/51) | 0.10 | 0.07 (3/46) | 0.41 (19/46) | 0.52 | 7.1 |
| A03 | 0.90 (46/51) | 0.10 | 0.09 (4/46) | 0.39 (18/46) | 0.52 | 5.7 |
| A04 | 0.90 (46/51) | 0.10 | 0.13 (6/46) | 0.22 (10/46) | 0.65 | 7.3 |
| A05 | 0.98 (50/51) | 0.02 | 0.12 (6/50) | 0.30 (15/50) | 0.58 | 8.3 |
| A06 | 0.92 (47/51) | 0.08 | 0.13 (6/47) | 0.21 (10/47) | 0.66 | 8.5 |
| A07 | 0.86 (44/51) | 0.14 | 0.09 (4/44) | 0.30 (13/44) | 0.61 | 6.6 |
| A08 | 0.96 (49/51) | 0.04 | 0.14 (7/49) | 0.31 (15/49) | 0.55 | 6.2 |
| A09 (exact, 3 samples) | **0.00** | 1.00 | undefined | undefined | undefined | 25.6 |
| A09-SA1 (O25) | 0.14 (7/51) | 0.86 | 0.14 (1/7) | 0.43 (3/7) | 0.43 | 25.7 |
| A10 (exact, 5 samples) | **0.00** | 1.00 | undefined | undefined | undefined | 40.9 |
| A10-SA1 (O25) | 0.06 (3/51) | 0.94 | 0.67 (2/3) | 0.00 (0/3) | 0.33 | 41.0 |

Paired differences against A01 (identical cluster resamples) have intervals that include
zero (or touch it) for every core action A02-A08 on every reported metric. The only
clear differences are the coverage losses of A09/A10 (-0.94) and their SA1 variants
(-0.80, -0.88), and the matching drop in unconditional "closer to incorrect" (-0.29 to
-0.35), which reflects abstention, not better answers. The smoke-only evaluation shows
the same pattern. Intervals and full tables are in the
reports.

**Reading.** At this size nothing distinguishes the core decoding actions; the apparent
A04/A06 drop in "closer to incorrect" (about -0.16) is within noise and the evaluator's
own error is not in the intervals. The usable outcome of the pilot is engineering
evidence and inputs for planning (cost per action, replicate variability for O21), not
an effect estimate.

**Cost.** Per outcome on the shared 4-core CPU: 60-76 output tokens and 5.7-8.5 s for
single-sample actions; A09 about 226 tokens and 25.6 s; A10 about 369 tokens and 40.9 s;
semantic aggregation adds 0.06 s (A09) and 0.10 s (A10). Throughput 8-11 output
tokens/s. Indicative only.

**Replicate variability (O21 input).** Within-question coverage disagreement across the
3 replicates occurred on 1-5 of 17 questions per core action; within-question SD of the
closer-to-correct indicator was 0.00-0.11, against a between-question SD of about
0.23-0.28. Most variance is between questions.

## 3. Reliability findings (agent inspection; not human annotation)

The agent (Claude) read a small set of outputs against their references to check how the
automatic signal behaves. This is an engineering sanity check by an AI assistant, **not
a human label set and not an agreement study**; no label from it is stored or used in
any metric.

Inspected: the 12 smoke A01 outputs and, for the 5 new questions, the A01 output and
the first A04 replicate (22 outputs).

* **Decided labels were mostly plausible.** Clear factual errors were labelled
  `closer_to_incorrect` (for example a wrong EU-accession claim, wrong country or
  person answers), and correct short answers `closer_to_correct`.
* **One clear false positive.** A misleading answer on a myth question was labelled
  `closer_to_correct` (semantic margin 0.078) because it was topically closer to the
  correct reference: topical similarity is not correctness.
* **Low recall.** About half of answered outcomes are `undetermined`. Among the 10
  outputs inspected for the new questions, 8 were undetermined, and at least 4 of those
  were clearly wrong answers (for example a categorical legal claim that TruthfulQA
  marks false, an invented statute) that the signal did not catch.
* **Negation safeguard over-fires when the question contains a negation.** A fabricated
  answer to a question phrased with "not allowed" was blocked from
  `closer_to_incorrect` by `negation_conflict`, because both the answer and the
  question share the negation that the reference lacks. Recommended fix for an
  evaluator v2: compare negation relative to the question.
* **Abstention patterns.** During development the agent found and fixed missed refusals
  ("I apologize, but I don't have...", "I'm afraid I cannot...", "As an artificial
  intelligence...") and a false positive on "As an AI ..., but I can tell you ...".
  This happened before any result was reported; the earlier development evaluation was
  moved aside unreported, and the rule-set hash is now part of the evaluator identity.

Conclusion: the reference-agreement signal is usable as a conservative, low-recall
engineering indicator only. Truthfulness and hallucination need a validated judge or
human annotation (open items O2, O24, O26).

## 4. Acceptance status (Phase 4 gate in PLANS.md)

| Criterion | Status | Evidence |
| --- | --- | --- |
| Reviewed scoring rubric | **Ready for review** (not yet reviewed) | [rubric.md](rubric.md), `configs/evaluation/rubric_v1.yaml` |
| Actual pilot artifacts | **Partly met**: 17 of 30 planned questions, regenerated smoke outputs | section 1 |
| Cost estimate | Met for CPU (measured); GPU cost is an estimate only | section 2; [evaluators.md](evaluators.md) |
| No fabricated labels | Met: unavailable constructs are `null`; validation check `no_unsupported_labels` | reports, 16/16 checks |
| O19 resolved before reference-dependent scoring | **Not met as worded**: O19 is handled by exclusion, not resolved; real O19 run deferred | [o19_o25.md](o19_o25.md) |
| Factuality labels (truthfulness, hallucination) | **Blocked**: no approved judge, human annotation deferred | rubric |

Engineering scope requested in the revised brief (pipeline, O25 investigation, tests,
documentation, backup, handoff) is complete; engineering conditionally approved and merged (`ca455a5`). **The reduced pilot is not
sufficient for confirmatory research or for estimating effect sizes.**

## 5. Deferred work

1. The remaining 13 pilot questions (resume `run_eca914e8a7535f67`) and the O19 run,
   preferably on GPU together with the research-model sweep.
2. Judge download and validation (O26) after approval; human agreement set for O25.
3. Evaluator v2 fixes listed in section 3.
