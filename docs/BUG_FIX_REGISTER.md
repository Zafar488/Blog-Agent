# Repair register

Paths for API entries refer to backend/app/api/v1/cloud_platform.py. Graph entries refer to src/cloud_blog/agents.py. Frontend paths start at frontend/src.

|ID|Severity|Location|Observed cause and correction|Evidence|
|---|---|---|---|---|
|01|Critical|API retry_user_job and _execute_ten_agent_job|Unconditional dispatch allowed repeat execution. Conditional queued claim and retry state checks reject active or successful jobs.|PASS - AUTOMATED TEST VERIFIED, test_generation_attempt_ownership|
|02|Critical|API cancel_user_job and worker|Stale worker could publish after cancellation. Guard writes by running status and attempt time. Synchronize article state.|PASS - AUTOMATED TEST VERIFIED, cancellation inside graph|
|03|High|API generate_article|Concurrent idempotency conflict could throw. Roll back loser and return winning job.|PARTIALLY VERIFIED, sequential replay tested|
|04|High|API progress callback|Sequence restarted on retry and usage was saved only at success. Continue sequence and increment with committed events.|PASS - AUTOMATED TEST VERIFIED, retry and event checks|
|05|High|Graph editor_node|Provider failure lost usable prose. Preserve draft with failed editor status and flag review.|PASS - CONTROLLED TEST ONLY, limited editor fixture|
|06|High|API worker and graph archive|Empty output and failed archive could appear successful. Reject empty text, expose archive errors and review warnings.|PARTIALLY VERIFIED, empty and warning cases tested|
|07|Medium|Graph chat_with_meta|Cache ignored token ceiling and finish reason. Include both in request identity or response metadata. Bound retries and avoid immediate repeat on long cooldown.|PARTIALLY VERIFIED, changed token cap tested|
|08|Medium|tests/test_forensic_regressions.py|Fixed expected count omitted length correction. Count calls and reconcile log usage.|PASS - AUTOMATED TEST VERIFIED|
|09|High|app/generator/page.tsx and lib/api.ts|Refresh duplicated logs and stream closure ended monitoring early. Replay once, poll persisted status and clear job references on logout. Expose retry.|PARTIALLY VERIFIED, live refresh and API retry|
|10|Medium|lib/sse.ts|Split CRLF emitted false frame boundaries. Consume paired LF across chunks.|PASS - AUTOMATED TEST VERIFIED, bytewise stream|
|11|High|components/TipTapEditor.tsx and API preview_revision|Fabricated selection previews replaced by workspace-scoped provider calls and guarded text replacement. Verification directs users to Quality.|PASS - CONTROLLED TEST ONLY, API fixture|
|12|Medium|app/articles/[id]/page.tsx|HTTP failures could download as documents. Reject error responses.|PARTIALLY VERIFIED, five successful downloads|
|13|Medium|app/cloud/page.tsx and backend/app/database/session.py|Fixed Supabase label misrepresented SQLite. Use dialect and configured mode. Hide missing latency.|PASS - AUTOMATED TEST VERIFIED, cloud route|
|14|High|API run_benchmark and app/benchmarks/page.tsx|Selections relabeled identical timings. Use explicit synthetic tasks, Redis reads and injected faults. Report baseline and comparison.|PASS - CONTROLLED TEST ONLY, controlled-runs.json|
|15|High|infrastructure/backend.Dockerfile and frontend.Dockerfile|Missing graph source and late API setting. Copy src and set public origin before build.|BLOCKED, Docker engine|
|16|High|scripts/browser_e2e.py|Obsolete routes and unconditional success masked failures. Bind assertions to job, version, downloads and login.|PASS - AUTOMATED TEST VERIFIED, 21 checks|
|17|Medium|API GenerateArticleRequest|Static research date grew stale. Default to UTC request date.|PARTIALLY VERIFIED|
|18|Medium|backend/app/core/logging.py|HTTP client info logs could include signed URLs. Suppress routine HTTPX request logging.|PARTIALLY VERIFIED|
