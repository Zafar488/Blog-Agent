# Controlled timings

PASS - CONTROLLED TEST ONLY. Four synthetic 30 ms tasks per comparison. One trial each. The Redis comparison uses prefilled keys. The recovery comparison injects 10 ms failures. No live AI speedup inferred.

|Workload|Baseline ms|Comparison ms|Ratio|
|---|---:|---:|---:|
|sequential_vs_parallel|126.83|35.12|3.61|
|cached_vs_uncached|121.8|965.34|0.13|
|single_vs_multi_agent|121.68|35.01|3.48|
|normal_vs_recovery|121.81|164.13|0.74|
|concurrent_requests|123.32|38.04|3.24|
