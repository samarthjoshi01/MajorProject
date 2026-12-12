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
   The transformed response here stops at the 128-token limit: its card says *answered*
   and also *Token limit reached*, because answer availability and output completeness
   are separate.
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

## Before the session and troubleshooting

Start from the stable checkpoint: `git checkout v0.4.5.1-demo` (merge commit
`504adbc731b07f636842815f62d194fe4282b66c`), restore
`cqdp_phase45_data_20261212_closure.tar.gz` and start with
`powershell -ExecutionPolicy Bypass -File scripts\studio.ps1` (full steps in
[WINDOWS_SETUP.md](WINDOWS_SETUP.md)). No pilot run, GPU or larger model is needed.

**Recorded mode (always available, no model):**

| Symptom | What to do |
| --- | --- |
| Header shows "Artifacts unavailable" or verification is not 77/77 | Wrong or incomplete data root: restore the archive, or pass `-DataRoot` to the folder that contains `cqdp-data`. |
| Experiments or Run Explorer are empty | The server started with `-SkipVerify` on an incomplete data root; restart without it after restoring. |
| Port 8000 in use | Add `-Port 8010` and open <http://127.0.0.1:8010>. |
| You want to avoid any live step | Start with `-NoLive`; Overview, Query Analyzer, Experiments, Run Explorer, Methodology and the recorded comparison still work. |

**Live mode (optional, CPU only):**

| Symptom | What to do |
| --- | --- |
| "live inference is off" | Run once with `-FetchModel` (about 1 GB download of Qwen2.5-0.5B-Instruct, verified by size and SHA-256), on a network that reaches huggingface.co. |
| First answer is slow | The first live request loads the model; later answers take a few seconds on a laptop CPU. |
| The card says *Cached demonstration* | The answer was reused from the demonstration cache. Its measured latency is the original one; *Retrieved in* is the cache lookup. Use *Generate fresh* to run the model again. |
| *Token limit reached* on an answer | Expected: the response hit `max_new_tokens` (128) and is cut off. Nothing failed. |
| No network at the venue | Use the recorded mode and the cached demonstration answers; the 0.5B checkpoint must already be fetched for fresh generation. |
