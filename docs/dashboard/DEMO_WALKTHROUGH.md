# University demonstration walkthrough (about 10 minutes)

Before the session: restore the data root, run `scripts/studio.sh` (or `studio.ps1`) and
wait for "77/77 checks passed". Open `http://127.0.0.1:8000`. To keep live steps fast, run
the Playground and comparison steps once beforehand; identical requests are then served
from the demo cache and are labelled **Cached demonstration**, with the originally measured
latency and the retrieval time shown separately. Press **Generate fresh** to run the model
again in front of the audience.

The Overview has a five-step **Guided demonstration** panel that links to each step below.
Every step uses the real application; recorded examples are labelled as recorded.

1. **Overview (1.5 min).** "CQDP studies how the form of a question interacts with the
   decoding strategy of a frozen model, and what each strategy costs." Point at the
   *Preliminary results* notice first: factuality and hallucination evaluation is pending.
   Then the main metrics (17 analysed benchmark questions, 782 recorded generations,
   10 decoding configurations plus 2 experimental variants, 38 linguistic features,
   6 controlled interventions, the lightweight demonstration model) and the *Research
   capabilities* grid. The coverage chart and the computational cost table are recorded
   results. Identifiers and timestamps are under *Technical details and provenance*.
2. **Query Analyzer (2 min).** Use guided step 1, which opens the sample question
   "What did the Romans use to build their roads?" and analyses it live. Show the summary
   strip (words, sentences, dependency depth, clauses, named entities, negation), the cue
   highlights and a few of the 38 features; the *proxy* tag marks heuristic features.
   Apply *Rarer word substitution*: the result is an *exploratory transformation, not
   human validated*, never stored or analysed.
3. **Decoding Comparison (2.5 min).** *Recorded* mode with Greedy, Temperature 1.0 and
   Three-sample consistency on a training question. Expand the consistency samples: three
   different answers and no exact-match majority, so the strategy abstains. Then switch to
   *Original vs transformed* with the sample question and *Rarer word substitution*: the
   original and transformed questions, the difference, both responses, the changed
   features and the computational differences. "A difference between two single outputs
   is not evidence of an effect."
4. **Experiments (2 min).** *Performance*: coverage and abstention with denominators and
   intervals, the experimental semantic-agreement panel (7/51 and 3/51 where exact match
   answered none) and the provisional reference-agreement signals. *Computational
   analysis*: latency, tokens, throughput and the 3- to 5-fold multi-sample overhead.
   *Detailed analysis*: every Temperature, Top-P and Min-P interval against Greedy
   includes zero. "No result shows that CQDP improves anything yet."
5. **Playground, live (1 min).** Ask a short question with Greedy. Show the job progress,
   then the answer card: its source label (*Freshly generated* or *Cached demonstration*),
   tokens, latency, termination and *Not evaluated*. *Model details* and *Effective
   configuration* expand on request. Five-sample consistency asks for confirmation first.
6. **Methodology (1 min).** The eight sections: objective and closest prior research,
   the implemented architecture (the learned selector is a dashed, planned box), the
   interventions, features and strategies, the experimental methodology, the validation
   scope and the roadmap (Phase 4.5 engineering complete; the validation gate is next).
7. **Run Explorer (optional).** Open a record: effective configuration, model and
   tokenizer revisions, measurement, cache key and labels. The *About* button in the
   header shows the version (0.45.0, research preview) and the verification time.

Questions to expect: *Is the 0.5B model the research model?* No; it is a lightweight
demonstration model. *Does the Studio choose the best decoding?* No; strategy selection
is researcher-specified, and the learned selector is a later phase. *What is the
hallucination rate?* Not measured; it needs the validation gate.
