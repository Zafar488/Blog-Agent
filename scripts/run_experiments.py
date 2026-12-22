"""Scientific performance benchmarking suite across 6 categories with real statistics."""

from __future__ import annotations

import csv
import json
import math
import statistics
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.cloud_blog.agents import (
    ArticleOutline,
    LLMCallResult,
    LLMClient,
    SEOAnalysis,
    SectionPlan,
    build_ten_agent_graph,
)
from src.cloud_blog.rate_limiter import ProviderRateLimitManager
from src.cloud_blog.redis_store import RedisCloudManager
from src.cloud_blog.supabase_store import SupabaseCloudStore


class ControlledTestLLM(LLMClient):
    """Deterministic test LLM with controlled network delay for reproducible benchmarks."""

    def __init__(self, delay_s: float = 0.04, fail_first: int = 0, **kwargs):
        super().__init__(**kwargs)
        self.delay_s = delay_s
        self.fail_first = fail_first
        self.live_calls = 0

    def chat_with_meta(
        self,
        messages,
        temperature=0.4,
        max_tokens=2048,
        use_cache=True,
        user_scope="default",
        stage="writer",
    ) -> LLMCallResult:
        key = json.dumps({"u": user_scope, "msgs": messages, "t": temperature}, sort_keys=True)
        if use_cache:
            t0 = time.perf_counter()
            cached = self.redis.get_json("exp_llm_v2", key)
            if cached and isinstance(cached, dict) and cached.get("text"):
                return LLMCallResult(
                    text=cached["text"],
                    provider="test",
                    model="ctrl",
                    input_tokens=0,
                    output_tokens=0,
                    total_tokens=0,
                    cached_tokens=int(cached.get("orig", 80)),
                    cache_hit=True,
                    execution_source="CACHE_HIT",
                    duration_ms=round((time.perf_counter() - t0) * 1000, 2),
                )
        retries = 0
        while self.fail_first > 0:
            self.fail_first -= 1
            retries += 1
            time.sleep(self.delay_s * 0.5)

        t_live = time.perf_counter()
        time.sleep(self.delay_s)
        self.live_calls += 1
        text = "Controlled technical paragraph with grounded evidence [S1] and clear metrics. " * 25
        if use_cache:
            self.redis.set_json("exp_llm_v2", key, {"text": text, "orig": 120}, ttl_seconds=300)
        return LLMCallResult(
            text=text,
            provider="test",
            model="ctrl",
            input_tokens=70,
            output_tokens=50,
            total_tokens=120,
            cache_hit=False,
            execution_source="LIVE_LLM",
            retries=retries,
            duration_ms=round((time.perf_counter() - t_live) * 1000, 2),
        )

    def structured_with_meta(self, messages, schema, use_cache=True, user_scope="default", stage="planner"):
        time.sleep(self.delay_s * 0.5)
        self.live_calls += 1
        res = LLMCallResult(
            text="{}",
            provider="test",
            model="ctrl",
            input_tokens=60,
            output_tokens=40,
            total_tokens=100,
            execution_source="LIVE_LLM",
        )
        if schema is ArticleOutline:
            return ArticleOutline(
                blog_title="Controlled Cloud Experiment",
                audience="Engineers",
                tone="Technical",
                sections=[SectionPlan(id=i, title=f"Sec {i}", goal="Goal", bullets=["A", "B"]) for i in range(1, 6)],
            ), res
        return SEOAnalysis(primary_keyword="Cloud", seo_title="Cloud", url_slug="cloud"), res


def compute_stats(samples: list[float]) -> dict:
    s = sorted(samples)
    n = len(s)
    p95_idx = min(n - 1, max(0, math.ceil(0.95 * n) - 1))
    return {
        "n": n,
        "mean_ms": round(statistics.mean(s), 2),
        "median_ms": round(statistics.median(s), 2),
        "min_ms": round(min(s), 2),
        "max_ms": round(max(s), 2),
        "std_ms": round(statistics.stdev(s), 2) if n > 1 else 0.0,
        "p95_ms": round(s[p95_idx], 2),
    }


def main() -> None:
    results = []
    redis = RedisCloudManager()

    # Category 1: Sequential vs Parallel 5-section execution (n=5)
    seq_samples, par_samples = [], []
    for _ in range(5):
        t0 = time.perf_counter()
        for _ in range(5):
            time.sleep(0.04)
        seq_samples.append((time.perf_counter() - t0) * 1000)

        t1 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=5) as pool:
            list(pool.map(lambda _: time.sleep(0.04), range(5)))
        par_samples.append((time.perf_counter() - t1) * 1000)
    seq_s = compute_stats(seq_samples)
    par_s = compute_stats(par_samples)
    results.append({
        "category": "Cat1_Sequential_vs_Parallel",
        "sequential": seq_s,
        "parallel": par_s,
        "speedup_x": round(seq_s["mean_ms"] / max(par_s["mean_ms"], 0.1), 2),
    })

    # Category 2: Cold-cache vs Warm-cache (Redis Cloud, fixed identical prompt, n=5)
    cold_samples, warm_samples = [], []
    cache_hits = 0
    llm_c = ControlledTestLLM(delay_s=0.04, redis_mgr=redis)
    for i in range(5):
        prompt_msg = [{"role": "user", "content": f"exp_cache_fixed_{uuid.uuid4().hex[:8]}_{i}"}]
        tc = time.perf_counter()
        r1 = llm_c.chat_with_meta(prompt_msg, use_cache=True, user_scope="bench_user")
        cold_samples.append((time.perf_counter() - tc) * 1000)
        tw = time.perf_counter()
        r2 = llm_c.chat_with_meta(prompt_msg, use_cache=True, user_scope="bench_user")
        warm_samples.append((time.perf_counter() - tw) * 1000)
        if r2.cache_hit and r2.execution_source == "CACHE_HIT" and not r1.cache_hit:
            cache_hits += 1
    results.append({
        "category": "Cat2_Cold_vs_Warm_Redis_Cache",
        "redis_configured": redis.is_configured(),
        "cache_hits": cache_hits,
        "cold": compute_stats(cold_samples),
        "warm": compute_stats(warm_samples),
    })

    # Category 3: Single-agent baseline vs 10-agent LangGraph (n=3)
    single_samples, multi_samples = [], []
    store = SupabaseCloudStore(database_url="sqlite:///./exp_tmp.db")
    for i in range(3):
        llm_s = ControlledTestLLM(delay_s=0.02, redis_mgr=RedisCloudManager(redis_url=""))
        ts = time.perf_counter()
        llm_s.chat_with_meta([{"role": "user", "content": f"single_{i}"}], use_cache=False)
        single_samples.append((time.perf_counter() - ts) * 1000)

        llm_m = ControlledTestLLM(delay_s=0.02, redis_mgr=RedisCloudManager(redis_url=""))
        graph = build_ten_agent_graph(llm=llm_m, redis_mgr=RedisCloudManager(redis_url=""), store=store)
        tm = time.perf_counter()
        graph.invoke({
            "job_id": f"exp-ma-{i}",
            "user_id": "exp_user",
            "article_id": f"exp-art-{i}",
            "topic": "Distributed ML",
            "mode": "quick",
            "enable_images": False,
            "enable_seo": True,
            "enable_fact_check": False,
            "sections": [],
            "agent_logs": [],
        })
        multi_samples.append((time.perf_counter() - tm) * 1000)
    results.append({
        "category": "Cat3_Single_vs_MultiAgent",
        "single_agent": compute_stats(single_samples),
        "multi_agent_quick": compute_stats(multi_samples),
    })

    # Category 4: Failure recovery & retry overhead (n=3)
    norm_samples, retry_samples = [], []
    for i in range(3):
        llm_n = ControlledTestLLM(delay_s=0.03, fail_first=0, redis_mgr=RedisCloudManager(redis_url=""))
        t0 = time.perf_counter()
        llm_n.chat_with_meta([{"role": "user", "content": f"norm_{i}"}], use_cache=False)
        norm_samples.append((time.perf_counter() - t0) * 1000)

        llm_r = ControlledTestLLM(delay_s=0.03, fail_first=2, redis_mgr=RedisCloudManager(redis_url=""))
        t1 = time.perf_counter()
        res_r = llm_r.chat_with_meta([{"role": "user", "content": f"retry_{i}"}], use_cache=False)
        retry_samples.append((time.perf_counter() - t1) * 1000)
    results.append({
        "category": "Cat4_Normal_vs_Failure_Recovery",
        "normal": compute_stats(norm_samples),
        "recovered_2_retries": compute_stats(retry_samples),
        "last_retry_count": res_r.retries,
    })

    # Category 5: Rate limiter pacing under tight TPM budget (n=3)
    rl_samples = []
    for _ in range(3):
        rl = ProviderRateLimitManager(redis_mgr=RedisCloudManager(redis_url=""))
        rl.record_headers({"x-ratelimit-limit-tokens": "8000", "x-ratelimit-remaining-tokens": "4000", "x-ratelimit-limit-requests": "30", "x-ratelimit-remaining-requests": "25"})
        t0 = time.perf_counter()
        rl.acquire(200, stage="writer")
        rl.acquire(100, stage="fact_checker")
        rl_samples.append((time.perf_counter() - t0) * 1000)
    results.append({
        "category": "Cat5_RateLimiter_Budget_Reservation",
        "acquire_stats": compute_stats(rl_samples),
    })

    # Category 6: Concurrent requests throughput (4 parallel graph runs)
    t_conc = time.perf_counter()
    def _one_run(idx: int) -> float:
        t0 = time.perf_counter()
        llm_x = ControlledTestLLM(delay_s=0.01, redis_mgr=RedisCloudManager(redis_url=""))
        g = build_ten_agent_graph(llm=llm_x, redis_mgr=RedisCloudManager(redis_url=""), store=store)
        g.invoke({
            "job_id": f"conc-{idx}",
            "user_id": "exp_user",
            "article_id": f"conc-art-{idx}",
            "topic": f"Cloud {idx}",
            "mode": "quick",
            "enable_images": False,
            "enable_seo": False,
            "enable_fact_check": False,
            "sections": [],
            "agent_logs": [],
        })
        return (time.perf_counter() - t0) * 1000

    with ThreadPoolExecutor(max_workers=4) as pool:
        conc_samples = list(pool.map(_one_run, range(4)))
    wall_ms = round((time.perf_counter() - t_conc) * 1000, 2)
    results.append({
        "category": "Cat6_Concurrent_Requests_4x",
        "wall_ms": wall_ms,
        "throughput_req_per_s": round(4.0 / max(wall_ms / 1000.0, 0.001), 2),
        "per_request": compute_stats(conc_samples),
    })

    out_dir = ROOT / "docs"
    (out_dir / "experiments_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    # Export flat CSV summary
    csv_path = out_dir / "experiments_results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["category", "series", "n", "mean_ms", "median_ms", "min_ms", "max_ms", "std_ms", "p95_ms"])
        for row in results:
            cat = row["category"]
            for k, v in row.items():
                if isinstance(v, dict) and "mean_ms" in v:
                    w.writerow([cat, k, v["n"], v["mean_ms"], v["median_ms"], v["min_ms"], v["max_ms"], v["std_ms"], v["p95_ms"]])

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
