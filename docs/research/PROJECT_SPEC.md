# CQDP research specification
Status: starter interpretation of September 2026 source documents; implementation decisions remain subject to review. Updated 2026-12-10 with the R10 literature-audit decisions (R10a in [docs/decisions/](../decisions/README.md)).

## Source documents
- `docs/source/CQDP_Research_Proposal.pdf`: primary scientific design, especially sections 3–11.
- `docs/source/CQDP_Major_Project_Synopsis.pdf`: university scope and expected deliverables, especially sections 3–6.
- `docs/source/CQDP_Evaluator_Viva_Study_Guide.pdf`: background and viva explanations.

The PDFs are kept unchanged and untracked. Six reference errors found in the proposal and synopsis are corrected in [reference_corrections.md](../literature/reference_corrections.md); use the corrected forms when citing.

## Research question
Do controlled linguistic properties of a query change the hallucination, usefulness and compute trade-offs of decoding actions, and can a lightweight controller exploit those interactions for unseen queries without retraining the generator?

## Contribution boundary
Query-risk prediction, adaptive temperature, adaptive decoding, per-prompt learned decoding selectors, feature-conditioned query rewriting and inference-time factuality control already have prior art (see the [R10 audit](../literature/r10_literature_audit_2026-12-10.md)). Following decision R10a.1, novelty claims are limited to **controlled, audited query–decoding interaction analysis** and **the incremental value of interpretable linguistic features**. Working claim, unproven until results and a final audit exist:

> We study how controlled, single-factor and human-audited changes to the linguistic form of factual questions alter the hallucination, quality and cost profile of standard decoding actions on frozen open-weight LLMs, and whether interpretable query features let a lightweight selector pick cheaper feasible actions better than text-embedding or query-agnostic selectors.

The learned response surface and constrained selector are applications of established methods. Do not write "first", "novel interaction study" or "not directly established" without "to our knowledge, as of the audit date". The initial R10 audit is complete but publication novelty is not established; the audit is re-run before the protocol freeze and before submission. Improvement requires measured results. Negative and null results are valid and planned for.

## Formal objective
For query q with features z(q), and allowed action a, learn R(q,a) = P(hallucination | z(q), a), Q(q,a) = E[quality | z(q), a], C(q,a) = E[cost | z(q), a]. Select the lowest predicted cost action subject to predicted risk <= epsilon, quality >= Q_min and cost <= B. If none is feasible, expose infeasibility and evaluate an explicit fallback separately. Predicted constraints are not guarantees.

## Planned pipeline
1. Collect factual QA with references and stable family IDs; split families.
2. Construct controlled variants and audit semantic preservation.
3. Extract interpretable linguistic features (length, complexity, negation, ambiguity/anaphora, grounding, answerability proxies, task type), with optional semantic embeddings for comparison.
4. Run standardized decoding sweeps on a frozen open-weight causal LLM and log actual outcomes.
5. Score correctness, factual errors, usefulness and resource cost; audit evaluator decisions.
6. Fit lightweight surrogate models for risk, quality and cost using development data; calibrate on separate families.
7. Choose actions using the constrained rule; compare against static, query-agnostic and feasible adaptive policies, plus ablations and oracle diagnostics.
8. Evaluate on unseen families, datasets and models; report uncertainty, failure cases, risk–coverage, regret and efficiency.

## Hypotheses to operationalize
- Query characteristics interact with decoding actions.
- Query-conditioned prediction/selection adds value beyond query-agnostic policy.
- At matched compute the controller improves the reliability–quality trade-off relative to strong fixed decoding.
- H4a: interpretable linguistic features add value beyond semantic embeddings. H4b: benefits persist under cross-dataset and cross-model shift. The proposal and synopsis framed H4 differently; both are kept as separate hypotheses (R10a.2).
- The query-by-decoding interaction may be small or null (prior work finds small temperature effects in the 0–1 range). The protocol plans for this (R10a.10).

## Candidate benchmarks and actions
TruthfulQA is the initial benchmark (implemented in Phase 1). TriviaQA is planned as a complementary benchmark before confirmatory experiments (R10a.3, open item O20); NQ-Open remains a transfer candidate. HaluEval, AuthenHallu (proposal reference 13, not 12) and TRIVIA+ (reference 10) are candidate later tests only if their task structure and licensing fit. Start with greedy and temperatures 0.2, 0.5, 0.8, with nucleus/min-p variants later. Exact model checkpoints, evaluator rubrics, sample sizes, thresholds, seeds and budgets are not yet approved.

## Deferred optional extensions
QueryBandits-style query rewriting as a baseline and LLM-generated linguistic features are deferred (R10a.6). Phase 2 operators and features stay deterministic and rule-based.

## Deliverables
Versioned data manifests, feature and intervention modules, inference/evaluation harness, interaction analysis, learned surrogates, policy, baseline comparisons, reproducible tables/plots and paper/report. UI is optional downstream engineering, not evidence of novelty.
