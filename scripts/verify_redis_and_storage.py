from __future__ import annotations

import json
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.cloud_blog.agents import LLMClient
from src.cloud_blog.redis_store import RedisCloudManager
from src.cloud_blog.supabase_store import SupabaseCloudStore


def run_redis_six_tests() -> dict:
    redis = RedisCloudManager()
    assert redis.is_configured(), "REDIS_URL must be configured"
    ping_ok, ping_ms = redis.ping()
    assert ping_ok, f"Redis PING failed: {redis.last_error}"

    calls = {"count": 0}
    client = LLMClient(redis_mgr=redis)

    # Wrap httpx.post only to count real outbound calls while still calling real Groq once per miss
    import httpx
    orig_post = httpx.post

    def counted_post(*args, **kwargs):
        calls["count"] += 1
        return orig_post(*args, **kwargs)

    httpx.post = counted_post
    try:
        uniq = uuid.uuid4().hex[:10]
        msg_a = [{"role": "user", "content": f"Reply with the single word: REDIS_OK_{uniq}"}]
        msg_b = [{"role": "user", "content": f"Reply with the single word: OTHER_TOPIC_{uniq}"}]

        # TEST 1: Unique cold request
        t1 = client.chat_with_meta(msg_a, max_tokens=256, use_cache=True, user_scope=f"user_1_{uniq}")
        assert t1.execution_source == "LIVE_LLM" and not t1.cache_hit and calls["count"] == 1

        # TEST 2: Repeat identical eligible request -> CACHE_HIT, 0 additional Groq calls
        t2 = client.chat_with_meta(msg_a, max_tokens=256, use_cache=True, user_scope=f"user_1_{uniq}")
        assert t2.execution_source == "CACHE_HIT" and t2.cache_hit and calls["count"] == 1

        # TEST 3: Change topic -> cache miss
        t3 = client.chat_with_meta(msg_b, max_tokens=256, use_cache=True, user_scope=f"user_1_{uniq}")
        assert t3.execution_source == "LIVE_LLM" and not t3.cache_hit and calls["count"] == 2

        # TEST 4: Change user identity -> no cross-user cache reuse
        t4 = client.chat_with_meta(msg_a, max_tokens=256, use_cache=True, user_scope=f"user_2_{uniq}")
        assert t4.execution_source == "LIVE_LLM" and not t4.cache_hit and calls["count"] == 3

        # TEST 5: Expire an isolated Redis cache entry (TTL=1s) -> miss after expiry
        exp_key = f"exp_test_{uniq}"
        redis.set_json("test_phase1_exp", exp_key, {"v": 1}, ttl_seconds=1)
        assert redis.get_json("test_phase1_exp", exp_key) == {"v": 1}
        time.sleep(1.5)
        assert redis.get_json("test_phase1_exp", exp_key) is None

        # TEST 6: Explicit bypass_cache (use_cache=False) -> LIVE_LLM
        t6 = client.chat_with_meta(msg_a, max_tokens=256, use_cache=False, user_scope=f"user_1_{uniq}")
        assert t6.execution_source == "LIVE_LLM" and not t6.cache_hit and calls["count"] == 4

        return {
            "redis_ping_ms": ping_ms,
            "total_groq_calls": calls["count"],
            "test1_cold": {"source": t1.execution_source, "tokens": t1.total_tokens},
            "test2_warm": {"source": t2.execution_source, "cache_hit": t2.cache_hit, "ms": t2.duration_ms},
            "test3_topic_change": {"source": t3.execution_source},
            "test4_user_isolation": {"source": t4.execution_source},
            "test5_ttl_expiry": "PASS",
            "test6_bypass_cache": {"source": t6.execution_source},
            "redis_stats": redis.stats(),
        }
    finally:
        httpx.post = orig_post


def run_supabase_storage_test() -> dict:
    store = SupabaseCloudStore(database_url="sqlite:///./contentpulse_e2e.db")
    if not store.supabase_url or not store.service_key:
        return {"status": "BLOCKED", "reason": "SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY missing"}

    import httpx
    obj_path = f"test_phase2/{uuid.uuid4().hex[:8]}.txt"
    payload = b"ContentPulse Supabase Storage Verification Bytes"

    # Upload
    up_url = f"{store.supabase_url}/storage/v1/object/{store.bucket}/{obj_path}"
    r_up = httpx.post(
        up_url,
        headers={
            "Authorization": f"Bearer {store.service_key}",
            "apikey": store.service_key,
            "Content-Type": "text/plain",
            "x-upsert": "true",
        },
        content=payload,
        timeout=15.0,
    )
    if r_up.status_code not in (200, 201):
        return {"status": "FAILED", "stage": "upload", "http_status": r_up.status_code, "detail": r_up.text[:250]}

    # Signed URL + Download & byte validation
    signed_url = store.upload_image_to_supabase(obj_path, payload, content_type="text/plain")
    downloaded_ok = False
    if signed_url:
        r_dl = httpx.get(signed_url, timeout=15.0)
        downloaded_ok = (r_dl.status_code == 200 and r_dl.content == payload)

    # Cleanup
    r_del = httpx.delete(
        up_url,
        headers={"Authorization": f"Bearer {store.service_key}", "apikey": store.service_key},
        timeout=15.0,
    )
    return {
        "status": "PASS" if (signed_url and downloaded_ok) else "PARTIAL",
        "bucket": store.bucket,
        "upload_status": r_up.status_code,
        "signed_url_generated": bool(signed_url),
        "bytes_validated": downloaded_ok,
        "cleanup_status": r_del.status_code,
    }


if __name__ == "__main__":
    out = {
        "redis_6_tests": run_redis_six_tests(),
        "supabase_storage_test": run_supabase_storage_test(),
    }
    print(json.dumps(out, indent=2))
