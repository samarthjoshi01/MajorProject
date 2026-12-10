# CQDP research specification
Status: starter interpretation of September 2026 source documents; implementation decisions remain subject to review.

## Source documents
- `docs/source/CQDP_Research_Proposal.pdf`: primary scientific design, especially sections 3–11.
- `docs/source/CQDP_Major_Project_Synopsis.pdf`: university scope and expected deliverables, especially sections 3–6.
- `docs/source/CQDP_Evaluator_Viva_Study_Guide.pdf`: background and viva explanations.

## Research question
Do controlled linguistic properties of a query change the hallucination, usefulness and compute trade-offs of decoding actions, and can a lightweight controller exploit those interactions for unseen queries without retraining the generator?

## Contribution boundary
Query-risk prediction, adaptive temperature, adaptive decoding and inference-time factuality control already have prior art. The intended contribution is controlled query–decoding interaction analysis, a learned response surface and a constrained selector. Novelty requires a refreshed literature audit; improvement requires measured results. Negative results are valid.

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
- Test transfer to unseen distributions and the incremental value of interpretable features. The proposal and synopsis frame H4 somewhat differently; reconcile with mentor before freezing hypotheses.

## Candidate benchmarks and actions
TruthfulQA is proposed as primary; TriviaQA/NQ-Open for factual QA and transfer. HaluEval, AuthenHallu and TRIVIA+ are candidate later tests only if their task structure and licensing fit. Start with greedy and temperatures 0.2, 0.5, 0.8, with nucleus/min-p variants later. Exact model checkpoints, evaluator rubrics, sample sizes, thresholds, seeds and budgets are not yet approved.

## Deliverables
Versioned data manifests, feature and intervention modules, inference/evaluation harness, interaction analysis, learned surrogates, policy, baseline comparisons, reproducible tables/plots and paper/report. UI is optional downstream engineering, not evidence of novelty.
