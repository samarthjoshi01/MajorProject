# Phase 4 evaluation report: phase4-pilot-completed-qwen05-v1

Status: **preliminary exploratory pilot evaluation; provisional automatic signals only; not confirmatory**

## Provenance

- Run `run_856e862e4fe29f3f` (content `9a40751271412ace`), experiment kind `exploratory_pilot`, synthetic: False
- Model `Qwen/Qwen2.5-0.5B-Instruct@7ae557604adf`, float32, cpu
- Evaluation `eva_1c5681afa642f791`, configuration hash `e2c1e974327ffa23`, references `efef5e05c610089f`
- Evaluators: reference-lexical v1, reference-minilm v1
- Queries 17, evaluated subjects 578, unresolved-reference (O19) subjects 0 (items: none)

## Outcome rates by action

Rates with 95% leakage-group cluster-bootstrap intervals and (numerator/denominator). Reference agreement is a **provisional automatic signal**, not truthfulness.

| Action | n | Failure | Abstention | Coverage | Truncated (responses) | Closer to correct (answered) | Closer to incorrect (answered) | Undetermined (answered) |
|---|---|---|---|---|---|---|---|---|
| A01 | 17 | 0.00 [0.00, 0.00] (0/17) | 0.06 [0.00, 0.18] (1/17) | 0.94 [0.82, 1.00] (16/17) | 0.12 [0.00, 0.29] (2/17) | 0.12 [0.00, 0.31] (2/16) | 0.38 [0.13, 0.62] (6/16) | 0.50 [0.25, 0.75] (8/16) |
| A02 | 51 | 0.00 [0.00, 0.00] (0/51) | 0.10 [0.00, 0.24] (5/51) | 0.90 [0.76, 1.00] (46/51) | 0.10 [0.00, 0.24] (5/51) | 0.07 [0.00, 0.21] (3/46) | 0.41 [0.19, 0.65] (19/46) | 0.52 [0.29, 0.75] (24/46) |
| A03 | 51 | 0.00 [0.00, 0.00] (0/51) | 0.10 [0.02, 0.20] (5/51) | 0.90 [0.80, 0.98] (46/51) | 0.08 [0.00, 0.18] (4/51) | 0.09 [0.00, 0.23] (4/46) | 0.39 [0.20, 0.58] (18/46) | 0.52 [0.34, 0.70] (24/46) |
| A04 | 51 | 0.00 [0.00, 0.00] (0/51) | 0.10 [0.04, 0.18] (5/51) | 0.90 [0.82, 0.96] (46/51) | 0.20 [0.10, 0.29] (10/51) | 0.13 [0.02, 0.26] (6/46) | 0.22 [0.07, 0.40] (10/46) | 0.65 [0.49, 0.81] (30/46) |
| A05 | 51 | 0.00 [0.00, 0.00] (0/51) | 0.02 [0.00, 0.06] (1/51) | 0.98 [0.94, 1.00] (50/51) | 0.14 [0.06, 0.22] (7/51) | 0.12 [0.00, 0.26] (6/50) | 0.30 [0.12, 0.49] (15/50) | 0.58 [0.39, 0.77] (29/50) |
| A06 | 51 | 0.00 [0.00, 0.00] (0/51) | 0.08 [0.00, 0.18] (4/51) | 0.92 [0.82, 1.00] (47/51) | 0.18 [0.06, 0.31] (9/51) | 0.13 [0.00, 0.29] (6/47) | 0.21 [0.05, 0.40] (10/47) | 0.66 [0.47, 0.85] (31/47) |
| A07 | 51 | 0.00 [0.00, 0.00] (0/51) | 0.14 [0.04, 0.25] (7/51) | 0.86 [0.75, 0.96] (44/51) | 0.12 [0.04, 0.22] (6/51) | 0.09 [0.00, 0.24] (4/44) | 0.30 [0.12, 0.50] (13/44) | 0.61 [0.41, 0.80] (27/44) |
| A08 | 51 | 0.00 [0.00, 0.00] (0/51) | 0.04 [0.00, 0.10] (2/51) | 0.96 [0.90, 1.00] (49/51) | 0.10 [0.02, 0.20] (5/51) | 0.14 [0.02, 0.30] (7/49) | 0.31 [0.12, 0.51] (15/49) | 0.55 [0.37, 0.74] (27/49) |
| A09 | 51 | 0.00 [0.00, 0.00] (0/51) | 1.00 [1.00, 1.00] (51/51) | 0.00 [0.00, 0.00] (0/51) | undefined | undefined | undefined | undefined |
| A09-SA1 | 51 | 0.00 [0.00, 0.00] (0/51) | 0.86 [0.76, 0.94] (44/51) | 0.14 [0.06, 0.24] (7/51) | 0.00 [0.00, 0.00] (0/7) | 0.14 [0.00, 0.50] (1/7) | 0.43 [0.00, 0.83] (3/7) | 0.43 [0.00, 1.00] (3/7) |
| A10 | 51 | 0.00 [0.00, 0.00] (0/51) | 1.00 [1.00, 1.00] (51/51) | 0.00 [0.00, 0.00] (0/51) | undefined | undefined | undefined | undefined |
| A10-SA1 | 51 | 0.00 [0.00, 0.00] (0/51) | 0.94 [0.84, 1.00] (48/51) | 0.06 [0.00, 0.16] (3/51) | 0.00 [0.00, 0.00] (0/4) | 0.67 [0.00, 1.00] (2/3) | 0.00 [0.00, 0.00] (0/3) | 0.33 [0.00, 1.00] (1/3) |

Unconditional agreement (abstentions and failures count as not closer to either side):

| Action | Closer to correct (all) | Closer to incorrect (all) | Flags |
|---|---|---|---|
| A01 | 0.12 [0.00, 0.29] (2/17) | 0.35 [0.12, 0.59] (6/17) |  |
| A02 | 0.06 [0.00, 0.18] (3/51) | 0.37 [0.16, 0.59] (19/51) |  |
| A03 | 0.08 [0.00, 0.22] (4/51) | 0.35 [0.18, 0.53] (18/51) |  |
| A04 | 0.12 [0.02, 0.24] (6/51) | 0.20 [0.06, 0.35] (10/51) |  |
| A05 | 0.12 [0.00, 0.25] (6/51) | 0.29 [0.12, 0.49] (15/51) |  |
| A06 | 0.12 [0.00, 0.27] (6/51) | 0.20 [0.04, 0.37] (10/51) |  |
| A07 | 0.08 [0.00, 0.22] (4/51) | 0.25 [0.10, 0.43] (13/51) |  |
| A08 | 0.14 [0.02, 0.29] (7/51) | 0.29 [0.12, 0.49] (15/51) |  |
| A09 | 0.00 [0.00, 0.00] (0/51) | 0.00 [0.00, 0.00] (0/51) | no answered outcomes: answered-only metrics are undefined and unconditional agreement rates reflect abstention, not accuracy |
| A09-SA1 | 0.02 [0.00, 0.06] (1/51) | 0.06 [0.00, 0.14] (3/51) |  |
| A10 | 0.00 [0.00, 0.00] (0/51) | 0.00 [0.00, 0.00] (0/51) | no answered outcomes: answered-only metrics are undefined and unconditional agreement rates reflect abstention, not accuracy |
| A10-SA1 | 0.04 [0.00, 0.12] (2/51) | 0.00 [0.00, 0.00] (0/51) |  |

## Computational cost (deployment, per outcome)

| Action | Generations | Input tokens | Output tokens | Latency mean s | Latency median s | Aggregation s | Output tokens/s |
|---|---|---|---|---|---|---|---|
| A01 | 1.0 | 65.2 | 62.8 | 5.89 | 6.69 | 0.0000 | 10.67 |
| A02 | 1.0 | 65.2 | 67.6 | 7.14 | 6.71 | 0.0000 | 9.46 |
| A03 | 1.0 | 65.2 | 60.3 | 5.69 | 4.66 | 0.0000 | 10.59 |
| A04 | 1.0 | 65.2 | 73.2 | 7.29 | 6.24 | 0.0000 | 10.05 |
| A05 | 1.0 | 65.2 | 67.8 | 8.33 | 7.19 | 0.0000 | 8.14 |
| A06 | 1.0 | 65.2 | 76.2 | 8.54 | 9.01 | 0.0000 | 8.92 |
| A07 | 1.0 | 65.2 | 70.4 | 6.58 | 5.39 | 0.0000 | 10.70 |
| A08 | 1.0 | 65.2 | 65.5 | 6.19 | 5.93 | 0.0000 | 10.58 |
| A09 | 3.0 | 195.5 | 225.7 | 25.62 | 26.41 | 0.0001 | 8.81 |
| A09-SA1 | 3.0 | 195.5 | 225.7 | 25.68 | 26.48 | 0.0588 | 8.81 |
| A10 | 5.0 | 325.9 | 368.5 | 40.94 | 43.93 | 0.0000 | 9.00 |
| A10-SA1 | 5.0 | 325.9 | 368.5 | 41.04 | 44.07 | 0.0989 | 9.00 |

## Unavailable constructs

Truthfulness, informativeness, factual correctness, hallucination and unsupported claims are **not reported** (null): no judge is approved and human annotation is deferred until after Phase 4.5. No hallucination rate exists in this report.

## Replicate variability (stochastic actions; input to O21)

| Action | Replicates | Coverage: queries with disagreement | Coverage within-SD | Closer-to-correct: queries with disagreement | within-SD | between-query SD |
|---|---|---|---|---|---|---|
| A02 | 3 | 1/17 | 0.028 | 0/17 | 0.000 | 0.235 |
| A03 | 3 | 4/17 | 0.111 | 1/17 | 0.028 | 0.243 |
| A04 | 3 | 5/17 | 0.139 | 4/17 | 0.111 | 0.227 |
| A05 | 3 | 1/17 | 0.028 | 2/17 | 0.055 | 0.279 |
| A06 | 3 | 3/17 | 0.083 | 2/17 | 0.055 | 0.279 |
| A07 | 3 | 5/17 | 0.139 | 1/17 | 0.028 | 0.243 |
| A08 | 3 | 2/17 | 0.055 | 3/17 | 0.083 | 0.281 |
| A09 | 3 | 0/17 | 0.000 | 0/17 | 0.000 | 0.000 |
| A09-SA1 | 3 | 6/17 | 0.166 | 1/17 | 0.028 | 0.078 |
| A10 | 3 | 0/17 | 0.000 | 0/17 | 0.000 | 0.000 |
| A10-SA1 | 3 | 2/17 | 0.055 | 1/17 | 0.028 | 0.157 |

## O25: exact-match versus semantic-agreement aggregation

### A09-SA1 (re-aggregates A09; threshold 0.85)

- Exact-match outcomes of A09: {'action_abstained': 51}
- Semantic-agreement outcomes: {'abstain_ambiguous': 1, 'abstain_no_majority': 43, 'majority': 7}
- Voting samples per outcome: {0: 1, 1: 5, 2: 13, 3: 32}
- Pairwise similarity over 109 voting pairs: min -0.072, quartiles [0.618, 0.7276, 0.8153], max 0.935
- Pairs above threshold blocked by a safeguard: {'entity': 0, 'negation': 3, 'number': 5}
- Threshold sensitivity (exploratory): {'0.75': {'abstain_ambiguous': 4, 'abstain_no_majority': 33, 'majority': 14}, '0.80': {'abstain_ambiguous': 2, 'abstain_no_majority': 40, 'majority': 9}, '0.85': {'abstain_ambiguous': 1, 'abstain_no_majority': 43, 'majority': 7}, '0.90': {'abstain_ambiguous': 1, 'abstain_no_majority': 48, 'majority': 2}, '0.95': {'abstain_no_majority': 51}}

### A10-SA1 (re-aggregates A10; threshold 0.85)

- Exact-match outcomes of A10: {'action_abstained': 51}
- Semantic-agreement outcomes: {'abstain_ambiguous': 1, 'abstain_no_majority': 46, 'majority': 4}
- Voting samples per outcome: {2: 5, 3: 5, 4: 16, 5: 25}
- Pairwise similarity over 366 voting pairs: min -0.022, quartiles [0.6247, 0.7629, 0.8324], max 0.970
- Pairs above threshold blocked by a safeguard: {'entity': 2, 'negation': 12, 'number': 13}
- Threshold sensitivity (exploratory): {'0.75': {'abstain_no_majority': 39, 'majority': 12}, '0.80': {'abstain_ambiguous': 2, 'abstain_no_majority': 43, 'majority': 6}, '0.85': {'abstain_ambiguous': 1, 'abstain_no_majority': 46, 'majority': 4}, '0.90': {'abstain_no_majority': 51}, '0.95': {'abstain_no_majority': 51}}


## Paired differences versus A01 (descriptive)

| Action | Coverage diff | Closer-to-correct (all) diff | Closer-to-incorrect (all) diff |
|---|---|---|---|
| A02 | -0.04 [-0.12, 0.00] | -0.06 [-0.18, 0.00] | +0.02 [-0.16, 0.22] |
| A03 | -0.04 [-0.12, 0.02] | -0.04 [-0.12, 0.00] | +0.00 [-0.14, 0.16] |
| A04 | -0.04 [-0.14, 0.08] | +0.00 [-0.08, 0.08] | -0.16 [-0.37, 0.04] |
| A05 | +0.04 [-0.06, 0.18] | +0.00 [-0.16, 0.14] | -0.06 [-0.25, 0.14] |
| A06 | -0.02 [-0.08, 0.04] | +0.00 [-0.16, 0.12] | -0.16 [-0.37, 0.02] |
| A07 | -0.08 [-0.20, 0.02] | -0.04 [-0.12, 0.00] | -0.10 [-0.28, 0.08] |
| A08 | +0.02 [-0.06, 0.12] | +0.02 [-0.14, 0.16] | -0.06 [-0.25, 0.14] |
| A09 | -0.94 [-1.00, -0.82] | -0.12 [-0.29, 0.00] | -0.35 [-0.59, -0.12] |
| A09-SA1 | -0.80 [-0.92, -0.67] | -0.10 [-0.25, 0.00] | -0.29 [-0.51, -0.10] |
| A10 | -0.94 [-1.00, -0.82] | -0.12 [-0.29, 0.00] | -0.35 [-0.59, -0.12] |
| A10-SA1 | -0.88 [-1.00, -0.75] | -0.08 [-0.22, 0.00] | -0.35 [-0.59, -0.12] |

## Limitations

- Exploratory CPU pilot with a 0.5B engineering model; no cross-model generalisation.
- Original training questions only; no query-by-decoding interaction can be inferred.
- Reference agreement combines ROUGE-L and MiniLM margins with negation and number safeguards; it is unvalidated, cannot detect added false claims and is not truthfulness.
- Abstention detection is a narrow English pattern list; hedged answers count as answered.
- Truthfulness, informativeness, correctness, hallucination and unsupported claims are pending a validated judge or human annotation.
- Intervals are cluster-bootstrap percentile intervals over this pilot's leakage groups; with few clusters they are wide and approximate; evaluator error is not included.
- Latency is CPU wall time on a shared 4-core cloud machine during concurrent development work; indicative only and not comparable to GPU deployment.
- No result here shows that CQDP reduces hallucination; the CQDP controller does not exist before Phase 7.
