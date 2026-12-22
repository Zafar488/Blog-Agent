# Viva Questions & Answers (`docs/VIVA_QUESTIONS.md`)

1. **What is the title and core objective of your project?**  
   *Cloud-Based Multi-Agent AI Blogging System Using LangGraph and AWS*. It demonstrates multi-agent AI orchestration, parallel execution, cloud database persistence, Redis caching, fault tolerance, and containerized AWS deployment.
2. **Why did you use LangGraph instead of a single LLM prompt?**  
   LangGraph models the workflow as a stateful directed graph with conditional routing, parallel `Send` fan-out/fan-in, and per-node telemetry.
3. **What are the 10 agents in your system?**  
   Supervisor, Research, Content Planner, SEO Analyzer, Parallel Writer, Fact Checker, Professional Editor, Image Generator, Quality Evaluator, and Export & Storage.
4. **How does the Supervisor agent prevent infinite loops and runaway costs?**  
   It enforces `token_budget`, `max_revisions=2`, and tracks execution state per job.
5. **What bug existed in the original `try_stream()` function and how did you fix it?**  
   It called `stream()` and then `invoke()` again, doubling paid API calls. The fix accumulates state directly from `stream()` in one pass.
6. **How does Parallel Writer achieve concurrency?**  
   LangGraph's `Send("parallel_writer", payload)` fans out each planned section concurrently and reduces results into `sections` via `operator.add`.
7. **How do you guarantee deterministic section ordering after parallel execution?**  
   Each section returns `(section_id, markdown)` and is sorted by `section_id` before merging.
8. **How does your system prevent hallucinated citations?**  
   The Fact Checker extracts all Markdown URLs and checks them against the retrieved Tavily evidence URLs, flagging any unverified URL as `unsupported`.
9. **Why is Redis Cloud used in this architecture?**  
   For research query caching, LLM response caching, rate limiting, distributed locking, job progress tracking, and hit/miss telemetry.
10. **What happens if Redis Cloud becomes temporarily unavailable?**  
    `RedisCloudManager` catches connection/timeout exceptions, logs `last_error`, and gracefully degrades (cache miss / fail-open rate limit) without crashing generation.
11. **How does cached research respect freshness (`as_of` date)?**  
    The cache key hashes `(query, as_of, research_depth)` with a bounded TTL (3600s), so different dates never collide.
12. **Why did you choose Supabase PostgreSQL over local SQLite for cloud deployment?**  
    Supabase provides managed PostgreSQL, connection pooling, SSL enforcement, multi-user persistence, and object storage (`Supabase Storage`).
13. **How did you handle SSL and IPv4/IPv6 connectivity for Supabase on Windows?**  
    `normalize_db_url()` enforces `sslmode=require`, `connect_timeout=10`, `postgresql+psycopg://`, and resolves an IPv4 `hostaddr` when available.
14. **How is user data isolated in the database and filesystem?**  
    Every article and job is scoped by `user_id` in PostgreSQL, and local assets are stored under `storage/<user_id>/<article_id>/assets`.
15. **How did you fix the shared `images/` ZIP leakage bug?**  
    `bundle_zip()` now only reads from the target article's isolated `assets_dir`, never a global `images/` folder.
16. **How do you prevent path traversal attacks on image filenames?**  
    `_sanitize_filename()` strips directory components and blocks `..`; `_resolve_image_path()` verifies canonical path containment.
17. **What happens if Gemini image generation fails?**  
    `image_generator_node` catches the error, records `Failed` status with a redacted message, and preserves the written article.
18. **How are generated images optimized before storage?**  
    `_compress_image_bytes()` resizes oversized images with Pillow (`max_width=1280`) and optimizes PNG output.
19. **Why are Mermaid diagrams used alongside Gemini images?**  
   Mermaid renders precise technical diagrams deterministically without generative text artifacts.
20. **How does the Quality Evaluator score articles?**  
    It computes a 100-point rubric across factual support, structure, SEO, source quality, readability, and formatting, labeled as an internal assessment.
21. **Why are exports (MD, PDF, DOCX, HTML, ZIP) implemented deterministically without an LLM?**  
    Deterministic Python (`reportlab`, `zipfile`, `html.escape`) is faster, zero-cost, reproducible, and immune to formatting hallucinations.
22. **How do you prevent XSS in HTML exports and Streamlit?**  
    All dynamic text is escaped via `html.escape()`.
23. **How do you protect against prompt injection from web search results?**  
    Untrusted snippets are bounded in data tags and never allowed to execute tools or override system instructions.
24. **How are API keys protected from appearing in logs or Docker images?**  
    `redact_secrets()` masks `gsk_`, `tvly-`, `AIza`, JWTs, and DB passwords; `.env` is excluded via `.gitignore` and `.dockerignore`.
25. **What is the role of Nginx in your Docker Compose setup?**  
    Nginx acts as a reverse proxy on port 80 forwarding `/` to Next.js (`frontend:3000`) and `/api/` (including SSE streams with `proxy_buffering off`) to FastAPI (`backend:8000`).
26. **Why does `docker-compose.yml` not include a local PostgreSQL or Redis container?**  
    To follow cloud best practices and connect directly to external managed Supabase and Redis Cloud without duplicate databases.
27. **How does the system handle rate limits (HTTP 429) from Groq?**  
    `LLMClient.chat()` uses bounded retries with exponential backoff and random jitter.
28. **What is a circuit breaker and how is it used here?**  
    `CircuitBreaker` tracks consecutive failures and opens temporarily (`closed -> open -> half_open`) to prevent cascading timeouts.
29. **How is the public Streamlit UI protected from unauthorized API credit consumption?**  
    An authentication gate (`app_auth_passcode`) and per-user Redis rate limiting (`check_rate_limit`).
30. **What are the three generation modes and when should each be used?**  
    `quick` (fast, no search/images), `standard` (research + parallel writing + SEO + editing), `advanced` (full 10-agent pipeline with fact-check + images).
31. **What metrics does the Multi-Agent Monitor display?**  
    Agent name, status, start/completion time, duration (ms), tokens used, retries, summary, errors, and a Plotly DAG.
32. **How does the controlled benchmark module avoid fabricated results?**  
    `run_controlled_benchmark()` executes identical tasks sequentially and in parallel using `time.perf_counter()` and exports real CSV/JSON data.
33. **How does the system measure CPU and memory utilization?**  
    Using `psutil.cpu_percent()` and `psutil.virtual_memory().percent` on the Cloud Monitoring page.
34. **What is the purpose of `idempotency_key` in generation jobs?**  
    It uniquely identifies a logical generation request so duplicate clicks or retries do not create duplicate jobs.
35. **How does `scripts/check_integrations.py` verify Redis Cloud?**  
    It executes `PING`, `SET` with a 30s TTL, `GET`, `TTL`, and `DELETE` on an isolated temporary key.
36. **How does `scripts/check_integrations.py` verify Gemini without wasting paid image credits?**  
    It authenticates and calls `client.models.list()` to verify `gemini-2.5-flash-image` availability without generating an image.
37. **What happens during `pytest` so tests don't require live paid APIs?**  
    Unit/integration tests use `MockLLMClient`, isolated `tmp_path` SQLite DBs, and `monkeypatch` while live checks live in `scripts/check_integrations.py`.
38. **How would you deploy this project to AWS EC2 Ubuntu?**  
    Launch an Ubuntu EC2 instance, open ports 22/80/443, copy `.env`, and run `./scripts/start_ubuntu.sh` (`docker compose up --build -d`).
39. **How do you enable HTTPS on AWS EC2?**  
    Install Certbot (`python3-certbot-nginx`) and run `sudo certbot --nginx -d <domain>`.
40. **How do you back up and restore the cloud database?**  
    Use `pg_dump -Fc "$DATABASE_URL" > backup.dump` and `pg_restore -d "$DATABASE_URL" backup.dump`.
