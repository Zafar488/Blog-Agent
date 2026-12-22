# Performance Experiments (`docs/PERFORMANCE_EXPERIMENTS.md`)

Executed via `scripts/run_experiments.py` (saved to `docs/experiments_results.json`):

| Experiment | Measured Result | Notes |
| --- | --- | --- |
| **Exp 1: Sequential vs Parallel (5x 50ms tasks)** | Sequential: `252.54 ms` vs Parallel: `62.21 ms` (**4.06x speedup**) | Equivalent controlled workloads |
| **Exp 2: Cold vs Warm Cache** | Cold: `2653.51 ms` vs Warm: `552.37 ms` | Redis configured (`redis_configured=true`) |
| **Exp 3: Multi-Agent Graph (Controlled)** | `256.8 ms`, `8` provider calls, `1,100` tokens | Controlled double (`ControlledTestLLM`) |
