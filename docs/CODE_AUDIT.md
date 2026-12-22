# Forensic Code Audit (`docs/CODE_AUDIT.md`)

**Audit Date:** 2026-12-20  
**Scope:** `blog_agent_backend.py`, `blog_agent_frontend.py`, `README.md`

---

## 1. Execution Flow Map (Baseline)

1. User enters `topic` and `as_of` in Streamlit sidebar (`blog_agent_frontend.py:349-351`).
2. Clicking **Generate Blog** calls `try_stream(app, inputs)` (`blog_agent_frontend.py:457`).
3. `blog_agent_backend.py` compiles a LangGraph `StateGraph(State)`:
   - `START -> router_node` (Groq `ChatGroq` structured output `RouterDecision`)
   - `route_next`: `"research"` if `needs_research` else `"orchestrator"`
   - `research_node`: sequential `TavilySearchResults` per query -> Groq `EvidencePack` -> URL dedup -> `open_book` date filter
   - `orchestrator_node`: Groq structured output `Plan` (5–9 `Task` sections)
   - `fanout`: `Send("worker", payload)` for every `Task`
   - `worker_node`: Groq `llm.invoke()` returning `{"sections": [(task.id, section_md)]}`
   - `reducer_subgraph`: `merge_content` -> `decide_images` -> `generate_and_place_images` -> `END`
4. `generate_and_place_images()` writes images to `./images/<filename>` and Markdown to `./<slug>.md`.
5. `blog_agent_frontend.py` renders tabs (`Plan`, `Evidence`, `Markdown Preview`, `Images`, `Logs`) and provides `Download Markdown`, `Download Bundle`, and `Download Images (zip)`.

---

## 2. Prioritized Findings

### P0 — Critical (Data Integrity, Cost, Security, Correctness)

| ID | Location | Finding | Impact |
| --- | --- | --- | --- |
| **P0-1** | `blog_agent_frontend.py:52-82` (`try_stream`) | `stream(..., stream_mode="updates")` completes, then immediately calls `graph_app.invoke(inputs)` on line 60. Same in `stream_mode="values"` (lines 67–69). Bare `except Exception: pass` swallows streaming errors and re-runs the entire graph up to 3 times. | **2x–3x duplicate paid API calls** (Groq, Tavily, Gemini) on every run; no idempotency key; duplicate clicks or page refreshes restart generation. |
| **P0-2** | `blog_agent_backend.py:108,500,563` | `State` defines `md_with_placeholder` (singular), while `decide_images()` returns `md_with_placeholders` (plural) and `generate_and_place_images()` reads `md_with_placeholders`. LangGraph drops undeclared state keys. | **Silent functional failure:** `md_with_placeholders` is lost on state merge, falling back to `merged_md` without placeholders; generated images are never inserted into the article. |
| **P0-3** | `blog_agent_backend.py:572-600`, `blog_agent_frontend.py:30-50,164-168` | Global `./images/` directory and `./*.md` root storage. `bundle_zip()` and `images_zip()` zip all files in `images/`. `list_past_blogs()` lists all `*.md` in CWD (including `README.md`). | **Cross-article & cross-user data leakage**; filename collisions overwrite existing articles; `if not out_path.exists()` reuses stale images from unrelated articles. |
| **P0-4** | `blog_agent_backend.py:578`, `blog_agent_frontend.py:101-103` | LLM-generated `spec["filename"]` is joined directly to `images_dir` without path traversal sanitization; `_resolve_image_path` has no root-jail check. | **Arbitrary file write/read** if model output or untrusted Markdown contains `../` or absolute paths. |
| **P0-5** | `blog_agent_backend.py:114-117` | `llm = ChatGroq(...)` is instantiated at module import time. | **Startup crash** whenever `GROQ_API_KEY` is missing or invalid; prevents graceful health checks, config validation, and testing without live keys. |

### P1 — High (Reliability, Security, Maintainability)

| ID | Location | Finding | Impact |
| --- | --- | --- | --- |
| **P1-1** | `blog_agent_frontend.py:514-516,323-331` | Unescaped model/plan fields (`audience`, `tone`, `blog_kind`) interpolated into HTML with `unsafe_allow_html=True`. | **Stored/Reflected XSS** via crafted topic or adversarial LLM output. |
| **P1-2** | `blog_agent_backend.py:227-238` | Raw Tavily snippets/titles are interpolated into LLM prompts with no prompt-injection boundary or content sanitization. | **Prompt injection** from untrusted web content. |
| **P1-3** | `blog_agent_backend.py:40-42` | `Task.tags` is declared twice (line 40 with wrong description copied from `target_words`, overwritten on line 42). | Schema ambiguity and bad tool-calling descriptions for structured output. |
| **P1-4** | `blog_agent_backend.py:220-221,340-354` | Sequential Tavily queries in `research_node`; unbounded parallel `Send("worker")` fan-out with no concurrency cap, retry policy, timeout, or token budget. | Slow research, provider 429 rate-limit failures, and no partial-failure recovery. |
| **P1-5** | Repository root | No `requirements.txt`, `pyproject.toml`, `.env.example`, or `.gitignore` present in the repository (despite `README.md` referencing them). | Non-reproducible builds and risk of accidental `.env` commit. |

### P2 — Medium (Architecture & Scalability)

| ID | Location | Finding | Impact |
| --- | --- | --- | --- |
| **P2-1** | `blog_agent_frontend.py:17` | Streamlit imports `blog_agent_backend.app` directly in-process. | Tight coupling; cannot scale workers, persist jobs, or support SSE/async clients. |
| **P2-2** | Entire repo | No database, no authentication, no workspace isolation, no RBAC, no job persistence or checkpoints. | Single-user prototype only; unsuitable for multi-tenant SaaS. |
| **P2-3** | `blog_agent_backend.py` | No fact verification, SEO scoring, originality check, brand voice, knowledge base RAG, or CMS publishing. | Limited to single-shot draft generation. |

### P3 — Low (DX, Observability, Testing)

| ID | Location | Finding | Impact |
| --- | --- | --- | --- |
| **P3-1** | Entire repo | Zero unit, integration, or E2E tests. | Regressions go undetected. |
| **P3-2** | `blog_agent_backend.py` | No structured logging, request IDs, token/cost tracking, or OpenTelemetry hooks. | No visibility into AI spend or failure root causes. |
