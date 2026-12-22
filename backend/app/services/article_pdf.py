from __future__ import annotations

import base64
import html
import io
import os
import re
import unicodedata
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import arabic_reshaper
from bidi import get_display
from markdown_it import MarkdownIt
from PIL import Image as PILImage, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

INK = colors.HexColor("#172334")
ACCENT = colors.HexColor("#12665D")
MUTED = colors.HexColor("#506274")
RULE = colors.HexColor("#CEDAD9")
MARGIN = 53
PRINT_TYPOGRAPHY = str.maketrans({"\u2011": "-", "\u202f": " ", "\u00a0": " ", "\U0001f3c6": ""})
WIDTH = A4[0] - 2 * MARGIN - 12


@lru_cache(maxsize=1)
def article_fonts() -> tuple[str, Path]:
    candidates = [
        (Path("/usr/share/fonts/truetype/dejavu"), ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans-Oblique.ttf", "DejaVuSans-BoldOblique.ttf")),
        (Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts", ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf")),
    ]
    for directory, files in candidates:
        if all((directory / name).is_file() for name in files):
            for suffix, filename in zip(("", "Bold", "Italic", "BoldItalic"), files):
                pdfmetrics.registerFont(TTFont("Article" + suffix, str(directory / filename), shapable=True))
            pdfmetrics.registerFontFamily("Article", normal="Article", bold="ArticleBold", italic="ArticleItalic", boldItalic="ArticleBoldItalic")
            return "Article", directory / files[0]
    raise RuntimeError("Article fonts unavailable")


def markdown_parser() -> MarkdownIt:
    return MarkdownIt("commonmark", {"html": False, "maxNesting": 20}).enable("table")


def diagram_png(source: str, section_titles: tuple[str, ...] = ()) -> bytes | None:
    """Render the linear Mermaid flowcharts emitted by ContentPulse."""
    lines = [line.strip() for line in source.strip().splitlines() if line.strip()]
    if not lines or lines[0] != "flowchart LR":
        return None
    nodes = re.findall(r'^\s*(\w+)\["([^"]+)"\]\s*$', source, re.M)
    edges = re.findall(r"^\s*(\w+) --> (\w+)\s*$", source, re.M)
    if not 2 <= len(nodes) <= 6 or edges != [(a[0], b[0]) for a, b in zip(nodes, nodes[1:])]:
        return None
    if len(lines) != 1 + len(nodes) + len(edges):
        return None
    canvas = PILImage.new("RGB", (1060, 56 + 80 * len(nodes)), "#eff6f5")
    draw = ImageDraw.Draw(canvas)
    _, font_path = article_fonts()
    label_font = ImageFont.truetype(str(font_path), 29)
    caption_font = ImageFont.truetype(str(font_path), 23)
    draw.text((30, 17), "ARTICLE FLOW", font=caption_font, fill="#12665d")
    for i, (_, label) in enumerate(nodes):
        y = 56 + 80 * i
        draw.rounded_rectangle((30, y, 1030, y + 56), radius=12, fill="#ffffff", outline="#bdcfcc", width=2)
        if 0 < i <= len(section_titles):
            candidate = section_titles[i - 1]
            normalized = re.sub(r"[^a-zA-Z0-9 ]+", "", candidate)
            if normalized.startswith(label):
                label = candidate
        label = label.translate(PRINT_TYPOGRAPHY)
        if draw.textlength(label, font=label_font) > 925:
            while label and draw.textlength(label + "…", font=label_font) > 925:
                label = label[:-1]
            label = label.rstrip() + "…"
        draw.text((62, y + 10), label, font=label_font, fill="#172334")
        if i < len(nodes) - 1:
            draw.line((530, y + 57, 530, y + 73), fill="#12665d", width=3)
            draw.polygon(((523, y + 69), (537, y + 69), (530, y + 77)), fill="#12665d")
    result = io.BytesIO()
    canvas.save(result, format="PNG")
    return result.getvalue()


def _rtl(text: str) -> bool:
    strong = [unicodedata.bidirectional(char) for char in text if char.isalpha()]
    return bool(strong) and sum(kind in ("R", "AL") for kind in strong) > len(strong) / 2


def _inline(children) -> str:
    result = []
    active_link = False
    for token in children or []:
        if token.type == "text":
            result.append(html.escape(token.content))
        elif token.type == "code_inline":
            result.append(f'<font color="#12665D">{html.escape(token.content)}</font>')
        elif token.type == "link_open":
            href = token.attrGet("href") or ""
            active_link = href.startswith(("https://", "http://", "mailto:"))
            if active_link:
                result.append(f'<link href="{html.escape(href, quote=True)}" color="#12665D">')
        elif token.type == "link_close" and active_link:
            result.append("</link>")
            active_link = False
        elif token.type in ("softbreak", "hardbreak"):
            result.append("<br/>" if token.type == "hardbreak" else " ")
        elif token.type in ("strong_open", "strong_close", "em_open", "em_close"):
            result.append(token.tag and f"<{'/' if token.nesting < 0 else ''}{'b' if token.tag == 'strong' else 'i'}>")
    return "".join(result)


def export_pdf_bytes(
    title: str, markdown_text: str, *, created_at: datetime | None = None,
    figures: tuple[tuple[bytes, str], ...] = (), author: str = "", subtitle: str = "",
    review_note: str = "",
) -> bytes:
    font, _ = article_fonts()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=68, bottomMargin=60,
                            leftMargin=MARGIN, rightMargin=MARGIN, title=title, author=author or "ContentPulse")
    body = ParagraphStyle("Body", fontName=font, fontSize=10.25, leading=15.25, spaceAfter=8,
                          textColor=INK, splitLongWords=1, allowWidows=0, allowOrphans=0)
    small = ParagraphStyle("Small", parent=body, fontSize=8.5, leading=12, textColor=MUTED)
    title_style = ParagraphStyle("Title", parent=body, fontName=font + "Bold", fontSize=27, leading=32, spaceAfter=14, keepWithNext=1)
    headers = {
        "h1": ParagraphStyle("H1", parent=body, fontName=font + "Bold", fontSize=16, leading=21, spaceBefore=12, keepWithNext=1),
        "h2": ParagraphStyle("H2", parent=body, fontName=font + "Bold", fontSize=14, leading=18, spaceBefore=11, keepWithNext=1),
        "h3": ParagraphStyle("H3", parent=body, fontName=font + "Bold", fontSize=11, leading=15, spaceBefore=8, keepWithNext=1),
    }
    code = ParagraphStyle("Code", parent=body, fontName="Courier", fontSize=8, leading=12,
                          backColor=colors.HexColor("#EFF4F5"), borderPadding=5, spaceAfter=10)
    cell = ParagraphStyle("Cell", parent=body, fontSize=8.6, leading=12, spaceAfter=0)

    def paragraph(markup, style, plain="", rtl_width=None, **kwargs):
        if _rtl(plain):
            style = ParagraphStyle("RTL", parent=style, alignment=TA_RIGHT)
            # Shape each visual line separately so mixed Latin/Urdu keeps line order.
            width = (rtl_width or WIDTH) - style.leftIndent - style.rightIndent
            lines, line = [], ""
            def visual(text):
                return get_display(arabic_reshaper.reshape(text), base_dir="R")
            for word in plain.split():
                joined = f"{line} {word}".strip()
                if line and pdfmetrics.stringWidth(visual(joined), style.fontName, style.fontSize) > width:
                    lines.append(visual(line))
                    line = word
                else:
                    line = joined
            if line:
                lines.append(visual(line))
            markup = "<br/>".join(html.escape(item) for item in lines)
        return Paragraph(markup, style, **kwargs)

    def figure(image_bytes, caption, max_height=330):
        try:
            with PILImage.open(io.BytesIO(image_bytes)) as im:
                width, height = im.size
                if width * height > 20_000_000:
                    return
                im.verify()
            scale = min(WIDTH / width, max_height / height)
            graphic = Image(io.BytesIO(image_bytes), width * scale, height * scale)
            graphic.hAlign = "LEFT"
            story.append(KeepTogether([Spacer(1, 6), graphic, Spacer(1, 6), paragraph(html.escape(caption), small, caption)]))
        except (OSError, ValueError, PILImage.DecompressionBombError):
            return

    metadata = "  |  ".join(filter(None, (created_at.strftime("%d %B %Y") if created_at else "", author.strip())))
    story = [paragraph("CONTENTPULSE / ARTICLE", small), paragraph(html.escape(title), title_style, title)]
    if subtitle:
        story.append(paragraph(html.escape(subtitle), body, subtitle))
    if metadata:
        story.append(paragraph(html.escape(metadata), small, metadata))
    if review_note:
        story.append(paragraph(html.escape(review_note), small, review_note))
    story.append(Spacer(1, 8))
    for data, caption in figures:
        figure(data, caption or "Article illustration")

    cleaned = _publication_markdown(markdown_text).translate(PRINT_TYPOGRAPHY)
    section_titles = _section_titles(cleaned)
    tokens = markdown_parser().parse(cleaned)
    heading = ""
    references = False
    list_stack = []
    bullet = None
    rows = None
    table_head = False
    for token in tokens:
        kind = token.type
        if kind == "heading_open":
            heading = token.tag
        elif kind == "heading_close":
            heading = ""
        elif kind in ("bullet_list_open", "ordered_list_open"):
            list_stack.append(int(token.attrGet("start") or "1") if kind == "ordered_list_open" else None)
        elif kind in ("bullet_list_close", "ordered_list_close"):
            list_stack.pop()
        elif kind == "list_item_open" and list_stack:
            index = list_stack[-1]
            bullet = f"{index}." if index is not None else "•"
            if index is not None:
                list_stack[-1] += 1
        elif kind == "table_open":
            rows = []
        elif kind == "thead_open":
            table_head = True
        elif kind == "thead_close":
            table_head = False
        elif kind == "tr_open" and rows is not None:
            rows.append([])
        elif kind == "table_close" and rows:
            columns = max(map(len, rows))
            rows = [[paragraph(f"<b>{markup}</b>" if header else markup, cell, plain, WIDTH / columns - 12)
                     for markup, plain, header in row] for row in rows]
            table = LongTable(rows, colWidths=[WIDTH / columns] * columns, repeatRows=1, splitInRow=1, hAlign="LEFT")
            table.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DAEBE9")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F8F8")]),
                ("LINEBELOW", (0, 0), (-1, -1), .4, RULE),
                ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]))
            story.extend((table, Spacer(1, 10)))
            rows = None
        elif kind == "inline":
            markup = _inline(token.children)
            if not markup or (heading == "h1" and token.content.strip().casefold() == title.strip().casefold()):
                continue
            if heading:
                references = token.content.strip().casefold() in ("references", "sources", "bibliography")
            if rows is not None:
                rows[-1].append((markup, token.content, table_head))
            elif bullet:
                indent = 16 * len(list_stack)
                style = ParagraphStyle("List", parent=small if references else body, leftIndent=indent, bulletIndent=indent - 14, spaceAfter=3 if references else 4)
                story.append(paragraph(markup, style, token.content, bulletText=bullet))
                bullet = None
            else:
                story.append(paragraph(markup, headers.get(heading, headers["h3"] if heading else body), token.content))
        elif kind in ("fence", "code_block"):
            language = token.info.strip().lower().split(maxsplit=1)
            if language == ["mermaid"]:
                image = diagram_png(token.content, section_titles)
                if image:
                    figure(image, "Figure · Topics covered in this article", max_height=195)
                continue
            for line in token.content.expandtabs(4).splitlines():
                escaped = html.escape(line).replace(" ", "&#160;")
                story.append(Paragraph(escaped or "&#160;", code))
        elif kind == "hr":
            story.append(Spacer(1, 8))

    def page_frame(canvas, document):
        canvas.saveState()
        width, height = A4
        canvas.setStrokeColor(RULE)
        canvas.line(MARGIN, height - 49, width - MARGIN, height - 49)
        canvas.line(MARGIN, 44, width - MARGIN, 44)
        canvas.setFont(font + "Bold", 8)
        canvas.setFillColor(ACCENT)
        canvas.drawString(MARGIN, height - 39, "ContentPulse")
        canvas.setFont(font, 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(MARGIN, 30, "ARTICLE")
        canvas.drawRightString(width - MARGIN, 30, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=page_frame, onLaterPages=page_frame)
    return buf.getvalue()


def _publication_markdown(markdown: str) -> str:
    # Some models emit footnote markers without definitions. Remove those
    # dangling markers from publication views while keeping the saved source.
    parts = re.split(r"(?ms)(^```[^\n]*\n.*?^```[ \t]*$)", markdown)
    definitions = set(re.findall(r"(?m)^\[\^([^]\n]+)\]:", markdown))
    for index in range(0, len(parts), 2):
        parts[index] = re.sub(
            r"\[\^([^]\n]+)\]", lambda match: match[0] if match[1] in definitions else "", parts[index]
        )
    return "".join(parts)


def _section_titles(markdown: str) -> tuple[str, ...]:
    return tuple(re.findall(r"(?im)^##[ \t]+(?!references\s*$|sources\s*$|bibliography\s*$)([^\n]+)$", markdown))


def preview_html(markdown: str, figures: dict[str, bytes]) -> str:
    parser = markdown_parser()
    markdown = _publication_markdown(markdown)
    section_titles = _section_titles(markdown)

    def image_rule(tokens, index, options, env):
        token = tokens[index]
        image = figures.get(token.attrGet("src") or "")
        if not image:
            return ""
        encoded = base64.b64encode(image).decode("ascii")
        return f'<figure><img alt="{html.escape(token.content, quote=True)}" src="data:image/png;base64,{encoded}"></figure>'

    def fence_rule(tokens, index, options, env):
        token = tokens[index]
        if token.info.strip().lower() == "mermaid":
            image = diagram_png(token.content, section_titles)
            if not image:
                return ""
            encoded = base64.b64encode(image).decode("ascii")
            return f'<figure><img alt="Article flowchart" src="data:image/png;base64,{encoded}"><figcaption>Topics covered in this article</figcaption></figure>'
        return parser.renderer.fence(tokens, index, options, env)

    parser.renderer.rules["image"] = image_rule
    parser.renderer.rules["fence"] = fence_rule
    return parser.render(markdown)
