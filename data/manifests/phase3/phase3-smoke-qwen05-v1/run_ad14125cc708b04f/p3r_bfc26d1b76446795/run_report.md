# Phase 3 run report: phase3-smoke-qwen05-v1

Engineering measurements only. No correctness, hallucination or quality result.

- Run `run_ad14125cc708b04f` (complete); synthetic: False
- Model Qwen/Qwen2.5-0.5B-Instruct@7ae557604adf on cpu (float32, backend transformers)
- Queries: 12; planned generations: 552; records: 552; failures: 0
- Completion: {'completed': 469, 'incomplete_max_tokens': 83}; reached max_new_tokens: 83
- Tokens: 36892 input, 37662 output; generation time 4117.799 s

| Action | Gens | Output tokens (mean / max) | Latency s (mean / median) | Tokens/s (mean) | Hit max |
| --- | ---: | --- | --- | ---: | ---: |
| A01 | 12 | 56.0 / 128 | 9.4351 / 3.7592 | 11.3194 | 2 |
| A02 | 36 | 67.3056 / 128 | 6.8174 / 6.8765 | 10.8841 | 5 |
| A03 | 36 | 54.6111 / 128 | 5.2988 / 5.3821 | 11.0914 | 3 |
| A04 | 36 | 72.0833 / 128 | 7.0869 / 6.3667 | 10.4174 | 7 |
| A05 | 36 | 64.3333 / 128 | 6.8118 / 5.7661 | 9.5121 | 5 |
| A06 | 36 | 74.7778 / 128 | 8.1401 / 8.729 | 9.3758 | 7 |
| A07 | 36 | 67.3611 / 128 | 7.1316 / 6.3314 | 10.2537 | 6 |
| A08 | 36 | 65.2222 / 128 | 7.0102 / 7.2064 | 10.1175 | 4 |
| A09 | 108 | 69.713 / 128 | 7.9911 / 8.0811 | 8.9464 | 17 |
| A10 | 180 | 70.5333 / 128 | 7.7936 / 7.3373 | 9.2718 | 27 |

Deployment cost per action replicate (all samples plus aggregation, seconds):

- A01: mean 9.4351, median 3.7592 (n = 12)
- A02: mean 6.8174, median 6.8765 (n = 36)
- A03: mean 5.2988, median 5.3821 (n = 36)
- A04: mean 7.0869, median 6.3667 (n = 36)
- A05: mean 6.8118, median 5.7661 (n = 36)
- A06: mean 8.1401, median 8.729 (n = 36)
- A07: mean 7.1316, median 6.3314 (n = 36)
- A08: mean 7.0102, median 7.2064 (n = 36)
- A09: mean 23.9733, median 23.3371 (n = 36)
- A10: mean 38.9682, median 41.5005 (n = 36)

Consistency outcomes (agreement is not correctness):

- A09: {'abstain_no_majority': 36}
- A10: {'abstain_no_majority': 36}

Execution sessions:

- session 1: {'executed': 60, 'cache_hits': 0, 'failed': 0, 'skipped_failed': 0, 'remaining': 492, 'interrupted': False, 'generation_s': 350.41287141599946, 'model_load_s': 1.6009831320000103, 'warmup_s': 0.7214013770000065}
- session 2: {'executed': 18, 'cache_hits': 60, 'failed': 0, 'skipped_failed': 0, 'remaining': 474, 'interrupted': True, 'generation_s': 167.79568345500024, 'model_load_s': 1.5855801229999997, 'warmup_s': 0.3832799609999711}
- session 3: {'executed': 335, 'cache_hits': 217, 'failed': 0, 'skipped_failed': 0, 'remaining': 0, 'interrupted': False, 'generation_s': 2662.168450903001, 'model_load_s': 2.4508193500000033, 'warmup_s': 0.5414057210000038}
