# VigilAI deterministic engine benchmark

Run from the repository root with the project's Python 3.12 environment:

```powershell
.\.venv\Scripts\python.exe benchmarks\benchmark_engine.py --calls 1000 5000 10000 --seed 1729
```

The benchmark generates deterministic synthetic transcripts from four policy definitions. It runs the existing `RuleEngine` and `score_findings`, verifies expected policy matches, evidence offsets, policy metadata, confidence and risk bounds, and stores timings and error counts in [`results.json`](results.json). It uses `tracemalloc`; memory is peak traced Python allocation during the evaluation loop, not total process or operating-system memory.

## Latest recorded run

Executed 2026-12-05 on Python 3.12.13, Windows 11 (`Windows-11-10.0.26300-SP0`), seed 1729. `tracemalloc` was enabled during timing.

| Calls | Policies | Findings | Duration (s) | Avg (ms) | p50 (ms) | p95 (ms) | Calls/s | Traced peak memory | Errors |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 4 | 900 | 3.5052 | 3.4476 | 3.0672 | 6.3854 | 285.29 | 64,453 B | 0 |
| 5,000 | 4 | 4,500 | 18.3191 | 3.6017 | 3.1524 | 7.0488 | 272.94 | 170,597 B | 0 |
| 10,000 | 4 | 9,000 | 35.9151 | 3.5310 | 3.1213 | 6.6927 | 278.43 | 333,705 B | 0 |

The 10,000-call measured rate extrapolates arithmetically to about 24.1 million calls per day in this isolated loop, compared with the assignment's 100,000-call daily target. This is not a production capacity claim. The benchmark excludes PostgreSQL reads/writes, Redis and Celery queue overhead, network I/O, LLM latency, concurrent workers, deployment resource limits, retries, and operational contention. Use deployment-level load testing before making an end-to-end throughput claim.

Measurements vary with hardware, Python build, background load, and instrumentation. `results.json` is the machine-readable source of the recorded run; rerun the command to replace it with fresh measurements.
