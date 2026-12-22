"""Comprehensive Playwright Browser Acceptance Suite for ContentPulse (Next.js + FastAPI)."""

from __future__ import annotations

import json
import os
import re
import tempfile
import time
import uuid
from pathlib import Path
from playwright.sync_api import sync_playwright

FRONTEND_URL = os.getenv("E2E_FRONTEND_URL", "http://127.0.0.1:3000")
BACKEND_URL = os.getenv("E2E_BACKEND_URL", "http://127.0.0.1:8000")


def run_browser_e2e() -> dict:
    report: dict = {
        "frontend_url": FRONTEND_URL,
        "backend_url": BACKEND_URL,
        "checks": [],
        "console_errors": [],
        "page_errors": [],
        "failed_requests": [],
        "exports_verified": {},
        "status": "RUNNING",
    }
    email = f"e2e_{uuid.uuid4().hex[:8]}@example.com"
    password = "TestPassword123!"

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        page = context.new_page()
        page.on("console", lambda msg: report["console_errors"].append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: report["page_errors"].append(str(err)))
        page.on(
            "response",
            lambda res: report["failed_requests"].append({"url": res.url, "status": res.status})
            if res.status >= 500
            else None,
        )

        # 1. Register isolated user on /register
        page.goto(f"{FRONTEND_URL}/register", wait_until="domcontentloaded")
        page.wait_for_timeout(1200)
        inputs = page.locator("input")
        inputs.nth(0).fill("E2E Playwright User")
        inputs.nth(2).fill(email)
        inputs.nth(3).fill(password)
        page.get_by_role("button", name="Create Account").click()
        page.wait_for_url("**/onboarding", timeout=20000)
        report["checks"].append({"name": "register_and_login", "url": page.url, "ok": "/register" not in page.url})

        # 2. Verify all 11 primary routes render cleanly
        routes = [
            "/dashboard",
            "/generator",
            "/monitor",
            "/research",
            "/articles",
            "/images",
            "/quality",
            "/cloud",
            "/benchmarks",
            "/history",
            "/settings",
        ]
        for route in routes:
            page.goto(f"{FRONTEND_URL}{route}", wait_until="domcontentloaded")
            body_text = page.inner_text("body")
            report["checks"].append({"name": f"route_{route}", "ok": len(body_text.strip()) > 20})

        # 3. Cloud Monitor: verify real DB type & Redis status rendered
        page.goto(f"{FRONTEND_URL}/cloud", wait_until="domcontentloaded")
        cm_text = page.inner_text("body")
        report["checks"].append({
            "name": "cloud_monitor_real_metrics",
            "ok": ("Database" in cm_text or "SQLite" in cm_text or "PostgreSQL" in cm_text) and "Redis" in cm_text,
        })

        # 4. Generator: configure topic, Quick mode, submit, wait for completion
        page.goto(f"{FRONTEND_URL}/generator", wait_until="domcontentloaded")
        page.wait_for_timeout(1200)
        topic_input = page.locator("form textarea").first
        topic_input.fill("Redis Caching and LangGraph Checkpointing")
        mode_select = page.locator("select:has(option[value='quick'])").first
        if mode_select.count() > 0:
            mode_select.select_option("quick")
        gen_btn = page.locator("form button[type='submit']").first
        with page.expect_response(
            lambda r: "/api/v1/articles/generate" in r.url and r.request.method == "POST",
            timeout=25000,
        ) as gen_resp:
            gen_btn.click()
        report["checks"].append({"name": "generator_started", "status": gen_resp.value.status, "ok": gen_resp.value.status in (200, 201, 202)})

        # Wait up to 120s for a completed article in /articles
        article_href = None
        for _ in range(40):
            page.goto(f"{FRONTEND_URL}/articles", wait_until="domcontentloaded")
            page.wait_for_timeout(1200)
            edit_links = page.locator("a[href^='/articles/']")
            body_art = page.inner_text("body")
            if edit_links.count() > 0 and "Status: completed" in body_art:
                article_href = edit_links.first.get_attribute("href")
                break
            time.sleep(3)
        report["checks"].append({"name": "article_persisted_in_library", "href": article_href, "ok": bool(article_href)})

        # 5. Live Agent Studio (/monitor) check
        page.goto(f"{FRONTEND_URL}/monitor", wait_until="domcontentloaded")
        page.wait_for_timeout(1000)
        mon_text = page.inner_text("body")
        report["checks"].append({"name": "live_agent_studio_renders", "ok": "Agent" in mon_text or "Supervisor" in mon_text})

        # 6. Editor + Version Save + Refresh Persistence + All 5 Exports
        if article_href:
            page.goto(f"{FRONTEND_URL}{article_href}", wait_until="domcontentloaded")
            page.wait_for_timeout(1500)
            page.get_by_role("button", name="Markdown Mode").click()
            ta = page.locator("textarea").first
            if ta.count() > 0:
                cur = ta.input_value()
                ta.fill(cur + "\n\n## E2E Verified Section\nPersisted across browser refresh.")
            with page.expect_response(
                lambda r: "/api/v1/articles/" in r.url and r.request.method == "PATCH",
                timeout=15000,
            ):
                page.get_by_role("button", name="Save Version").click()
            page.reload(wait_until="domcontentloaded")
            page.wait_for_timeout(1500)
            body_after = page.inner_text("body")
            report["checks"].append({
                "name": "editor_save_and_refresh_persistence",
                "ok": "Versions: 2" in body_after or "E2E Verified Section" in body_after,
            })

            # Test all 5 export buttons and validate actual downloaded bytes
            with tempfile.TemporaryDirectory() as tmpdir:
                for fmt in ("markdown", "html", "pdf", "docx", "zip"):
                    btn = (
                        page.get_by_role("button", name=re.compile(r"Download PDF", re.I)).first
                        if fmt == "pdf"
                        else page.get_by_role("button", name=re.compile(f"^{fmt}$", re.I)).first
                    )
                    if btn.count() > 0:
                        with page.expect_download(timeout=20000) as dl_info:
                            btn.click()
                        dl = dl_info.value
                        dest = Path(tmpdir) / dl.suggested_filename
                        dl.save_as(str(dest))
                        raw = dest.read_bytes()
                        if fmt == "pdf":
                            valid = raw.startswith(b"%PDF")
                        elif fmt in ("docx", "zip"):
                            valid = raw.startswith(b"PK")
                        elif fmt == "html":
                            valid = b"<html" in raw.lower()
                        else:
                            valid = len(raw) > 20
                        report["exports_verified"][fmt] = {"bytes": len(raw), "valid": valid}
                report["checks"].append({
                    "name": "all_5_exports_downloaded",
                    "ok": len(report["exports_verified"]) == 5 and all(v["valid"] for v in report["exports_verified"].values()),
                })

        # 7. Mobile viewport layout check
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(f"{FRONTEND_URL}/dashboard", wait_until="domcontentloaded")
        overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 2")
        report["checks"].append({"name": "mobile_viewport_layout", "horizontal_overflow": overflow, "ok": not overflow})

        # 8. Sign out
        page.set_viewport_size({"width": 1440, "height": 900})
        page.wait_for_timeout(1000)
        signout = page.get_by_role("button", name="Sign out")
        if signout.count() > 0:
            signout.click()
            page.wait_for_url("**/login", wait_until="domcontentloaded", timeout=15000)
            report["checks"].append({"name": "sign_out", "url": page.url, "ok": "/login" in page.url})

        browser.close()

    all_ok = (
        all(c["ok"] for c in report["checks"])
        and len(report["console_errors"]) == 0
        and len(report["page_errors"]) == 0
        and len(report["failed_requests"]) == 0
    )
    report["status"] = "PASS" if all_ok else "ISSUES_FOUND"
    return report


if __name__ == "__main__":
    res = run_browser_e2e()
    print(json.dumps(res, indent=2))
