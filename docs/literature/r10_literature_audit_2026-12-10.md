# CQDP literature audit and novelty validation (R10)

2026-12-10. Initial audit, accepted by the project owner on 2026-12-10 as an initial literature review (decision R10a in the [decision log](../decisions/README.md)). Publication novelty is not established. This file is the repository copy of the reviewed audit; its text is unchanged apart from this status line and one correction in the operator traceability table (MP01 is increase-only, per the Phase 2 closure decision D1). Reference corrections are applied in [reference_corrections.md](reference_corrections.md).

## Summary

Publication novelty for CQDP is not established, and this audit does not establish it. Every individual component of the design has verified prior art. What no source found here reports is a narrower combination: single-factor, rule-based, human-audited query interventions, crossed with a decoding-action grid on frozen open-weight models, scored jointly for hallucination, quality and cost, and then used to train a cheapest-feasible decoding selector.

Three lines of work set the bar the paper has to clear:

- **QueryBandits** (Cho, Watson et al., 2025 and 2026) already picks a per-query action from query linguistic features to reduce hallucination. Its rewrite arms SIMPLIFY and DISAMBIGUATE closely mirror MP01, MP03 and MP04, and TruthfulQA is one of its 13 datasets. Its actions are query rewrites, not decoding settings.
- **The Illusionist's Prompt** (Wang et al., 2025) rewrites TruthfulQA questions for syntactic complexity and synonym use, then measures hallucination under greedy and nucleus decoding. It reports similar increases under both, which is early evidence that query-by-decoding interactions may be small.
- **Learned per-prompt decoding selectors** exist: a contextual bandit over decoding configurations drawn from a 180-configuration pool, conditioned on a prompt embedding (Su et al., 2026) and a BERT-based per-prompt temperature selector (Li et al., 2025). A "query-conditioned decoding policy" is therefore not novel by itself; the open question is whether interpretable features add value over text embeddings (H4).

The five actions that matter most for Phase 2:

1. Cite the precedents listed per operator in the traceability section, and record in each operator spec what CQDP does differently.
2. Never describe the study as the first query-decoding interaction study. Use the narrower claim in the recommendations section and keep novelty marked unproven.
3. Treat a text-embedding decoding selector and the best fixed action tuned on training data as mandatory baselines.
4. Plan for small effects. Prior studies find temperature between 0 and 1 changes accuracy little, and single-sample actions cost almost the same, so the cost axis needs multi-sample or verification actions to mean anything.
5. Correct the six reference problems found in the proposal and synopsis before they reach a paper draft.

## Scope, method and evidence standard

The search ran on 10 December 2026 and covered about 60 searches across the seven areas in the prior-art section. Candidate papers came from web search; every reference in this doc was then checked against a primary page: the ACL Anthology, PMLR, ICLR, ICML or NeurIPS proceedings and virtual pages, arXiv abstract or HTML pages, or the publisher. The audit read the private proposal, synopsis and viva guide only to extract the claims being audited and quotes none of them.

Each reference carries one verification label:

- **Verified**: the primary page was opened and the title, authors, venue and the specific claim used here were checked on it.
- **Listed**: the primary venue page appeared in search results with matching title and venue, but was not opened. Only existence and venue are relied on.
- **Unverified**: existence or a detail could not be confirmed. These are collected in the last section.

Each CQDP claim is classed as one of four kinds, as the Phase 2 authorisation requires:

- **Existing method (E)**: the technique is in prior work and CQDP reuses it.
- **Engineering implementation (I)**: CQDP's own code and configuration of an existing technique.
- **Proposed scientific contribution (S)**: a finding or method the paper would put forward, which still needs results.
- **Unverified novelty claim (U)**: a statement that something has not been done before. This audit can lower confidence in such a claim but cannot prove it.

Limits of this audit: Google Scholar, Semantic Scholar and paywalled full texts were not queried directly. Many 2026 papers were read from abstracts or partial HTML only, and those limits are noted per entry. A literature search can find counter-examples to a novelty claim but cannot prove a gap exists.

## What CQDP claims, as audited

The proposal already disclaims novelty for query-risk modelling, dynamic temperature, adaptive decoding, lookahead detection and conformal factuality control. The audit therefore tests the claims that remain, plus the Phase 2 operators and features.

| ID | Claim (paraphrased) | Where stated | Kind |
|---|---|---|---|
| C1 | Controlled analysis of query-by-decoding interaction effects on hallucination and quality (H1) | Proposal sections 4 and 12; spec | S, with a U "not directly established" claim |
| C2 | A learned response surface: risk, quality and cost predicted from query features and decoding action | Proposal section 3; spec formal objective | E for the method, S for its application |
| C3 | Cheapest-feasible decoding selector under predicted risk, quality and budget constraints, with an explicit fallback | Proposal sections 3 and 6.5; spec | E for the method, S for its evaluation |
| C4 | One protocol that scores factuality, quality, compute and selective reliability together | Proposal section 12 | S |
| C5 | A controller attached to a frozen LLM without retraining | Proposal section 12 | I |
| C6 | Operators MP01 to MP04 (meaning-preserving) and MA01 to MA02 (meaning-altering) | Phase 2 authorisation, decision O4 | I |
| C7 | Explicit feature groups: length, syntax, lexical, negation, entity and reference, temporal, intent and answerability proxies, plus a frozen sentence embedding | Phase 2 authorisation, section 8 | I, built on E |
| C8 | Interpretable features beat a raw-text policy on unseen risk profiles (proposal H4) | Proposal section 5.2 | S |
| C9 | The benefit transfers across datasets and model families (synopsis H4) | Synopsis section 3.4 | S |

Two things in this list are worth stating plainly. The proposal and synopsis define H4 differently (C8 versus C9), which the spec already flags for reconciliation. And C1 is the only claim whose novelty rests on the study itself rather than on its results, so it carries most of the novelty risk.

## Prior art by area

Each area ends with what it means for CQDP. Venue and verification labels for every paper are in the reference list.

### Query-level linguistic risk

Query form is an established predictor of hallucination risk, but the evidence is correlational and largely from one model at one decoding setting.

- [Watson et al. 2026](https://aclanthology.org/2026.findings-eacl.251), Findings of EACL 2026, build a 22-dimension query feature vector and analyse 369,837 query-response pairs from 13 QA datasets, TruthfulQA included. The arXiv v1 text evaluates only GPT-4o (2024-08-06), at temperature 1.0 throughout. Hallucination is a proxy from six paraphrases scored by an LLM judge, fuzzy match and BLEU-1, and results are ordinal-regression associations. The authors say protective features "cannot be treated as causal toggles", and the abstract closes by "paving the way for guided query rewriting and future intervention studies".
- [Rawte et al. 2023](https://arxiv.org/abs/2309.11064) report that more formal and more concrete prompts go with less hallucination; readability results are mixed.
- [Ji et al. 2024](https://aclanthology.org/2024.blackboxnlp-1.6) predict hallucination risk from internal states on the query before generation, at 84.32% average accuracy across 15 generation tasks.
- [Kadavath et al. 2022](https://arxiv.org/abs/2207.05221) train P(IK), whether the model knows the answer, from the question alone. It transfers partly across tasks but calibrates poorly on new ones.
- [Mallen et al. 2023](https://arxiv.org/abs/2212.10511) show subject-entity popularity predicts when parametric memory fails.

For CQDP: risk as a function of the query at one fixed decoding setting is established. How that risk changes across decoding actions is the part not shown.

### Query-conditioned action selection

Picking a per-query inference action from query features is an established pattern, so CQDP's novelty cannot rest on the pattern.

- QueryBandits, [Cho et al. 2025](https://arxiv.org/abs/2508.16697) and the extended [Cho et al. 2026](https://arxiv.org/abs/2602.20332), come from the same group as Watson et al. A contextual Thompson-sampling bandit chooses one of five GPT-4o rewrite strategies (PARAPHRASE, SIMPLIFY, DISAMBIGUATE, EXPAND, CLARIFY TERMS) from a 17-dimension binary linguistic feature vector. The target is GPT-4o at temperature 0.2 on 13 QA benchmarks including TruthfulQA. It reports an 87.5% win rate over no rewrite and finds no single rewrite best for every query.
- [Adaptive-RAG](https://aclanthology.org/2024.naacl-long.389) trains a small LM to classify query complexity and select no retrieval, single-step or iterative retrieval.
- Mallen et al. 2023 retrieve only when entity popularity falls below a threshold tuned per relation type.
- [Hybrid LLM](https://iclr.cc/virtual/2024/poster/19625) routes each query to a small or large model by predicted difficulty, with a quality level tunable at test time.
- [BEST-Route](https://proceedings.mlr.press/v267/ding25d.html) chooses a model and a best-of-n sample count per query under quality thresholds.
- [Damani et al. 2025](https://arxiv.org/abs/2410.04707) predict per-input reward under a compute budget and route between cheap and expensive decoding procedures.
- [Snell et al. 2025](https://iclr.cc/virtual/2025/poster/31024) allocate test-time compute per prompt according to difficulty.
- [FrugalGPT](https://arxiv.org/abs/2305.05176) cascades LLMs under a cost budget.

For CQDP: QueryBandits is the closest single work. It shares the feature source, the hallucination target and the per-query selection idea; it differs in action type (rewrites), learning regime (online bandit), cost (not modelled) and models (closed GPT-4o).

### Adaptive and learned decoding

Learned per-prompt and per-token decoding control exists, including selectors that read the prompt text.

- [Su et al. 2026](https://arxiv.org/abs/2603.09065) learn a sequence-level contextual bandit over decoding configurations drawn from a 180-configuration pool (temperature 0.3 to 1.25, top-k, top-p, min-p), conditioned on a frozen-model prompt embedding and a sampling budget, plus a token-level POMDP over four temperatures. The LLM is frozen. Tasks are MATH and CodeContests on Qwen3-4B, with no factuality evaluation and no cost term in the reward. It appeared as an ICML 2026 workshop poster.
- [AutoDeco](https://arxiv.org/abs/2510.26697) adds heads that predict token-level temperature and top-p, and reports that the model follows instructions such as "generate with low randomness".
- [Dhuliawala et al. 2024](https://arxiv.org/abs/2411.09661) add a layer that selects temperature per token or per example, trained with Latent Preference Optimization.
- [Li et al. 2025, "Hot or Cold?"](https://arxiv.org/abs/2506.07295) sweep temperature 0 to 2 across six abilities and 1B to 80B models, and train a BERT-based selector that picks a temperature per prompt. It improves small and medium models on SuperGLUE (abstract only read).
- [TURN, Du et al. 2025](https://proceedings.mlr.press/v267/du25f.html) choose temperature automatically from an entropy metric for multi-sample aggregation.
- [AdapT, Zhu et al. 2024](https://ojs.aaai.org/index.php/AAAI/article/view/27798) adapt temperature per token for code generation.
- [TAMPO, Dang et al. 2026](https://arxiv.org/abs/2602.11779) adapt temperature for RL training rollouts. It is not an inference-time decoding method.
- [Orly et al. 2026](https://arxiv.org/html/2611.13077v1) find per-question optimal temperature varies with hardness on code, math and theory-of-mind tasks, but one temperature tuned to the sample budget recovers most of the per-question gain.

For CQDP: none of these targets factual hallucination, models cost explicitly, or uses interpretable linguistic features. Li et al. 2025 is in effect the text-only baseline that H4 must beat.

### Decoding effects on factuality and cost

Decoding changes factuality, but the size of the temperature effect in the 0 to 1 range is often small.

- [Lee et al. 2022](https://proceedings.neurips.cc/paper_files/paper/2022/hash/df438caa36714f69277daa92d608dd63-Abstract.html) argue top-p sampling harms factuality through uniform randomness and propose factual-nucleus sampling.
- [DoLa](https://proceedings.iclr.cc/paper_files/paper/2024/hash/edc36117f795ca52a0cbf6a7b3882859-Abstract-Conference.html) contrasts layer outputs and reports TruthfulQA gains of 12 to 17 absolute points for LLaMA models.
- [Renze and Guven 2024](https://aclanthology.org/2024.findings-emnlp.432.pdf) find no significant accuracy change between temperature 0.0 and 1.0 on multiple-choice problems across nine models.
- [Kabakuş 2026](https://dergipark.org.tr/en/pub/gujsa/article/1819131) crosses temperature with instruction strategy on TruthfulQA for three small open models. Instruction type is significant and temperature is comparatively minor; the interaction term is not reported in the abstract.
- [Fastowski et al.](https://arxiv.org/html/2508.16267v3) show closed-book QA accuracy falls as temperature rises from 0.2 to 2.0, with person-name questions least robust.
- [TempPerturb-Eval](https://aclanthology.org/2026.lrec-1.9/) finds high temperature amplifies the harm of perturbed retrieved documents on HotpotQA, with non-linear sensitivity for some perturbation types.
- [Nik et al.](https://arxiv.org/html/2502.11723v2) show GPU energy differs significantly across decoding strategies at similar quality, and the ranking depends on task and model.

For CQDP: a temperature-only action grid on TruthfulQA may show small main effects and smaller interactions. Methods with large factuality effects (contrastive or multi-sample decoding) and real cost differences sit outside the current grid.

### Query perturbation and its interaction with decoding

Two studies already cross query perturbations with decoding on factual QA, each at two decoding levels.

- [The Illusionist's Prompt, Wang et al. 2025](https://arxiv.org/html/2504.02865v1) has GPT-4o rewrite TruthfulQA questions under six guidelines, including more complex syntax and synonym substitution. Hallucination scores rise for all four models under both greedy and nucleus decoding, by similar amounts. Rewrites keep only moderate similarity to the original (Sentence-BERT cosine about 0.66).
- [Kostić et al. 2026](https://aclanthology.org/2026.lrec-1.363.pdf) apply LLM-guided synonym substitution and rule-gated syntactic transformations (spaCy dependency conditions, then LLM execution) across 23 models at temperature 0. Lexical changes cost more than syntactic ones: 7.72 against 1.64 points on MMLU.
- [ParaRel, Elazar et al. 2021](https://aclanthology.org/2021.tacl-1.60) measures how consistent factual predictions stay across paraphrases.
- [CheckList](https://arxiv.org/abs/2005.04118), [NL-Augmenter](https://aclanthology.org/2023.nejlt-1.5) and [Sclar et al. 2024](https://arxiv.org/abs/2310.11324) supply perturbation-test design, transformation libraries and evidence of formatting sensitivity.
- [Kaushik et al. 2020](https://arxiv.org/pdf/1909.12434) and [Feder et al. 2022](https://aclanthology.org/2022.tacl-1.66) frame text edits as interventions and set out the confounding problems they raise.

For CQDP: neither crossing study uses deterministic single-factor operators, human-audited meaning preservation, a full decoding grid, or a cost axis. That design difference is what C1 can claim, not the idea of crossing the two factors.

### Inference-time factuality control, selective prediction and risk control

Calibrated control of factual risk at inference time is well developed, including prompt-dependent variants and abstention when a target is infeasible.

- [Mohri and Hashimoto 2024](https://proceedings.mlr.press/v235/mohri24a.html) make outputs less specific until a conformal correctness guarantee holds.
- [Cherian, Gibbs and Candès 2024](https://nips.cc/virtual/2024/poster/95729) extend conformal methods for LLM validity.
- [Rubashevskii et al. 2026](https://www.alphaxiv.org/abs/2604.13991) normalise nonconformity scores by a prompt-difficulty estimate from an MLP on prompt embeddings, keeping marginal coverage and improving conditional coverage empirically.
- [Wang et al. 2026, ITCR](https://proceedings.mlr.press/v306/wang26gw.html) calibrate when multi-step reasoning should stop, with factuality coverage guarantees.
- [Learn then Test](https://www.gsb.stanford.edu/faculty-research/publications/learn-then-test-calibrating-predictive-algorithms-achieve-risk) recasts risk control as multiple testing, giving finite-sample guarantees for any model.
- [CALM](https://proceedings.neurips.cc/paper_files/paper/2022/hash/6fac9e316a4ae75ea244ddcef1982c71-Abstract.html) calibrates early-exit decisions so compute savings keep output quality within a tolerance.
- [SAFER](https://arxiv.org/abs/2510.10193) calibrates a sampling budget to a risk level and abstains when no budget within the cap meets it.
- [Kamath et al. 2020](https://aclanthology.org/2020.acl-main.503) train a calibrator to abstain under domain shift: 56% answered at 80% accuracy against 48% from softmax confidence.
- [Kalai et al. 2026](https://doi.org/10.1038/s41586-026-10549-w) argue accuracy-only evaluation rewards guessing over abstention.

For CQDP: the selector's constraints are point predictions, not guarantees, as the spec already says. Reviewers will ask why Learn then Test or conformal risk control was not used; SAFER shows a published infeasibility rule.

### Response surfaces and per-instance algorithm selection

Predicting each action's outcome from instance features and then picking the best feasible action is the classical per-instance algorithm selection problem.

- [Box and Wilson](https://www.doi.org/10.1007/978-1-4612-4380-9_23) introduced response surface methodology, which implies designed experiments and fitted low-order surfaces.
- [Rice 1976](https://typeset.io/pdf/the-algorithm-selection-problem-1gg90ybvjv.pdf) defined algorithm selection; [Kerschke et al.](https://arxiv.org/abs/1811.11597v1) survey per-instance selection, which depends on cheap, informative instance features.
- [Hutter et al.](https://ar5iv.arxiv.org/html/1211.0906) define empirical performance models that predict an algorithm's performance from instance features and parameter settings.
- [Wang, Liu and Awadallah 2023](https://proceedings.mlr.press/v224/wang23b.html) tune number of responses, temperature and max tokens under an inference budget (EcoOptiGen).

For CQDP: C2 is an empirical performance model and C3 is cost-constrained algorithm selection with full information, since every action is run on every training query. Naming that lineage makes the method honest and supplies standard diagnostics such as the gap to the per-instance oracle.

## Prior-art matrix

Only C1, C8 and C9 can still become novel findings, and each depends on results that do not exist yet. The other claims are existing methods or engineering and should be cited as such.

| ID | Claim | Closest prior work | What overlaps | What CQDP adds | Status |
|---|---|---|---|---|---|
| C1 | Query-by-decoding interaction analysis | Illusionist's Prompt 2025; Kabakuş 2026; TempPerturb-Eval 2026; Watson et al. 2026 anticipates it | Query or context perturbations crossed with greedy versus nucleus, or with temperature, on TruthfulQA or HotpotQA | Deterministic single-factor operators with human-audited meaning preservation; a multi-level decoding grid; hallucination, quality and cost scored together; family-clustered interaction tests; open-weight models | Plausible gap, unproven |
| C2 | Learned risk, quality and cost surfaces | Empirical performance models (Hutter et al.); response surface methodology (Box and Wilson); embedding value models (Su et al. 2026; Rubashevskii et al. 2026) | Predicting each action's outcome per instance from features | Separate risk, quality and cost models over decoding actions with interpretable query features | Existing method; only the application is new |
| C3 | Cheapest-feasible constrained selector with fallback | Algorithm selection (Rice; Kerschke et al.); BEST-Route; Hybrid LLM; Damani et al. 2025; SAFER; Learn then Test | Cost-aware per-query selection under quality or risk thresholds, abstaining when infeasible | Decoding actions as the choice set; three explicit constraints with the active constraint logged per decision | Existing method; novelty only through evaluation results |
| C4 | Joint factuality, quality, compute and selective-reliability protocol | Kamath et al. 2020; Kalai et al. 2026; Nik et al.; BEST-Route | Each dimension is measured in prior work | Reporting all four together for decoding policies on factual QA | Incremental; weak as a standalone contribution |
| C5 | Controller on a frozen LLM | Su et al. 2026; QueryBandits; Adaptive-RAG | External controller around a frozen or closed model | Nothing beyond implementation | Engineering |
| C6 | Operators MP01 to MP04, MA01 to MA02 | QueryBandits rewrite arms; Kostić et al. 2026; Illusionist's Prompt; SituatedQA; AmbigQA; CANARD | Same linguistic targets: syntax, word choice, temporal and referential explicitness | Rule-based, one candidate per item, protected elements, manipulation checks, human audit, separate meaning-altering track | Engineering; its rigour is the asset, not its novelty |
| C7 | Explicit feature groups and frozen embedding | Watson et al. 2026; Lu 2010; wordfreq; Coh-Metrix; HeidelTime; Li and Roth 2002; Sentence-BERT | Same constructs | Deterministic spaCy operationalisation with documented missing-value rules | Existing measures |
| C8 | Interpretable features beat text-only policies (proposal H4) | "Hot or Cold?" BERT selector (Li et al. 2025); Su et al. 2026 embedding policy | Text-based per-prompt decoding selectors exist | A head-to-head test of interpretable, embedding and combined features | Plausible gap, unproven; may well be negative |
| C9 | Transfer across datasets and model families (synopsis H4) | Su et al. 2026 test MATH-to-CodeContests and AIME transfer | Transfer of learned decoding policies is tested elsewhere | Transfer of query-decoding interactions across QA datasets and model families | Plausible gap, unproven |

## Operator and feature traceability

Every approved operator and feature group traces to verified prior work, but the closest precedents use LLM rewriting or LLM tagging, while CQDP uses deterministic rules. The same construct name therefore does not mean the same measurement, and effect directions from those papers should not be imported as hypotheses.

### Operators

| Operator | Closest verified precedents | What CQDP does differently | Construct-validity note |
|---|---|---|---|
| MP01 Syntactic complexity | QueryBandits SIMPLIFY arm (removes nested clauses); Kostić et al. 2026 rule-gated syntactic transformations; Illusionist's Prompt "enhance syntactic complexity"; Watson et al. clause and depth features; Lu 2010 complexity measures | Increase direction only (it-cleft, corrected 2026-12-10; the original audit text said both directions), rule-based, one candidate per item, protected elements | Watson et al. report depth features with inconsistent signs, and Kostić et al. find syntactic effects small and mixed. Length changes with structure, so report it as a confounder. |
| MP02 Lexical substitution | Kostić et al. 2026 synonym substitution; Illusionist's Prompt synonym guideline; QueryBandits PARAPHRASE; Watson et al. rare-word and polysemy features; ParaRel | Curated substitution lists scored with wordfreq, not free paraphrase | Kostić et al. find lexical edits hurt more than syntactic ones, so MP02 may give the largest query effect. Substitutes can shift polysemy and entity tokens. |
| MP03 Temporal clarification | QueryBandits DISAMBIGUATE (resolves vague temporal expressions using only the query); SituatedQA temporal context; HeidelTime for detection | Only makes existing constraints explicit; never adds one | Expect low applicability on TruthfulQA. Additions lengthen the query, so length is a confounder. |
| MP04 Referential clarification | QueryBandits DISAMBIGUATE (resolves ambiguous pronouns); CANARD self-contained question rewriting; Watson et al. anaphora feature | Uses only in-question antecedents; no coreference model | Single-turn questions rarely contain resolvable anaphora, so applicability will be low. |
| MA01 Referential underspecification | AmbigQA (entity and event reference ambiguity in over half of NQ-open); SituatedQA, whose geographic subset was built by removing location phrases with an NER tagger and dependency parser; Watson et al. lack-of-specificity feature | Separate exploratory track; original references not inherited | SituatedQA's procedure is nearly the same as MA01 and should be cited as its direct precedent. |
| MA02 Temporal underspecification | SituatedQA (about 16.5% of NQ-Open answers depend on temporal or geographic context); AmbigQA | Separate exploratory track | Removing a time constraint can make TruthfulQA references wrong, which the existing rule already handles. |

### Feature groups

| Group | Precedents | Note for Phase 2 |
|---|---|---|
| Length | Watson et al. query token length | A confounder for every operator; report it in every manipulation check. |
| Syntactic complexity | Watson et al. dependency depth, parse-tree height, clause count, clause complexity; Lu 2010, 14 measures | Lu's measures were built for multi-sentence learner essays. Short questions may give little variance, so check feature spread on training data. |
| Lexical complexity | wordfreq v3.0 (Speer, Zenodo); Watson et al. rare-word and polysemy features | Cite the pinned wordfreq version. Type-token diversity on short questions sits near 1 and tracks length, so it may be redundant. |
| Negation | Watson et al. negation feature; Truong et al. 2023 | Feature only; negation insertion is excluded as an operator. |
| Entity and reference | Watson et al. named-entity and anaphora features; Coh-Metrix referential cohesion; Mallen et al. 2023 entity popularity | spaCy offers no validated coreference. Popularity is a strong known predictor but needs external data, so treat it as an analysis covariate, not a policy feature. |
| Temporal | HeidelTime; SituatedQA | Cite HeidelTime for the definition of a temporal expression even if CQDP's detector is simpler. |
| Intent, grounding, answerability proxies | Watson et al. intention grounding, answerability, lack of specificity, presupposition; Li and Roth 2002 question taxonomy; CREPE false presuppositions | QueryBandits tags its 17 features with GPT-4o; how Watson et al. extract theirs was not checked. Label CQDP's versions as heuristic proxies, as the authorisation already requires. |
| Frozen embedding | Sentence-BERT (Reimers and Gurevych 2019); all-MiniLM-L6-v2 model card | The card lists Apache-2.0, 384 dimensions, training at 128 tokens and truncation beyond 256 word pieces. TruthfulQA questions are short, but record truncation anyway. |

## Risks to the novelty claim

The three high-severity risks are all verified overlaps with published or preprint work, not speculation. "Verified" below means the overlap was checked on the source; "Concern" means a plausible problem the audit could not confirm.

| # | Severity | Risk | Basis | Mitigation |
|---|---|---|---|---|
| N1 | High | QueryBandits already does feature-conditioned per-query action selection against hallucination, with arms that match MP01, MP03 and MP04, on TruthfulQA among other sets. A reviewer may read CQDP as QueryBandits with decoding arms. | Verified | Cite it as the closest work. State the differences: decoding actions, offline full-information sweep, explicit cost, open-weight frozen models, operators used as measurement instruments rather than mitigation. |
| N2 | High | Per-prompt learned decoding selectors exist, including a text-only BERT temperature selector and an embedding-conditioned contextual bandit. "Query-conditioned decoding policy" is not new by itself. | Verified | Make H4 (interpretable against embedding features) a central test, with a text-only selector baseline. Accept that it may come out negative. |
| N3 | High | Query perturbation crossed with decoding on TruthfulQA has been run, at two decoding levels, and showed similar effects under greedy and nucleus decoding. | Verified | Claim only the design difference: single-factor, audited, meaning-preserving operators, a multi-level grid, three outcomes, clustered inference. |
| N4 | Medium-high | The interaction may be too small to detect. Temperature between 0 and 1 changed accuracy little in two studies, and one tuned temperature recovered most per-question gains in a third. TruthfulQA errors are often confident misconceptions that greedy decoding also produces. | Verified for the cited studies; Concern for CQDP's own effect size | Pilot the interaction effect size on training data before Phase 3, pre-register a smallest effect of interest, and plan the paper so a well-powered null is publishable. |
| N5 | Medium | The cost axis may be nearly flat. Single-sample greedy and temperature actions cost about the same per token, so "cheapest feasible" reduces to output length. | Concern | Include multi-sample or verification actions (the k-sample cost rule R-series already anticipates this) or state that cost is reported but not optimised. |
| N6 | Medium | Constrained selection on predicted risk is a standard algorithm-selection pattern, and calibrated alternatives exist (Learn then Test, conformal risk control, SAFER's abstention rule). | Verified | Present C3 as an application. Add a calibrated-threshold variant as a comparison, or explain why point predictions suffice. |
| N7 | Medium | "Response surface" implies classical response surface methodology. The surrogate models are empirical performance models. | Verified | Cite Box and Wilson and Hutter et al., and define the term as used. |
| N8 | Medium | Watson et al. is a single-model (GPT-4o, temperature 1.0), proxy-labelled, correlational study whose arXiv text states 17, 21 and 22 features in different places and reports some depth features with inconsistent signs. Its odds ratios are not safe hypotheses to replicate. | Verified for arXiv v1; camera-ready not checked in full | Cite it for motivation and feature names only. Do not frame CQDP results as confirming or contradicting its effect directions. |
| N9 | Low-medium | The field moves fast. Relevant preprints appeared as late as November 2026, so a direct competitor could appear before submission. | Concern | Re-run this audit, with the search log, immediately before submission, as the proposal already plans. |
| N10 | Low | Reference errors in the proposal and synopsis could cost credibility with reviewers. | Verified | Apply the corrections listed in the recommendations. |

## Recommendations for the Phase 2 intervention protocol

Phase 2 engineering can continue unchanged; the changes below are to citations, wording and documentation, plus baselines for later phases to approve.

### Claim wording

Use a claim of this shape, and keep it marked unproven until results and a final audit exist:

> We study how controlled, single-factor and human-audited changes to the linguistic form of factual questions alter the hallucination, quality and cost profile of standard decoding actions on frozen open-weight LLMs, and whether interpretable query features let a lightweight selector pick cheaper feasible actions better than text-embedding or query-agnostic selectors.

Avoid "first", "novel interaction study" and "not directly established" without the qualifier "to our knowledge, as of the audit date".

### Changes for Phase 2 documentation

1. Give each operator spec and feature-registry entry a literature-basis note naming its precedents from the traceability tables, and a one-line note on how CQDP's version differs.
2. Cite SituatedQA as the direct procedural precedent for MA01 and MA02, and QueryBandits DISAMBIGUATE and CANARD for MP03 and MP04.
3. State in the feature docs that CQDP features share construct names with Watson et al. and QueryBandits but are measured differently, so their effect directions are not hypotheses.
4. Report length and lexical-frequency deltas for every operator, MP01 and MP03 especially, since both lengthen queries.
5. Expect and report low applicability for MP03 and MP04 on TruthfulQA, and record whether the eligible counts can support an interaction test at all.
6. Record the pinned wordfreq, spaCy model and MiniLM revisions with their own citations.

### Baselines for later phases to approve

1. Best fixed decoding action chosen on training data (already planned).
2. A text-only selector in the style of Li et al. 2025: a small encoder trained to predict the best action from the query text. This is the H4 comparator.
3. An embedding-conditioned policy in the style of Su et al. 2026, if code is available; otherwise say why not.
4. A scalar-risk baseline: a single predicted risk score (P(IK)-style) driving the same selection rule.
5. A calibrated-threshold variant of the selector (Learn then Test or conformal risk control), compared with point-prediction constraints.
6. Optionally, a rewrite-then-fixed-decoding baseline in the style of QueryBandits, which answers "why change decoding rather than the query?". It needs LLM rewrites, so it is a scope decision for you.
7. At least one action with a known factuality effect (a multi-sample or contrastive decoding action), so the grid can show differences and the cost axis is not flat.

### Reference corrections in the proposal and synopsis

1. TAMPO (proposal reference 4) adapts temperature for RL training rollouts, not inference-time decoding. Cite it only as evidence that temperature can be learned.
2. The proposal's dataset table cites AuthenHallu as reference 12, but 12 is SelfCheck-Eval and AuthenHallu is 13. Section 6.6 cites reference 9, a reasoning-intervention paper, for AuthenHallu and TRIVIA+.
3. Synopsis section 2.4 numbers are shifted by one against its own reference list (FactSelfCheck cited as 10, listed as 11, and so on).
4. Learning Adaptive LLM Decoding (reference 2) appeared as an ICML 2026 workshop poster (AdaptFM). Keep citing the arXiv version; do not upgrade it to the ICML main track.
5. Inference-Time Conformal Reasoning (reference 7) is now published at ICML 2026, PMLR 306, pages 129832 to 129850. Update the citation.
6. SelfCheck-Eval (reference 12) is cited as Patterns 7, 101569. Only the arXiv preprint 2502.01812 was found; confirm the journal record before keeping that venue.

### Process

1. Re-run this audit before the confirmatory protocol is frozen and again before submission, starting from the search log in the last section.
2. Have the independent review session check the high-severity overlaps (N1 to N3) against the full texts, since several were read from abstracts or partial HTML.

## Reference list

All 77 references below were checked on 10 December 2026: 48 are Verified, some from abstract or partial text only as marked, and 29 are Listed. One claimed venue (SelfCheck-Eval) is Unverified. P1 to P18 mark the proposal's own reference numbers; all 18 were found to exist.

| Reference | Venue and identifier | Label |
|---|---|---|
| Angelopoulos, Bates, Candès, Jordan, Lei. [Learn then Test: Calibrating Predictive Algorithms to Achieve Risk Control](https://www.gsb.stanford.edu/faculty-research/publications/learn-then-test-calibrating-predictive-algorithms-achieve-risk) | Annals of Applied Statistics 19(2), 2025; DOI 10.1214/24-AOAS1998 as given by the page | Verified |
| Box, Wilson. [On the Experimental Attainment of Optimum Conditions](https://www.doi.org/10.1007/978-1-4612-4380-9_23) | Reprinted in Breakthroughs in Statistics, Springer, 1992; original 1951 journal details not opened | Verified (reprint) |
| Chen, Padmanabhan, Giyahchi, Wong, Akoglu. [Rethinking Evaluation for LLM Hallucination Detection (TRIVIA+)](https://aclanthology.org/2026.acl-long.680/) (P10) | ACL 2026, pp. 14912-14931 | Verified |
| Chen et al. [FrugalGPT](https://arxiv.org/abs/2305.05176) | arXiv 2305.05176; TMLR 2024 per author page | Listed |
| Cherian, Gibbs, Candès. [Large language model validity via enhanced conformal prediction methods](https://nips.cc/virtual/2024/poster/95729) | NeurIPS 2024 | Listed |
| Cho, Watson, Koppel, Ganesh, Veloso. [QueryBandits for Hallucination Mitigation: Exploiting Semantic Features for No-Regret Rewriting](https://arxiv.org/abs/2508.16697) | arXiv 2508.16697; [NeurIPS 2025 LAW workshop poster](https://neurips.cc/virtual/2025/137212) | Verified |
| Cho, Watson, Koppel, Ganesh, Veloso. [No One Size Fits All: QueryBandits for Hallucination Mitigation](https://arxiv.org/abs/2602.20332) | arXiv 2602.20332, 2026 | Verified (abstract and partial HTML) |
| Chuang et al. [DoLa](https://proceedings.iclr.cc/paper_files/paper/2024/hash/edc36117f795ca52a0cbf6a7b3882859-Abstract-Conference.html) | ICLR 2024 | Verified |
| Damani, Shenfeld, Peng, Bobu, Andreas. [Learning How Hard to Think](https://arxiv.org/abs/2410.04707) | arXiv 2410.04707; [ICLR 2025 proceedings](https://proceedings.iclr.cc/paper_files/paper/2025/hash/ff414825df833edb8b1839e3d5d495e9-Abstract-Conference.html) | Verified (arXiv); venue Listed |
| Dang, Lan, Wan, Zhao, Lu. [Temperature as a Meta-Policy (TAMPO)](https://arxiv.org/abs/2602.11779) (P4) | ICLR 2026; arXiv 2602.11779 | Verified |
| Dhole et al. [NL-Augmenter](https://aclanthology.org/2023.nejlt-1.5) | Northern European Journal of Language Technology, 2023 | Listed |
| Dhuliawala et al. [Adaptive Decoding via Latent Preference Optimization](https://arxiv.org/abs/2411.09661) | arXiv 2411.09661, 2024 | Verified |
| Ding et al. [Hybrid LLM](https://iclr.cc/virtual/2024/poster/19625) | ICLR 2024 | Verified |
| Ding et al. [BEST-Route](https://proceedings.mlr.press/v267/ding25d.html) | ICML 2025, PMLR 267:13870-13884 | Verified |
| Du, Yang, Welleck. [Optimizing Temperature for Language Models with Multi-Sample Inference (TURN)](https://proceedings.mlr.press/v267/du25f.html) | ICML 2025, PMLR 267:14648-14668 | Verified |
| Elazar et al. [Measuring and Improving Consistency in Pretrained Language Models (ParaRel)](https://aclanthology.org/2021.tacl-1.60) | TACL 2021 | Listed |
| Elgohary et al. [Can You Unpack That? Learning to Rewrite Questions-in-Context (CANARD)](https://aclanthology.org/D19-1605/) | EMNLP 2019 | Listed |
| Fan et al. [ReFL](https://aclanthology.org/2026.acl-long.899/) (P14) | ACL 2026 | Listed |
| Farquhar et al. [Detecting hallucinations in large language models using semantic entropy](https://pmc.ncbi.nlm.nih.gov/articles/PMC11186750) | Nature, 2024 | Listed |
| Fastowski, Prenkaj, Kasneci. [From Confidence to Collapse in LLM Factual Robustness](https://arxiv.org/html/2508.16267v3) | arXiv 2508.16267; venue not shown | Verified |
| Feder et al. [Causal Inference in Natural Language Processing](https://aclanthology.org/2022.tacl-1.66) | TACL 2022 | Listed |
| Graesser et al. [Coh-Metrix](https://pubmed.ncbi.nlm.nih.gov/15354684/) | Behavior Research Methods, 2004; DOI 10.3758/BF03195564 | Listed |
| Hutter, Xu, Hoos, Leyton-Brown. [Algorithm Runtime Prediction: Methods and Evaluation](https://ar5iv.arxiv.org/html/1211.0906) | Artificial Intelligence; arXiv 1211.0906; volume and pages not checked | Verified (content) |
| Jeong et al. [Adaptive-RAG](https://aclanthology.org/2024.naacl-long.389) | NAACL 2024, pp. 7036-7050 | Verified |
| Ji et al. [LLM Internal States Reveal Hallucination Risk Faced With a Query](https://aclanthology.org/2024.blackboxnlp-1.6) | BlackboxNLP 2024, pp. 88-104 | Verified |
| Kabakuş. [Evaluating the Impact of Temperature and Instruction Strategies on Hallucination in LLMs](https://dergipark.org.tr/en/pub/gujsa/article/1819131) | Gazi Univ. J. Sci. Part A 13(1):13-32, 2026; DOI 10.54287/gujsa.1819131 | Verified (abstract) |
| Kadavath et al. [Language Models (Mostly) Know What They Know](https://arxiv.org/abs/2207.05221) | arXiv 2207.05221, 2022 | Verified |
| Kalai, Nachum, Vempala, Zhang. [Evaluating large language models for accuracy incentivizes hallucinations](https://doi.org/10.1038/s41586-026-10549-w) (P18) | Nature 653:1047-1050, 2026 | Verified |
| Kamath, Jia, Liang. [Selective Question Answering under Domain Shift](https://aclanthology.org/2020.acl-main.503) | ACL 2020, pp. 5684-5696 | Verified |
| Kaushik et al. [Learning the Difference that Makes a Difference with Counterfactually-Augmented Data](https://iclr.cc/virtual/2020/poster/1891) | ICLR 2020 | Listed |
| Kerschke, Hoos, Neumann, Trautmann. [Automated Algorithm Selection: Survey and Perspectives](https://arxiv.org/abs/1811.11597v1) | Evolutionary Computation; arXiv 1811.11597; volume and pages not checked | Verified (content) |
| Kostić, Fallon, Risch, Löser. [Same Meaning, Different Scores: Lexical and Syntactic Sensitivity in LLM Evaluation](https://aclanthology.org/2026.lrec-1.363.pdf) | LREC 2026, pp. 4626-4637 | Verified |
| Lee, Ping, Xu, Patwary, Fung, Shoeybi, Catanzaro. [Factuality Enhanced Language Models for Open-Ended Text Generation](https://proceedings.neurips.cc/paper_files/paper/2022/hash/df438caa36714f69277daa92d608dd63-Abstract.html) | NeurIPS 2022 | Verified |
| Lee, Park, Jo, Kim, Park, Yoo. [Enhancing Hallucination Detection via Future Context](https://aclanthology.org/2026.findings-acl.35/) (P6) | Findings of ACL 2026, pp. 731-749 | Verified |
| Li, Dayanik, Tyagi, Pierleoni. [HALLUCANA](https://aclanthology.org/2025.findings-naacl.12) (P5) | Findings of NAACL 2025, pp. 213-230 | Verified |
| Li, Sleem, Gentile, Nichil, State. [Exploring the Impact of Temperature on Large Language Models: Hot or Cold?](https://arxiv.org/abs/2506.07295) | arXiv 2506.07295, 2025 | Verified (abstract) |
| Li, Magesh, Veeravalli. [Principled Detection of Hallucinations via Multiple Testing](https://aclanthology.org/2026.findings-acl.1705/) (P17) | Findings of ACL 2026 | Listed |
| Li, Roth. [Learning Question Classifiers](https://aclanthology.org/C02-1150/) | COLING 2002 | Listed |
| Lin, Hilton, Evans. [TruthfulQA](https://aclanthology.org/2022.acl-long.229) | ACL 2022 | Listed |
| Lu. [Automatic analysis of syntactic complexity in second language writing](https://www.jbe-platform.com/content/journals/10.1075/ijcl.15.4.02lu) | International Journal of Corpus Linguistics 15(4), 2010; DOI 10.1075/ijcl.15.4.02lu | Verified (publisher page) |
| Mallen et al. [When Not to Trust Language Models](https://arxiv.org/abs/2212.10511) | ACL 2023; arXiv 2212.10511 | Verified |
| Manakul et al. [SelfCheckGPT](https://aclanthology.org/2023.emnlp-main.557) | EMNLP 2023 | Listed |
| Mi et al. [Logical Consistency as a Bridge](https://aclanthology.org/2026.acl-long.286/) (P15) | ACL 2026 | Listed |
| Min, Michael, Hajishirzi, Zettlemoyer. [AmbigQA](https://aclanthology.org/2020.emnlp-main.466) | EMNLP 2020, pp. 5783-5797 | Verified |
| Mohri, Hashimoto. [Language Models with Conformal Factuality Guarantees](https://proceedings.mlr.press/v235/mohri24a.html) | ICML 2024, PMLR 235:36029-36047 | Verified |
| Muhammed et al. [SelfCheck-Eval](https://arxiv.org/abs/2502.01812v1) (P12) | arXiv 2502.01812; claimed Patterns 7, 101569 not found | Listed; venue Unverified |
| Nguyen et al. [Turning Up the Heat: Min-p Sampling](https://proceedings.iclr.cc/paper_files/paper/2025/hash/afa5f124e36bed5cc2125067005d43f5-Abstract-Conference.html) | ICLR 2025 | Listed |
| Nik, Riegler, Halvorsen. [Energy-Conscious LLM Decoding](https://arxiv.org/html/2502.11723v2) | arXiv 2502.11723 | Verified |
| Orly, Shem-Ur, Oz. [One Temperature to Rule Them All?](https://arxiv.org/html/2611.13077v1) | arXiv 2611.13077; date and venue not shown | Verified (partial HTML) |
| Rawte et al. [Exploring the Relationship between LLM Hallucinations and Prompt Linguistic Nuances](https://arxiv.org/abs/2309.11064) | arXiv 2309.11064, 2023 | Verified |
| Reimers, Gurevych. [Sentence-BERT](https://aclanthology.org/D19-1410) | EMNLP-IJCNLP 2019 | Listed |
| Ren, Gruhlke, Lauscher. [Detecting Hallucinations in Authentic LLM-Human Interactions (AuthenHallu)](https://aclanthology.org/2026.lrec-1.475/) (P13) | LREC 2026, pp. 5981-5995 | Verified |
| Renze, Guven. [The Effect of Sampling Temperature on Problem Solving in LLMs](https://aclanthology.org/2024.findings-emnlp.432.pdf) | Findings of EMNLP 2024, pp. 7346-7356 | Verified |
| Ribeiro et al. [CheckList](https://arxiv.org/abs/2005.04118v1) | ACL 2020 | Listed |
| Rice. [The Algorithm Selection Problem](https://typeset.io/pdf/the-algorithm-selection-problem-1gg90ybvjv.pdf) | Advances in Computers, 1976; publisher page not opened | Listed |
| Rubashevskii, Piatrashyn, Nakov, Panov. [Adaptive Conformal Prediction for Improving Factuality](https://www.alphaxiv.org/abs/2604.13991) (P8) | arXiv 2604.13991, 2026 | Verified |
| Sawczyn et al. [FactSelfCheck](https://aclanthology.org/2026.findings-eacl.296) (P11) | Findings of EACL 2026 | Listed |
| Schuster et al. [Confident Adaptive Language Modeling (CALM)](https://proceedings.neurips.cc/paper_files/paper/2022/hash/6fac9e316a4ae75ea244ddcef1982c71-Abstract.html) | NeurIPS 2022 | Listed |
| Sclar et al. [Quantifying Language Models' Sensitivity to Spurious Features in Prompt Design](https://arxiv.org/abs/2310.11324v2) | ICLR 2024 | Listed |
| sentence-transformers. [all-MiniLM-L6-v2 model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | Hugging Face; Apache-2.0 | Verified |
| Snell, Lee, Xu, Kumar. [Scaling LLM Test-Time Compute Optimally](https://iclr.cc/virtual/2025/poster/31024) | ICLR 2025 | Verified |
| Speer. [wordfreq v3.0](https://zenodo.org/records/7199437) | Zenodo, 2022; DOI 10.5281/zenodo.7199437 | Verified |
| Strötgen, Gertz. [HeidelTime](https://aclanthology.org/S10-1071/) | SemEval 2010 | Listed |
| Su, Ye, Tenka, Yang, Kong, Ghai. [Learning Adaptive LLM Decoding](https://arxiv.org/abs/2603.09065) (P2) | arXiv 2603.09065; [ICML 2026 AdaptFM workshop poster](https://icml.cc/virtual/2026/75343) | Verified |
| Truong et al. [Language models are not naysayers](https://aclanthology.org/2023.starsem-1.10) | *SEM 2023 | Listed |
| Wang, Shi, Yan, Zhang. [Inference-Time Conformal Reasoning with Valid Factuality Control (ITCR)](https://proceedings.mlr.press/v306/wang26gw.html) (P7) | ICML 2026, PMLR 306:129832-129850 | Verified |
| Wang et al. [The End of Manual Decoding (AutoDeco)](https://arxiv.org/abs/2510.26697v1) (P3) | arXiv 2510.26697; [ICLR 2026](https://iclr.cc/virtual/2026/poster/10008510) | Verified (arXiv); venue Listed |
| Wang, Liu, Awadallah. [Cost-Effective Hyperparameter Optimization for LLM Generation Inference (EcoOptiGen)](https://proceedings.mlr.press/v224/wang23b.html) | AutoML 2023, PMLR 224 | Verified |
| Wang, Fan, Wang. [SAFER: Risk-Constrained Sample-then-Filter](https://arxiv.org/abs/2510.10193) | arXiv 2510.10193 | Verified (abstract) |
| Wang, Wang et al. [The Illusionist's Prompt](https://arxiv.org/html/2504.02865v1) | arXiv 2504.02865, 2025 | Verified |
| Watson, Cho, Ganesh, Veloso. [What Makes a Good Query?](https://aclanthology.org/2026.findings-eacl.251) (P1) | Findings of EACL 2026, pp. 4794-4827; DOI 10.18653/v1/2026.findings-eacl.251 | Verified |
| Yang et al. [Less is More: Improving LLM Reasoning with Minimal Test-Time Intervention](https://aclanthology.org/2026.acl-long.921/) (P9) | ACL 2026 | Listed |
| Yu et al. [CREPE](https://aclanthology.org/2023.acl-long.583) | ACL 2023 | Listed |
| Zhang, Choi. [SituatedQA](https://aclanthology.org/2021.emnlp-main.586) | EMNLP 2021 | Verified (content); venue Listed |
| Zhang et al. [PROBE](https://aclanthology.org/2026.findings-acl.2099/) (P16) | Findings of ACL 2026 | Listed |
| Zhou, Mulhem, Schwab. [TempPerturb-Eval](https://aclanthology.org/2026.lrec-1.9/) | LREC 2026, pp. 117-127 | Verified |
| Zhu et al. [Hot or Cold? Adaptive Temperature Sampling for Code Generation (AdapT)](https://ojs.aaai.org/index.php/AAAI/article/view/27798) | AAAI 2024 | Listed |

## Unverified items, open questions and search log

None of the gaps below changes a high-severity finding, but each should be closed before any claim that depends on it goes into a paper.

### Not verified

- Watson et al. camera-ready: the model list and Appendix B feature grouping were not read. The arXiv v1 text shows GPT-4o only, yet the abstract mentions model-dependent effects.
- QueryBandits: the full 17-feature list (its Tables 10 and 11) was not read, and no human audit of rewrites was found in the part read.
- Kabakuş 2026: temperature values and the temperature-by-instruction interaction term are not in the abstract.
- TempPerturb-Eval: perturbation types, temperatures and models were not read; the arXiv HTML was rate-limited twice and the ACL page gives the abstract only.
- "Hot or Cold?" (Li et al. 2025): selector effect sizes were not read; abstract only.
- Su et al. 2026: the first author's given name differs between arXiv (Chloe H. Su) and the ICML workshop page (Huangyuan Su). Confirm before citing.
- Venues for Damani et al. (ICLR 2025) and AutoDeco (ICLR 2026) rest on proceedings listings, not opened pages.
- Volume and page details for Box and Wilson (original 1951 article), Rice 1976, Kerschke et al. and Hutter et al. were not opened.
- SelfCheck-Eval's Patterns venue, and the page numbers the proposal gives for P11 and P14 to P17, were not checked.
- Mothe and Tanguy, "Linguistic features to predict query difficulty", surfaced in search as early information-retrieval work on this topic, but its HAL page was blocked. It is not cited above.

### Open questions for review

1. H4 is defined differently in the proposal (interpretable features against raw text) and the synopsis (transfer). The literature supports keeping both as separate hypotheses, H4a and H4b, which the Phase 2 authorisation already half does.
2. Should the Phase 3 action grid include a multi-sample or contrastive decoding action, so the cost axis and factuality differences are non-trivial?
3. Should a rewrite baseline in the style of QueryBandits be allowed? It needs LLM-generated rewrites, which Phase 2 rules out as an intervention but could allow as a baseline.
4. TruthfulQA targets confident misconceptions, which decoding may not change much. Is it the right primary set for the interaction test, or should TriviaQA or NQ-Open carry H1 with TruthfulQA as a stress test?
5. Should LLM-tagged features in the style of Watson et al. be computed alongside the deterministic ones, so the two operationalisations can be compared?

### Search log

These searches looked directly for the CQDP combination and surfaced only the works already discussed:

- "query-conditioned decoding strategy selection hallucination factual question answering learned selector temperature per query" (extended)
- "query linguistic features interaction with decoding strategy hallucination controlled intervention study LLM" (extended), which surfaced Watson et al. and QueryBandits
- "per-instance selection of decoding hyperparameters LLM learned from input features predict best temperature top-p per prompt 2026" (extended)
- "hallucination risk constrained decoding policy selection under compute budget frozen LLM controller abstention fallback" (extended)
- "interaction between prompt perturbation and decoding temperature LLM robustness factual accuracy" (extended), which also surfaced Salah and Muneer: one model, 39 math problems, no interaction test
- "optimal sampling temperature depends on question difficulty or type factual QA heterogeneous effect of temperature across prompts LLM" (extended)

Surfaced but not reviewed, to check in the re-run: TempQuant (arXiv 2611.22128); "When Can Conformal Risk Control Certify LLM Outputs?" (arXiv 2606.29054, whose title differs between listings); "Temperature Scaling in Discrete Sequence (Language) Models" (ICML 2026); "Decoupling Solving from Abstention" (arXiv 2611.31065); and "Adaptive Decoding via Test-Time Policy Learning", an ICLR 2026 workshop paper on summarisation with no factuality measure.
