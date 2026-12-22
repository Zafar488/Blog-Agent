from __future__ import annotations

import html
import json
import os
import re
import sys
import time
import uuid
import zipfile
from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

_ROOT = Path(__file__).resolve().parent
for _p in (str(_ROOT), str(_ROOT / "backend"), str(_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pandas as pd
import plotly.graph_objects as go
import psutil
import streamlit as st

from src.cloud_blog.agents import BlogGraphState, build_ten_agent_graph
from src.cloud_blog.benchmark import benchmark_to_csv, benchmark_to_json, run_controlled_benchmark
from src.cloud_blog.config import get_cloud_settings
from src.cloud_blog.redis_store import RedisCloudManager
from src.cloud_blog.supabase_store import (
    CBArticle,
    CBGenerationJob,
    CBQualityReport,
    CBResearchSource,
    SupabaseCloudStore,
)
from app.services.export import export_docx_bytes, export_pdf_bytes, markdown_to_safe_html


# ==============================================================================
# Core Helpers (Preserved & Tested)
# ==============================================================================
def safe_slug(title: str) -> str:
    s = title.strip().lower()
    s = re.sub(r"[^a-z0-9 _-]+", "", s)
    s = re.sub(r"\s+", "_", s).strip("_")
    return s or "blog"


def bundle_zip(md_text: str, md_filename: str, assets_dir: Optional[Path]) -> bytes:
    """Create a ZIP containing only the target article Markdown and its isolated assets."""
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(Path(md_filename).name, md_text.encode("utf-8"))
        if assets_dir and assets_dir.exists() and assets_dir.is_dir():
            resolved_assets = assets_dir.resolve()
            for p in resolved_assets.rglob("*"):
                if p.is_file():
                    rel = p.resolve().relative_to(resolved_assets)
                    z.write(p, arcname=str(Path("assets") / rel))
    return buf.getvalue()


def images_zip(assets_dir: Optional[Path]) -> Optional[bytes]:
    """Create a ZIP containing only the images inside the isolated assets_dir."""
    if not assets_dir or not assets_dir.exists() or not assets_dir.is_dir():
        return None
    resolved_assets = assets_dir.resolve()
    files = [p for p in resolved_assets.rglob("*") if p.is_file()]
    if not files:
        return None
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for p in files:
            rel = p.resolve().relative_to(resolved_assets)
            z.write(p, arcname=str(rel))
    return buf.getvalue()


def extract_latest_state(current_state: Dict[str, Any], step_payload: Any) -> Dict[str, Any]:
    if isinstance(step_payload, dict):
        if len(step_payload) == 1 and isinstance(next(iter(step_payload.values())), dict):
            items = next(iter(step_payload.values())).items()
        else:
            items = step_payload.items()
        for k, v in items:
            if k in ("sections", "agent_logs") and isinstance(v, list):
                existing = list(current_state.get(k) or [])
                existing.extend(v)
                current_state[k] = existing
            else:
                current_state[k] = v
    return current_state


def try_stream(graph_app, inputs: Dict[str, Any]) -> Iterator[Tuple[str, Any]]:
    """
    Execute the graph exactly ONCE via stream(), accumulating the final state
    from streamed updates so paid API calls are never duplicated.
    """
    accumulated: Dict[str, Any] = dict(inputs)
    yielded_any = False

    try:
        for step in graph_app.stream(inputs, stream_mode="updates"):
            yielded_any = True
            accumulated = extract_latest_state(accumulated, step)
            yield ("updates", step)
        yield ("final", accumulated)
        return
    except Exception as exc:
        if yielded_any:
            yield ("error", f"Generation interrupted after partial execution: {exc}")
            return

    try:
        last_values: Optional[Dict[str, Any]] = None
        for step in graph_app.stream(inputs, stream_mode="values"):
            yielded_any = True
            last_values = step
            yield ("values", step)
        yield ("final", last_values if last_values is not None else accumulated)
        return
    except Exception as exc:
        if yielded_any:
            yield ("error", f"Generation interrupted during value stream: {exc}")
            return

    try:
        out = graph_app.invoke(inputs)
        yield ("final", out)
    except Exception as e:
        yield ("error", str(e))


def _resolve_image_path(src: str, base_dir: Optional[Path] = None) -> Optional[Path]:
    raw = src.strip()
    if not raw or ".." in Path(raw).parts or Path(raw).is_absolute():
        return None
    clean = raw[2:] if raw.startswith("./") else raw
    root = (base_dir or Path(os.environ.get("STORAGE_ROOT", "storage"))).resolve()
    candidate = (root / clean).resolve()
    if root not in candidate.parents and candidate != root:
        return None
    return candidate


# ==============================================================================
# Plotly Workflow Diagram for Multi-Agent Monitor
# ==============================================================================
WORKFLOW_NODES = [
    ("1. Supervisor", 0, 2),
    ("2. Research", 1, 2),
    ("3. Content Planner", 2, 2),
    ("4. SEO Analyzer", 3, 2),
    ("5. Parallel Writer", 4, 2),
    ("6. Fact Checker", 5, 2),
    ("7. Professional Editor", 6, 2),
    ("8. Image Generator", 7, 2),
    ("9. Quality Evaluator", 8, 2),
    ("10. Export & Storage", 9, 2),
]

STATUS_COLORS = {
    "Completed": "#16a34a",
    "Running": "#2563eb",
    "Retrying": "#f59e0b",
    "Failed": "#dc2626",
    "Skipped": "#64748b",
    "Cancelled": "#94a3b8",
    "Pending": "#cbd5e1",
}


def build_workflow_diagram(agent_logs: List[Dict[str, Any]]) -> go.Figure:
    status_by_prefix: Dict[str, str] = {}
    for log in agent_logs:
        name = str(log.get("agent_name", ""))
        st_val = str(log.get("status", "Pending"))
        if name.startswith("5. Writer"):
            status_by_prefix["5. Parallel Writer"] = st_val
        else:
            status_by_prefix[name] = st_val

    xs = [n[1] for n in WORKFLOW_NODES]
    ys = [n[2] for n in WORKFLOW_NODES]
    labels = [n[0] for n in WORKFLOW_NODES]
    statuses = [status_by_prefix.get(n[0], "Pending") for n in WORKFLOW_NODES]
    colors = [STATUS_COLORS.get(s, "#cbd5e1") for s in statuses]

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=xs,
            y=ys,
            mode="lines+markers+text",
            line=dict(color="#94a3b8", width=2),
            marker=dict(size=28, color=colors, line=dict(width=2, color="#0f172a")),
            text=[f"{l.split('. ')[1]}<br>({s})" for l, s in zip(labels, statuses)],
            textposition="top center",
            hovertext=[f"{l}: {s}" for l, s in zip(labels, statuses)],
            hoverinfo="text",
        )
    )
    fig.update_layout(
        height=260,
        margin=dict(l=20, r=20, t=40, b=20),
        xaxis=dict(visible=False, range=[-0.6, 9.6]),
        yaxis=dict(visible=False, range=[1.4, 2.8]),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


# ==============================================================================
# Streamlit Application (Only executed when run via `streamlit run`)
# ==============================================================================
def run_streamlit_app() -> None:
    st.set_page_config(
        page_title="Cloud Multi-Agent AI Blogging System",
        page_icon="☁️",
        layout="wide",
    )

    settings = get_cloud_settings()

    if "theme" not in st.session_state:
        st.session_state["theme"] = "light"
    if "authenticated_user" not in st.session_state:
        st.session_state["authenticated_user"] = None
    if "last_run" not in st.session_state:
        st.session_state["last_run"] = None
    if "benchmark_results" not in st.session_state:
        st.session_state["benchmark_results"] = []

    @st.cache_resource
    def _get_store() -> SupabaseCloudStore:
        return SupabaseCloudStore()

    @st.cache_resource
    def _get_redis() -> RedisCloudManager:
        return RedisCloudManager()

    store = _get_store()
    redis = _get_redis()

    # Authentication Gate to protect paid API credits
    if not st.session_state["authenticated_user"]:
        st.title("☁️ Cloud-Based Multi-Agent AI Blogging System")
        st.caption("LangGraph • Groq • Tavily • Google Gemini • Supabase • Redis Cloud • AWS")
        with st.form("login_form"):
            uname = st.text_input("Username", value="student_demo")
            passcode = st.text_input("Access Passcode", type="password", help="Default local passcode: cloudblog-demo-2026")
            if st.form_submit_button("Sign In", type="primary"):
                if passcode == settings.app_auth_passcode and uname.strip():
                    st.session_state["authenticated_user"] = uname.strip()
                    st.rerun()
                else:
                    st.error("Invalid username or passcode.")
        return

    user_id = str(st.session_state["authenticated_user"])

    with st.sidebar:
        st.markdown("### ☁️ Cloud Blog Agent")
        st.caption(f"Signed in as `{html.escape(user_id)}`")
        page = st.radio(
            "Navigation",
            [
                "Dashboard",
                "Generate Article",
                "Multi-Agent Monitor",
                "Research Center",
                "Article Editor",
                "Article History",
                "Image Gallery",
                "Quality Reports",
                "Cloud Monitoring",
                "Settings",
            ],
        )
        st.divider()
        dark_mode = st.toggle("Dark Mode", value=(st.session_state["theme"] == "dark"))
        st.session_state["theme"] = "dark" if dark_mode else "light"
        if st.button("Sign Out", use_container_width=True):
            st.session_state["authenticated_user"] = None
            st.rerun()

    if st.session_state["theme"] == "dark":
        st.markdown(
            "<style>.stApp{background-color:#0f172a;color:#f8fafc;}</style>",
            unsafe_allow_html=True,
        )

    last_run: Optional[Dict[str, Any]] = st.session_state.get("last_run")

    # 1. Dashboard
    if page == "Dashboard":
        st.title("Cloud Multi-Agent Blogging Dashboard")
        db_ok, db_ms, _ = store.ping_db()
        red_ok, red_ms = redis.ping()
        with store.SessionLocal() as db:
            user = store.get_or_create_user(user_id)
            art_count = db.query(CBArticle).filter(CBArticle.user_id == user.id).count()
            job_count = db.query(CBGenerationJob).filter(CBGenerationJob.user_id == user.id).count()

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Your Articles", art_count)
        c2.metric("Generation Jobs", job_count)
        c3.metric("Database", f"OK ({db_ms} ms)" if db_ok else "Unavailable")
        c4.metric("Redis Cache", f"OK ({red_ms} ms)" if red_ok else "Fallback")

    # 2. Generate Article
    elif page == "Generate Article":
        st.title("Generate Article (10-Agent LangGraph)")
        with st.form("gen_form"):
            topic = st.text_area("Topic", placeholder="e.g., Serverless vs Containerized Microservices on AWS")
            c1, c2, c3 = st.columns(3)
            audience = c1.text_input("Target Audience", value="Cloud Computing Students & Engineers")
            language = c2.selectbox("Language", ["English", "Urdu", "Spanish", "French", "German"])
            tone = c3.selectbox("Writing Tone", ["Academic", "Professional", "Technical", "Conversational"])

            c4, c5, c6 = st.columns(3)
            article_type = c4.selectbox("Article Type", ["Explainer", "Tutorial", "Comparison", "System Design", "News Roundup"])
            word_count = c5.slider("Target Word Count", 400, 2500, 1200, step=100)
            research_depth = c6.selectbox("Research Depth", ["light", "standard", "deep"])

            c7, c8 = st.columns(2)
            mode = c7.selectbox("Generation Mode", ["quick", "standard", "advanced"], index=1)
            as_of = c8.date_input("As-of Date", value=date.today())

            t1, t2, t3 = st.columns(3)
            enable_images = t1.checkbox("Enable Image Generation", value=True)
            enable_seo = t2.checkbox("Enable SEO Analyzer", value=True)
            enable_fact_check = t3.checkbox("Enable Fact Checking", value=True)

            submit = st.form_submit_button("Run Multi-Agent Pipeline", type="primary")

        if submit:
            if not topic.strip():
                st.warning("Please enter a topic.")
                st.stop()
            if not redis.check_rate_limit(user_id, settings.rate_limit_per_minute):
                st.error("Rate limit exceeded. Please wait a minute before starting another run.")
                st.stop()

            job_id = str(uuid.uuid4())
            art_id = str(uuid.uuid4())
            inputs: BlogGraphState = {
                "job_id": job_id,
                "user_id": user_id,
                "article_id": art_id,
                "idempotency_key": uuid.uuid4().hex,
                "topic": topic.strip(),
                "audience": audience,
                "language": language,
                "tone": tone,
                "article_type": article_type,
                "target_words": word_count,
                "research_depth": research_depth,
                "mode": mode,
                "as_of": as_of.isoformat(),
                "enable_images": enable_images,
                "enable_seo": enable_seo,
                "enable_fact_check": enable_fact_check,
                "token_budget": settings.default_token_budget,
                "tokens_used": 0,
                "sections": [],
                "agent_logs": [],
            }
            graph = build_ten_agent_graph(redis_mgr=redis, store=store)
            progress = st.progress(0, text="Starting Supervisor...")
            diagram_slot = st.empty()
            t_start = time.perf_counter()

            for kind, payload in try_stream(graph, inputs):
                if kind == "updates":
                    cur_logs = st.session_state.get("_tmp_logs", [])
                    if isinstance(payload, dict):
                        for v in payload.values():
                            if isinstance(v, dict) and isinstance(v.get("agent_logs"), list):
                                cur_logs.extend(v["agent_logs"])
                    st.session_state["_tmp_logs"] = cur_logs
                    pct = min(95, int((len(cur_logs) / 10) * 100))
                    progress.progress(pct, text=f"Executed {len(cur_logs)} agent step(s)...")
                    diagram_slot.plotly_chart(build_workflow_diagram(cur_logs), use_container_width=True)
                elif kind == "final":
                    st.session_state["last_run"] = payload
                    st.session_state["_tmp_logs"] = []
                    progress.progress(100, text=f"Completed in {time.perf_counter() - t_start:.1f}s!")
                    st.success("Article generated! Inspect Multi-Agent Monitor, Article Editor, and Quality Reports.")
                elif kind == "error":
                    st.session_state["_tmp_logs"] = []
                    st.error(f"Pipeline error: {payload}")

    # 3. Multi-Agent Monitor
    elif page == "Multi-Agent Monitor":
        st.title("Real-Time Multi-Agent Monitor")
        if not last_run or not last_run.get("agent_logs"):
            st.info("Run an article generation job to inspect live agent execution telemetry.")
        else:
            logs = last_run["agent_logs"]
            st.plotly_chart(build_workflow_diagram(logs), use_container_width=True)
            st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True)

    # 4. Research Center
    elif page == "Research Center":
        st.title("Research Center")
        ev = (last_run or {}).get("evidence", [])
        if not ev:
            st.info("No research evidence in current session (Quick mode or no run yet).")
        else:
            st.dataframe(pd.DataFrame(ev), use_container_width=True, hide_index=True)

    # 5. Article Editor & Deterministic Exports
    elif page == "Article Editor":
        st.title("Article Editor & Export")
        md = (last_run or {}).get("final_md", "")
        if not md:
            st.info("Generate or load an article to edit and export.")
        else:
            edited = st.text_area("Markdown Content", value=md, height=450)
            if edited != md:
                last_run["final_md"] = edited
            title = (last_run.get("outline") or {}).get("blog_title", "article")
            slug = safe_slug(title)
            c1, c2, c3, c4, c5 = st.columns(5)
            c1.download_button("Markdown", data=edited.encode("utf-8"), file_name=f"{slug}.md", mime="text/markdown")
            c2.download_button("HTML", data=markdown_to_safe_html(title, edited).encode("utf-8"), file_name=f"{slug}.html", mime="text/html")
            c3.download_button("PDF", data=export_pdf_bytes(title, edited), file_name=f"{slug}.pdf", mime="application/pdf")
            c4.download_button("DOCX", data=export_docx_bytes(title, edited), file_name=f"{slug}.docx")
            art_dir = settings.storage_root / user_id / str(last_run.get("article_id", "")) / "assets"
            c5.download_button("ZIP Bundle", data=bundle_zip(edited, f"{slug}.md", art_dir), file_name=f"{slug}.zip", mime="application/zip")

    # 6. Article History
    elif page == "Article History":
        st.title("Article History (Supabase PostgreSQL)")
        with store.SessionLocal() as db:
            user = store.get_or_create_user(user_id)
            rows = db.query(CBArticle).filter(CBArticle.user_id == user.id).order_by(CBArticle.created_at.desc()).all()
        if not rows:
            st.info("No persisted articles found for your user.")
        else:
            df = pd.DataFrame([{"id": r.id, "title": r.title, "mode": r.mode, "words": r.word_count, "score": r.quality_score, "created_at": r.created_at} for r in rows])
            st.dataframe(df, use_container_width=True, hide_index=True)

    # 7. Image Gallery
    elif page == "Image Gallery":
        st.title("Image Gallery")
        imgs = (last_run or {}).get("images", [])
        if not imgs:
            st.info("No images generated for the current article.")
        else:
            for im in imgs:
                if im.get("local_path") and Path(im["local_path"]).exists():
                    st.image(im["local_path"], caption=im.get("caption"), use_container_width=True)
                elif im.get("cloud_url"):
                    st.image(im["cloud_url"], caption=im.get("caption"), use_container_width=True)

    # 8. Quality Reports
    elif page == "Quality Reports":
        st.title("Quality & Fact-Check Reports")
        qrep = (last_run or {}).get("quality_report")
        if not qrep:
            st.info("Run an article generation job to inspect quality scoring and claim verification.")
        else:
            st.metric("Overall Internal Quality Score", f"{qrep['total_score']} / 100")
            st.caption(qrep.get("label", ""))
            bd = qrep.get("breakdown", {})
            fig = go.Figure(go.Bar(x=list(bd.keys()), y=list(bd.values())))
            fig.update_layout(height=300, title="Score Breakdown")
            st.plotly_chart(fig, use_container_width=True)
            claims = (last_run or {}).get("claims", [])
            if claims:
                st.subheader("Fact-Checker Claims")
                st.dataframe(pd.DataFrame(claims), use_container_width=True, hide_index=True)

    # 9. Cloud Monitoring & Benchmarks
    elif page == "Cloud Monitoring":
        st.title("Cloud Performance & Benchmarking")
        cpu = psutil.cpu_percent(interval=0.1)
        mem = psutil.virtual_memory().percent
        db_ok, db_ms, _ = store.ping_db()
        red_ok, red_ms = redis.ping()
        r_stats = redis.stats()

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("CPU Utilization", f"{cpu}%")
        c2.metric("Memory Utilization", f"{mem}%")
        c3.metric("DB Latency", f"{db_ms} ms" if db_ok else "Error")
        c4.metric("Redis Hit Ratio", f"{r_stats['hit_ratio']*100:.1f}%")

        st.subheader("Controlled Benchmark: Sequential vs Parallel")
        if st.button("Run Controlled Benchmark"):
            res = run_controlled_benchmark(
                ["section_1", "section_2", "section_3", "section_4"],
                lambda s: (time.sleep(0.05), s.upper())[1],
            )
            st.session_state["benchmark_results"].append(res)
        if st.session_state["benchmark_results"]:
            bdf = pd.DataFrame(st.session_state["benchmark_results"])
            st.dataframe(bdf, use_container_width=True, hide_index=True)
            b1, b2 = st.columns(2)
            b1.download_button("Export Benchmark CSV", data=benchmark_to_csv(st.session_state["benchmark_results"]), file_name="benchmark.csv", mime="text/csv")
            b2.download_button("Export Benchmark JSON", data=benchmark_to_json(st.session_state["benchmark_results"]), file_name="benchmark.json", mime="application/json")

    # 10. Settings
    elif page == "Settings":
        st.title("Cloud Configuration Status")
        st.json(settings.status_summary())


if __name__ == "__main__":
    run_streamlit_app()
