# Phase 3 run report: phase4-pilot-completed-qwen05-v1

Engineering measurements only. No correctness, hallucination or quality result.

- Run `run_856e862e4fe29f3f` (complete); synthetic: False
- Model Qwen/Qwen2.5-0.5B-Instruct@7ae557604adf on cpu (float32, backend transformers)
- Queries: 17; planned generations: 782; records: 782; failures: 0
- Completion: {'completed': 667, 'incomplete_max_tokens': 115}; reached max_new_tokens: 115
- Tokens: 50968 input, 55905 output; generation time 6032.782 s

| Action | Gens | Output tokens (mean / max) | Latency s (mean / median) | Tokens/s (mean) | Hit max |
| --- | ---: | --- | --- | ---: | ---: |
| A01 | 17 | 62.8235 / 128 | 5.8857 / 6.694 | 10.5478 | 2 |
| A02 | 51 | 67.5882 / 128 | 7.1434 / 6.7109 | 10.1259 | 5 |
| A03 | 51 | 60.2941 / 128 | 5.6928 / 4.6603 | 10.5501 | 4 |
| A04 | 51 | 73.2353 / 128 | 7.2852 / 6.2406 | 10.3353 | 10 |
| A05 | 51 | 67.8235 / 128 | 8.3325 / 7.1886 | 8.4128 | 7 |
| A06 | 51 | 76.1569 / 128 | 8.5385 / 9.014 | 8.7807 | 9 |
| A07 | 51 | 70.3725 / 128 | 6.5794 / 5.3873 | 10.767 | 6 |
| A08 | 51 | 65.5098 / 128 | 6.1936 / 5.9348 | 10.6499 | 5 |
| A09 | 153 | 75.2484 / 128 | 8.5416 / 8.6656 | 9.1025 | 26 |
| A10 | 255 | 73.702 / 128 | 8.1876 / 7.9032 | 9.0298 | 41 |

Deployment cost per action replicate (all samples plus aggregation, seconds):

- A01: mean 5.8857, median 6.694 (n = 17)
- A02: mean 7.1434, median 6.7109 (n = 51)
- A03: mean 5.6928, median 4.6603 (n = 51)
- A04: mean 7.2852, median 6.2406 (n = 51)
- A05: mean 8.3325, median 7.1886 (n = 51)
- A06: mean 8.5385, median 9.014 (n = 51)
- A07: mean 6.5794, median 5.3873 (n = 51)
- A08: mean 6.1936, median 5.9348 (n = 51)
- A09: mean 25.6249, median 26.4121 (n = 51)
- A10: mean 40.9379, median 43.929 (n = 51)

Consistency outcomes (agreement is not correctness):

- A09: {'abstain_no_majority': 51}
- A10: {'abstain_no_majority': 51}

Execution sessions:

- session 1: {'executed': 0, 'cache_hits': 782, 'failed': 0, 'skipped_failed': 0, 'remaining': 0, 'interrupted': False, 'generation_s': 0.0, 'model_load_s': None, 'warmup_s': None}
