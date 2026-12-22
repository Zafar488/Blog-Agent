from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

VisualMode = Literal["auto", "gemini", "mermaid", "chart", "local_svg", "disabled"]


def classify_gemini_error(err_msg: str) -> str:
    low = err_msg.lower()
    if "limit: 0" in low or "limit\": 0" in low:
        return "ZERO_ALLOCATED_QUOTA"
    if "perday" in low or "per day" in low or "daily" in low:
        return "DAILY_QUOTA_EXHAUSTED"
    if "429" in low or "resource_exhausted" in low or "rate" in low:
        return "TEMPORARY_RATE_LIMIT"
    if "401" in low or "403" in low or "api_key" in low or "permission" in low:
        return "INVALID_CREDENTIALS"
    if "404" in low or "not found" in low:
        return "UNSUPPORTED_MODEL"
    return "NETWORK_ERROR"


def build_mermaid_diagram(topic: str, sections: List[Dict[str, Any]]) -> str:
    clean_topic = re.sub(r"[^a-zA-Z0-9 ]+", "", topic)[:40] or "System Architecture"
    nodes = [f'    T["{clean_topic}"]']
    for idx, s in enumerate(sections[:5], start=1):
        label = re.sub(r"[^a-zA-Z0-9 ]+", "", str(s.get("title", f"Stage {idx}")))[:34]
        nodes.append(f'    S{idx}["{label}"]')
        prev = "T" if idx == 1 else f"S{idx - 1}"
        nodes.append(f"    {prev} --> S{idx}")
    return "```mermaid\nflowchart LR\n" + "\n".join(nodes) + "\n```"


def build_local_svg_diagram(topic: str, sections: List[Dict[str, Any]]) -> bytes:
    title = html.escape(topic[:55])
    boxes = []
    for idx, s in enumerate(sections[:4]):
        x = 30 + idx * 185
        label = html.escape(str(s.get("title", f"Step {idx+1}"))[:22])
        boxes.append(
            f'<rect x="{x}" y="80" width="160" height="64" rx="8" fill="#EEF2FF" stroke="#4F46E5" stroke-width="2"/>'
            f'<text x="{x + 80}" y="116" text-anchor="middle" font-family="sans-serif" font-size="12" fill="#1E1B4B">{label}</text>'
        )
        if idx > 0:
            boxes.append(f'<line x1="{x - 25}" y1="112" x2="{x}" y2="112" stroke="#4F46E5" stroke-width="2"/>')
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="800" height="200" viewBox="0 0 800 200">'
        '<rect width="800" height="200" fill="#F8FAFC"/>'
        f'<text x="400" y="38" text-anchor="middle" font-family="sans-serif" font-size="16" font-weight="bold" fill="#0F172A">{title}</text>'
        + "".join(boxes)
        + '<text x="400" y="180" text-anchor="middle" font-family="sans-serif" font-size="11" fill="#64748B">Deterministic Local SVG Schematic</text>'
        "</svg>"
    )
    return svg.encode("utf-8")


def generate_visual_asset(
    topic: str,
    sections: List[Dict[str, Any]],
    mode: VisualMode,
    out_dir: Path,
    gemini_fn=None,
) -> Dict[str, Any]:
    """
    Quota-aware visual generator. Never misrepresents local Mermaid/SVG diagrams
    as Gemini images and never retries known zero-quota errors.
    """
    if mode == "disabled":
        return {"visual_method": "disabled", "status": "Skipped", "markdown_snippet": "", "error": None}

    out_dir.mkdir(parents=True, exist_ok=True)
    gemini_err: Optional[str] = None

    if mode in ("auto", "gemini") and gemini_fn is not None:
        try:
            img_bytes = gemini_fn(topic)
            if img_bytes:
                fpath = (out_dir / "featured.png").resolve()
                fpath.write_bytes(img_bytes)
                return {
                    "visual_method": "gemini",
                    "status": "Completed",
                    "filename": "featured.png",
                    "local_path": str(fpath),
                    "markdown_snippet": f"![{topic}](assets/featured.png)",
                    "error": None,
                }
        except Exception as exc:
            kind = classify_gemini_error(str(exc))
            gemini_err = f"{kind}: {exc}"
            if mode == "gemini":
                return {
                    "visual_method": "gemini",
                    "status": "Failed",
                    "markdown_snippet": "",
                    "error": gemini_err,
                }

    if mode in ("auto", "mermaid"):
        mermaid_md = build_mermaid_diagram(topic, sections)
        mpath = (out_dir / "architecture.mmd").resolve()
        mpath.write_text(mermaid_md, encoding="utf-8")
        return {
            "visual_method": "mermaid_diagram",
            "status": "Completed",
            "filename": "architecture.mmd",
            "local_path": str(mpath),
            "markdown_snippet": mermaid_md,
            "fallback_reason": gemini_err,
            "error": None,
        }

    svg_bytes = build_local_svg_diagram(topic, sections)
    spath = (out_dir / "schematic.svg").resolve()
    spath.write_bytes(svg_bytes)
    return {
        "visual_method": "local_svg_diagram",
        "status": "Completed",
        "filename": "schematic.svg",
        "local_path": str(spath),
        "markdown_snippet": f"![{topic} schematic](assets/schematic.svg)",
        "fallback_reason": gemini_err,
        "error": None,
    }
