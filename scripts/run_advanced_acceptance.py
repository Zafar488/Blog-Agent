from __future__ import annotations

import time
import httpx

BASE = "http://127.0.0.1:8010"

reg = httpx.post(
    f"{BASE}/api/v1/auth/register",
    json={
        "email": f"adv_{int(time.time())}@example.com",
        "password": "Password123!",
        "full_name": "Adv User",
        "workspace_name": "Adv WS",
    },
    timeout=15.0,
)
print("REG:", reg.status_code)
tok = reg.json()["access_token"]
headers = {"Authorization": f"Bearer {tok}"}

gen = httpx.post(
    f"{BASE}/api/v1/articles/generate",
    headers=headers,
    json={
        "topic": "Federated Learning and Distributed AI in Cloud Computing Environments",
        "audience": "Computer Science University Students",
        "language": "English",
        "tone": "Academic",
        "category": "System Design",
        "word_count": 1200,
        "research_depth": "deep",
        "mode": "advanced",
        "primary_keyword": "Federated Learning in Cloud Computing",
        "secondary_keywords": ["Distributed AI", "Edge Computing", "Cloud Infrastructure"],
        "source_requirements": "Prefer reliable technical documentation and primary research sources.",
        "enable_images": True,
        "enable_seo": True,
        "enable_fact_check": True,
        "bypass_cache": True,
    },
    timeout=15.0,
)
print("GEN:", gen.status_code, gen.json())
jid = gen.json()["job_id"]
aid = gen.json()["article_id"]

st = {}
for _ in range(60):
    st = httpx.get(f"{BASE}/api/v1/jobs/{jid}", headers=headers, timeout=10.0).json()
    if st["status"] in ("completed", "failed"):
        break
    time.sleep(2)
print("JOB:", st)

ag = httpx.get(f"{BASE}/api/v1/agents/status?job_id={jid}", headers=headers, timeout=10.0).json()
for a in ag["agents"]:
    print(
        f"{a['agent_name']} | {a['status']} | {a.get('execution_source')} | "
        f"{a.get('model')} | {a.get('duration_ms')}ms | in={a.get('input_tokens')} "
        f"out={a.get('output_tokens')} tot={a.get('tokens_used')} | words={a.get('word_count')}"
    )

qual = httpx.get(f"{BASE}/api/v1/quality/{aid}", headers=headers, timeout=10.0).json()
print("QUALITY:", qual["report"]["total_score"] if qual["report"] else None)
print("CLAIMS:", [(c["status"], c["claim_text"][:60]) for c in qual["claims"]])

art = httpx.get(f"{BASE}/api/v1/articles/{aid}", headers=headers, timeout=10.0).json()
print("ART_WORDS:", art["word_count"], "TITLE:", art["title"])
