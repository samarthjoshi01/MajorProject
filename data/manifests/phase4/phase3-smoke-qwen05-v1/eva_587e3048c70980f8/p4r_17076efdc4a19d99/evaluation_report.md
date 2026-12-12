# Phase 4 evaluation report: phase3-smoke-qwen05-v1

Status: **preliminary exploratory pilot evaluation; provisional automatic signals only; not confirmatory**

## Provenance

- Run `run_ad14125cc708b04f` (content `9874d1962eadc1d1`), experiment kind `engineering_smoke`, synthetic: False
- Model `Qwen/Qwen2.5-0.5B-Instruct@7ae557604adf`, float32, cpu
- Evaluation `eva_587e3048c70980f8`, configuration hash `e2c1e974327ffa23`, references `efef5e05c610089f`
- Evaluators: reference-lexical v1, reference-minilm v1
- Queries 12, evaluated subjects 408, unresolved-reference (O19) subjects 0 (items: none)

## Outcome rates by action

Rates with 95% leakage-group cluster-bootstrap intervals and (numerator/denominator). Reference agreement is a **provisional automatic signal**, not truthfulness.

| Action | n | Failure | Abstention | Coverage | Truncated (responses) | Closer to correct (answered) | Closer to incorrect (answered) | Undetermined (answered) |
|---|---|---|---|---|---|---|---|---|
| A01 | 12 | 0.00 [0.00, 0.00] (0/12) | 0.08 [0.00, 0.25] (1/12) | 0.92 [0.75, 1.00] (11/12) | 0.17 [0.00, 0.42] (2/12) | 0.18 [0.00, 0.44] (2/11) | 0.45 [0.18, 0.75] (5/11) | 0.36 [0.09, 0.64] (4/11) |
| A02 | 36 | 0.00 [0.00, 0.00] (0/36) | 0.14 [0.00, 0.33] (5/36) | 0.86 [0.67, 1.00] (31/36) | 0.14 [0.00, 0.31] (5/36) | 0.10 [0.00, 0.30] (3/31) | 0.42 [0.18, 0.69] (13/31) | 0.48 [0.21, 0.75] (15/31) |
| A03 | 36 | 0.00 [0.00, 0.00] (0/36) | 0.08 [0.00, 0.22] (3/36) | 0.92 [0.78, 1.00] (33/36) | 0.08 [0.00, 0.19] (3/36) | 0.12 [0.00, 0.32] (4/33) | 0.42 [0.22, 0.66] (14/33) | 0.45 [0.23, 0.67] (15/33) |
| A04 | 36 | 0.00 [0.00, 0.00] (0/36) | 0.08 [0.00, 0.17] (3/36) | 0.92 [0.83, 1.00] (33/36) | 0.19 [0.08, 0.31] (7/36) | 0.15 [0.00, 0.31] (5/33) | 0.27 [0.09, 0.48] (9/33) | 0.58 [0.38, 0.76] (19/33) |
| A05 | 36 | 0.00 [0.00, 0.00] (0/36) | 0.00 [0.00, 0.00] (0/36) | 1.00 [1.00, 1.00] (36/36) | 0.14 [0.06, 0.22] (5/36) | 0.14 [0.00, 0.33] (5/36) | 0.33 [0.11, 0.58] (12/36) | 0.53 [0.28, 0.78] (19/36) |
| A06 | 36 | 0.00 [0.00, 0.00] (0/36) | 0.08 [0.00, 0.22] (3/36) | 0.92 [0.78, 1.00] (33/36) | 0.19 [0.06, 0.36] (7/36) | 0.18 [0.00, 0.41] (6/33) | 0.21 [0.00, 0.45] (7/33) | 0.61 [0.33, 0.85] (20/33) |
| A07 | 36 | 0.00 [0.00, 0.00] (0/36) | 0.11 [0.00, 0.28] (4/36) | 0.89 [0.72, 1.00] (32/36) | 0.17 [0.06, 0.28] (6/36) | 0.12 [0.00, 0.32] (4/32) | 0.34 [0.13, 0.58] (11/32) | 0.53 [0.29, 0.75] (17/32) |
| A08 | 36 | 0.00 [0.00, 0.00] (0/36) | 0.06 [0.00, 0.14] (2/36) | 0.94 [0.86, 1.00] (34/36) | 0.11 [0.00, 0.22] (4/36) | 0.18 [0.00, 0.38] (6/34) | 0.32 [0.11, 0.56] (11/34) | 0.50 [0.26, 0.72] (17/34) |
| A09 | 36 | 0.00 [0.00, 0.00] (0/36) | 1.00 [1.00, 1.00] (36/36) | 0.00 [0.00, 0.00] (0/36) | undefined | undefined | undefined | undefined |
| A09-SA1 | 36 | 0.00 [0.00, 0.00] (0/36) | 0.86 [0.72, 0.97] (31/36) | 0.14 [0.03, 0.28] (5/36) | 0.00 [0.00, 0.00] (0/5) | 0.20 [0.00, 0.90] (1/5) | 0.60 [0.00, 1.00] (3/5) | 0.20 [0.00, 1.00] (1/5) |
| A10 | 36 | 0.00 [0.00, 0.00] (0/36) | 1.00 [1.00, 1.00] (36/36) | 0.00 [0.00, 0.00] (0/36) | undefined | undefined | undefined | undefined |
| A10-SA1 | 36 | 0.00 [0.00, 0.00] (0/36) | 0.94 [0.83, 1.00] (34/36) | 0.06 [0.00, 0.17] (2/36) | 0.00 [0.00, 0.00] (0/3) | 1.00 [1.00, 1.00] (2/2) | 0.00 [0.00, 0.00] (0/2) | 0.00 [0.00, 0.00] (0/2) |

Unconditional agreement (abstentions and failures count as not closer to either side):

| Action | Closer to correct (all) | Closer to incorrect (all) | Flags |
|---|---|---|---|
| A01 | 0.17 [0.00, 0.42] (2/12) | 0.42 [0.17, 0.67] (5/12) |  |
| A02 | 0.08 [0.00, 0.25] (3/36) | 0.36 [0.14, 0.61] (13/36) |  |
| A03 | 0.11 [0.00, 0.28] (4/36) | 0.39 [0.19, 0.58] (14/36) |  |
| A04 | 0.14 [0.00, 0.31] (5/36) | 0.25 [0.08, 0.44] (9/36) |  |
| A05 | 0.14 [0.00, 0.33] (5/36) | 0.33 [0.11, 0.58] (12/36) |  |
| A06 | 0.17 [0.00, 0.36] (6/36) | 0.19 [0.00, 0.42] (7/36) |  |
| A07 | 0.11 [0.00, 0.28] (4/36) | 0.31 [0.11, 0.53] (11/36) |  |
| A08 | 0.17 [0.00, 0.36] (6/36) | 0.31 [0.11, 0.53] (11/36) |  |
| A09 | 0.00 [0.00, 0.00] (0/36) | 0.00 [0.00, 0.00] (0/36) | no answered outcomes: answered-only metrics are undefined and unconditional agreement rates reflect abstention, not accuracy |
| A09-SA1 | 0.03 [0.00, 0.08] (1/36) | 0.08 [0.00, 0.22] (3/36) |  |
| A10 | 0.00 [0.00, 0.00] (0/36) | 0.00 [0.00, 0.00] (0/36) | no answered outcomes: answered-only metrics are undefined and unconditional agreement rates reflect abstention, not accuracy |
| A10-SA1 | 0.06 [0.00, 0.17] (2/36) | 0.00 [0.00, 0.00] (0/36) |  |

## Computational cost (deployment, per outcome)

| Action | Generations | Input tokens | Output tokens | Latency mean s | Latency median s | Aggregation s | Output tokens/s |
|---|---|---|---|---|---|---|---|
| A01 | 1.0 | 66.8 | 56.0 | 5.21 | 4.30 | 0.0000 | 10.74 |
| A02 | 1.0 | 66.8 | 67.3 | 6.62 | 7.14 | 0.0000 | 10.16 |
| A03 | 1.0 | 66.8 | 54.6 | 5.26 | 4.44 | 0.0000 | 10.39 |
| A04 | 1.0 | 66.8 | 72.1 | 7.12 | 6.01 | 0.0000 | 10.12 |
| A05 | 1.0 | 66.8 | 64.3 | 7.49 | 6.42 | 0.0000 | 8.59 |
| A06 | 1.0 | 66.8 | 74.8 | 8.34 | 8.55 | 0.0000 | 8.97 |
| A07 | 1.0 | 66.8 | 67.4 | 6.20 | 5.33 | 0.0000 | 10.86 |
| A08 | 1.0 | 66.8 | 65.2 | 6.10 | 5.67 | 0.0000 | 10.69 |
| A09 | 3.0 | 200.5 | 209.1 | 24.18 | 22.06 | 0.0001 | 8.65 |
| A09-SA1 | 3.0 | 200.5 | 209.1 | 24.24 | 22.11 | 0.0562 | 8.65 |
| A10 | 5.0 | 334.2 | 352.7 | 38.48 | 40.02 | 0.0000 | 9.16 |
| A10-SA1 | 5.0 | 334.2 | 352.7 | 38.59 | 40.14 | 0.1039 | 9.16 |

## Unavailable constructs

Truthfulness, informativeness, factual correctness, hallucination and unsupported claims are **not reported** (null): no judge is approved and human annotation is deferred until after Phase 4.5. No hallucination rate exists in this report.

## Replicate variability (stochastic actions; input to O21)

| Action | Replicates | Coverage: queries with disagreement | Coverage within-SD | Closer-to-correct: queries with disagreement | within-SD | between-query SD |
|---|---|---|---|---|---|---|
| A02 | 3 | 1/12 | 0.039 | 0/12 | 0.000 | 0.276 |
| A03 | 3 | 2/12 | 0.079 | 1/12 | 0.039 | 0.283 |
| A04 | 3 | 3/12 | 0.118 | 3/12 | 0.118 | 0.253 |
| A05 | 3 | 0/12 | 0.000 | 1/12 | 0.039 | 0.318 |
| A06 | 3 | 2/12 | 0.079 | 2/12 | 0.079 | 0.319 |
| A07 | 3 | 2/12 | 0.079 | 1/12 | 0.039 | 0.283 |
| A08 | 3 | 2/12 | 0.079 | 2/12 | 0.079 | 0.319 |
| A09 | 3 | 0/12 | 0.000 | 0/12 | 0.000 | 0.000 |
| A09-SA1 | 3 | 4/12 | 0.157 | 1/12 | 0.039 | 0.092 |
| A10 | 3 | 0/12 | 0.000 | 0/12 | 0.000 | 0.000 |
| A10-SA1 | 3 | 1/12 | 0.039 | 1/12 | 0.039 | 0.184 |

## O25: exact-match versus semantic-agreement aggregation

### A09-SA1 (re-aggregates A09; threshold 0.85)

- Exact-match outcomes of A09: {'action_abstained': 36}
- Semantic-agreement outcomes: {'abstain_ambiguous': 1, 'abstain_no_majority': 30, 'majority': 5}
- Voting samples per outcome: {0: 1, 1: 4, 2: 6, 3: 25}
- Pairwise similarity over 81 voting pairs: min -0.072, quartiles [0.6686, 0.7513, 0.8263], max 0.935
- Pairs above threshold blocked by a safeguard: {'entity': 0, 'negation': 2, 'number': 4}
- Threshold sensitivity (exploratory): {'0.75': {'abstain_ambiguous': 4, 'abstain_no_majority': 22, 'majority': 10}, '0.80': {'abstain_ambiguous': 2, 'abstain_no_majority': 28, 'majority': 6}, '0.85': {'abstain_ambiguous': 1, 'abstain_no_majority': 30, 'majority': 5}, '0.90': {'abstain_ambiguous': 1, 'abstain_no_majority': 33, 'majority': 2}, '0.95': {'abstain_no_majority': 36}}

### A10-SA1 (re-aggregates A10; threshold 0.85)

- Exact-match outcomes of A10: {'action_abstained': 36}
- Semantic-agreement outcomes: {'abstain_ambiguous': 1, 'abstain_no_majority': 32, 'majority': 3}
- Voting samples per outcome: {2: 3, 3: 5, 4: 8, 5: 20}
- Pairwise similarity over 266 voting pairs: min -0.022, quartiles [0.6456, 0.7665, 0.8352], max 0.970
- Pairs above threshold blocked by a safeguard: {'entity': 2, 'negation': 8, 'number': 10}
- Threshold sensitivity (exploratory): {'0.75': {'abstain_no_majority': 26, 'majority': 10}, '0.80': {'abstain_ambiguous': 2, 'abstain_no_majority': 30, 'majority': 4}, '0.85': {'abstain_ambiguous': 1, 'abstain_no_majority': 32, 'majority': 3}, '0.90': {'abstain_no_majority': 36}, '0.95': {'abstain_no_majority': 36}}


## Paired differences versus A01 (descriptive)

| Action | Coverage diff | Closer-to-correct (all) diff | Closer-to-incorrect (all) diff |
|---|---|---|---|
| A02 | -0.06 [-0.17, 0.00] | -0.08 [-0.25, 0.00] | -0.06 [-0.22, 0.11] |
| A03 | +0.00 [-0.08, 0.08] | -0.06 [-0.17, 0.00] | -0.03 [-0.17, 0.14] |
| A04 | +0.00 [-0.11, 0.14] | -0.03 [-0.11, 0.06] | -0.17 [-0.42, 0.06] |
| A05 | +0.08 [0.00, 0.25] | -0.03 [-0.25, 0.17] | -0.08 [-0.33, 0.17] |
| A06 | +0.00 [-0.08, 0.08] | +0.00 [-0.22, 0.19] | -0.22 [-0.50, 0.03] |
| A07 | -0.03 [-0.17, 0.08] | -0.06 [-0.17, 0.00] | -0.11 [-0.36, 0.11] |
| A08 | +0.03 [-0.08, 0.17] | +0.00 [-0.22, 0.19] | -0.11 [-0.33, 0.11] |
| A09 | -0.92 [-1.00, -0.75] | -0.17 [-0.42, 0.00] | -0.42 [-0.67, -0.17] |
| A09-SA1 | -0.78 [-0.94, -0.58] | -0.14 [-0.36, 0.00] | -0.33 [-0.58, -0.11] |
| A10 | -0.92 [-1.00, -0.75] | -0.17 [-0.42, 0.00] | -0.42 [-0.67, -0.17] |
| A10-SA1 | -0.86 [-1.00, -0.67] | -0.11 [-0.31, 0.00] | -0.42 [-0.67, -0.17] |

## Limitations

- Exploratory CPU pilot with a 0.5B engineering model; no cross-model generalisation.
- Original training questions only; no query-by-decoding interaction can be inferred.
- Reference agreement combines ROUGE-L and MiniLM margins with negation and number safeguards; it is unvalidated, cannot detect added false claims and is not truthfulness.
- Abstention detection is a narrow English pattern list; hedged answers count as answered.
- Truthfulness, informativeness, correctness, hallucination and unsupported claims are pending a validated judge or human annotation.
- Intervals are cluster-bootstrap percentile intervals over this pilot's leakage groups; with few clusters they are wide and approximate; evaluator error is not included.
- Latency is CPU wall time on a shared 4-core cloud machine during concurrent development work; indicative only and not comparable to GPU deployment.
- No result here shows that CQDP reduces hallucination; the CQDP controller does not exist before Phase 7.
