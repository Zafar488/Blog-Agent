from __future__ import annotations

import html
import io
import json
import re
import zipfile
from pathlib import Path
from typing import Optional

from app.services.article_pdf import export_pdf_bytes


def markdown_to_safe_html(title: str, markdown_text: str) -> str:
    """Convert Markdown to clean, XSS-safe HTML with safe Mermaid diagram rendering."""
    lines = markdown_text.splitlines()
    out: list[str] = []
    in_code = False
    in_mermaid = False
    has_mermaid = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            if not in_code:
                lang = stripped[3:].strip().lower()
                if lang == "mermaid":
                    out.append('<pre class="mermaid">')
                    in_mermaid = True
                    has_mermaid = True
                else:
                    out.append("<pre><code>")
                    in_mermaid = False
                in_code = True
            else:
                out.append("</pre>" if in_mermaid else "</code></pre>")
                in_code = False
                in_mermaid = False
            continue
        if in_code:
            out.append(html.escape(line))
            continue
        if line.startswith("# "):
            out.append(f"<h1>{html.escape(line[2:].strip())}</h1>")
        elif line.startswith("## "):
            out.append(f"<h2>{html.escape(line[3:].strip())}</h2>")
        elif line.startswith("### "):
            out.append(f"<h3>{html.escape(line[4:].strip())}</h3>")
        elif line.startswith("- "):
            out.append(f"<li>{html.escape(line[2:].strip())}</li>")
        elif line.strip():
            escaped = html.escape(line)
            escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
            out.append(f"<p>{escaped}</p>")

    body = "\n".join(out)
    mermaid_script = (
        '<script type="module">'
        "import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs';"
        "mermaid.initialize({startOnLoad:true,securityLevel:'strict'});"
        "</script>"
        if has_mermaid
        else ""
    )
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>{html.escape(title)}</title>"
        "<style>body{font-family:system-ui,sans-serif;max-width:820px;margin:2rem auto;line-height:1.6;padding:0 1rem;}"
        "pre{background:#f4f4f6;padding:1rem;overflow-x:auto;border-radius:6px;}"
        "pre.mermaid{background:#fff;border:1px solid #e2e8f0;text-align:center;}</style>"
        f"</head><body>{body}{mermaid_script}</body></html>"
    )


def export_docx_bytes(title: str, markdown_text: str) -> bytes:
    """Generate a valid minimal OOXML (.docx) package without external binary deps."""
    paragraphs_xml = []
    for line in [f"# {title}"] + markdown_text.splitlines():
        escaped = html.escape(line)
        paragraphs_xml.append(
            f"<w:p><w:r><w:t xml:space=\"preserve\">{escaped}</w:t></w:r></w:p>"
        )
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(paragraphs_xml)}<w:sectPr/></w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", document_xml)
    return buf.getvalue()


def export_json_bytes(article_dict: dict) -> bytes:
    return json.dumps(article_dict, indent=2, default=str).encode("utf-8")
