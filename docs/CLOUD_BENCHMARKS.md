# Cloud Benchmarks (`docs/CLOUD_BENCHMARKS.md`)

Controlled benchmarking is implemented in `src/cloud_blog/benchmark.py` and exposed at `POST /api/v1/benchmarks/run` and `/benchmarks` in Next.js.

## Metrics & Formulas
- **Speedup**: `Sequential execution time / Parallel execution time`
- **Cache hit ratio**: `Cache hits / Total cache requests`
- **Throughput**: `Completed tasks / Elapsed seconds`

## Supported Experiments
1. Single-agent vs Multi-agent
2. Sequential vs Parallel processing
3. Redis cached vs Uncached research
4. Normal execution vs Failure recovery
5. Concurrent request processing

All measurements use `time.perf_counter()` on actual execution; results export directly to CSV and JSON.
