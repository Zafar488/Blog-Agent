from datetime import datetime, timezone
from io import BytesIO

import pymupdf
from PIL import Image

from app.services.article_pdf import export_pdf_bytes, preview_html
from src.cloud_blog.visuals import build_mermaid_diagram


def test_a4_pdf_keeps_article_content_and_graphics():
    diagram = build_mermaid_diagram("Deep Learning", [{"title": "Training"}, {"title": "Inference"}])
    source = (
        "# Deep Learning in the Cloud\n\n## Introduction\n\nDeploy **training** using *managed services*.\n\n"
        "1. Set up networking.\n2. Prepare the data.\n\n"
        "| Service | Purpose |\n|---|---|\n| Storage | Checkpoints |\n\n"
        "### Example\n\n```python\nprint('training')\n```\n\n" + diagram +
        "\n\n## References\n\n- [Provider documentation](https://example.org/service/)" 
    )
    image = BytesIO()
    Image.new("RGB", (70, 40), "#12665d").save(image, "PNG")
    raw = export_pdf_bytes(
        "Deep Learning in the Cloud", source, created_at=datetime(2026, 1, 12, tzinfo=timezone.utc),
        figures=((image.getvalue(), "Training illustration"),),
    )
    with pymupdf.open(stream=raw, filetype="pdf") as book:
        text = "\n".join(page.get_text() for page in book)
        assert all(abs(page.rect.width - 595.28) < 1 for page in book)
        for phrase in ("Introduction", "managed services", "Prepare the data", "Checkpoints",
                       "print('training')", "References", "Provider documentation", "12 January 2026",
                       "Training illustration"):
            assert phrase in text
        assert "flowchart LR" not in text
        assert text.count("Deep Learning in the Cloud") == 1
        assert sum(len(page.get_images()) for page in book) == 2
        assert any(link.get("uri") == "https://example.org/service/" for page in book for link in page.get_links())
        assert all(f"Page {page.number + 1}" in page.get_text() for page in book)


def test_preview_escapes_html_and_replaces_product_mermaid_with_an_image():
    source = "<script>alert(1)</script>\n\n## Heading\n\n" + build_mermaid_diagram("Topic", [{"title": "Part"}])
    preview = preview_html(source, {})
    assert "<script>" not in preview and "<h2>Heading</h2>" in preview
    assert 'alt="Article flowchart"' in preview and "flowchart LR" not in preview
