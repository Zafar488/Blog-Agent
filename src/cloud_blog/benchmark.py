from __future__ import annotations

import csv
import io
import json
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List


def run_controlled_benchmark(
    tasks: List[str],
    worker_fn: Callable[[str], str],
) -> Dict[str, Any]:
    """
    Execute an identical set of tasks sequentially vs in parallel and record
    actual measured wall-clock durations (never fabricated).
    """
    t0 = time.perf_counter()
    seq_outputs = [worker_fn(t) for t in tasks]
    seq_ms = round((time.perf_counter() - t0) * 1000, 2)

    t1 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=min(4, max(1, len(tasks)))) as pool:
        par_outputs = list(pool.map(worker_fn, tasks))
    par_ms = round((time.perf_counter() - t1) * 1000, 2)

    speedup = round(seq_ms / par_ms, 2) if par_ms > 0 else 1.0
    return {
        "tasks_count": len(tasks),
        "sequential_ms": seq_ms,
        "parallel_ms": par_ms,
        "measured_speedup_x": speedup,
        "outputs_count": len(seq_outputs) + len(par_outputs),
    }


def benchmark_to_json(results: List[Dict[str, Any]]) -> bytes:
    return json.dumps(results, indent=2).encode("utf-8")


def benchmark_to_csv(results: List[Dict[str, Any]]) -> bytes:
    if not results:
        return b""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(results[0].keys()))
    writer.writeheader()
    writer.writerows(results)
    return buf.getvalue().encode("utf-8")
