# University demonstration walkthrough (about 10 minutes)

Before the session: restore the data root, run `scripts/studio.sh` (or `studio.ps1`) and
wait for "77/77 checks passed". Open `http://127.0.0.1:8000`. To keep live steps fast, run
the Playground step once beforehand; identical requests then come from the demo cache and
are labelled as cache hits.

1. **Overview (1 min).** "This is what the pipeline can show today, read from verified
   artifacts." Point at: 17 evaluated questions (12 smoke plus 5 further), 782 generation
   records, the paused 30-question pilot at 789/1,380, and Factuality: *Not evaluated*.
   Say why: no validated judge exists and human annotation comes after this phase.
2. **Methodology (1.5 min).** Walk the architecture diagram: query, features and
   interventions, action selection (researcher-specified today; the learned selector is a
   dashed box, Phase 7), the frozen model, evaluation and compute. Show the roadmap and
   the contribution boundary: what is reused, what was built, what is proposed and
   unproven.
3. **Query Analyzer (2 min).** Type a question of your own, press Analyze. Show the cue
   highlights, a few feature groups and the encoder details. Apply MP03 or MP01: the
   variant is labelled *ad hoc, unaudited* and "never admitted to any analysis". Pick a
   training question to show a recorded variant with its audit status, or an operator
   that does not apply (no variant is invented).
4. **Decoding Comparison, recorded (2 min).** A training question with A01, A04 and A09.
   Expand A09's samples: three different answers, no exact-match majority, so the action
   abstains. Note that agreement measures consistency, not truth.
5. **Experiments (2 min).** Coverage and abstention with denominators and intervals,
   latency and tokens per execution (multi-sample costs 3-5 times more), the O25 panel
   (semantic re-aggregation answers 7/51 and 3/51 where exact match answered none,
   experimental) and the paired table: every A02-A08 interval against A01 includes zero.
   "No result shows that CQDP improves anything yet."
6. **Playground, live (1 min).** Ask a short question with A01. Show the job panel's real
   progress, then the answer card: tokens, latency, termination, cache, effective
   configuration and *Not evaluated*. Mention that A09 or A10 would ask for confirmation
   first.
7. **Run Explorer (0.5 min).** Open a record: effective configuration, model and
   tokenizer revisions, measurement, cache key, source artifact and labels.

Questions to expect: *Is the 0.5B model the research model?* No; it is the engineering
model. *Does the Studio choose the best decoding?* No; that is the Phase 7 selector, not
built yet. *What is the hallucination rate?* Not measured; it needs the validation gate.
