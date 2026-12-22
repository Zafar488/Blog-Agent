"""Shared Markdown prose metrics and acceptance checks for generated sections."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from math import ceil, floor


@dataclass(frozen=True)
class WordBudget:
    requested: int
    tolerance: float = 0.10

    @property
    def bounds(self) -> tuple[int, int]:
        return ceil(self.requested * (1 - self.tolerance)), floor(self.requested * (1 + self.tolerance))

    def section_targets(self, count: int) -> list[int]:
        base, extra = divmod(self.requested, count)
        return [base + (index < extra) for index in range(count)]


def prose_text(markdown: str) -> str:
    markdown = re.sub(r"\A---\s*\n.*?\n---[ \t]*(?:\n|$)", "", markdown, flags=re.S)
    lines = []
    fence = ""
    for line in markdown.splitlines():
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            if not fence:
                fence = marker[1]
            elif marker[1].startswith(fence) and line.strip() == marker[1]:
                fence = ""
            continue
        if fence:
            continue
        if re.match(r"^\s*#{1,6}\s+(references|bibliography|sources)\s*#*\s*$", line, re.I):
            break
        if re.match(r"^\s*(#{1,6}\s|\[[^]]+\]:)", line):
            continue
        lines.append(line)
    text = "\n".join(lines)
    text = re.sub(r"!?\[([^\]]*)\]\([^\n]*?\)", lambda m: "" if m[0].startswith("!") else m[1], text)
    text = re.sub(r"`[^`\n]*`|<[^>\n]*>|https?://\S+|\[(?:S?\d+[ ,;]*)+\]", " ", text)
    return text


def prose_words(markdown: str) -> int:
    return len(re.findall(r"[^\W_]+(?:[-'’][^\W_]+)*", prose_text(markdown), flags=re.UNICODE))


def markdown_word_metrics(markdown: str) -> dict[str, int]:
    """Count display-only labels and bibliography separately from article prose."""
    without_fences = re.sub(r"(?ms)^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?(?:^ {0,3}\1[ \t]*$|\Z)", "", markdown)
    front = re.match(r"(?s)\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", without_fences)
    if front:
        without_fences = without_fences[front.end():]
    body, *references = re.split(
        r"(?im)^\s*#{1,6}\s+(?:references|bibliography|sources)\s*#*\s*$",
        without_fences, maxsplit=1,
    )
    headings = re.findall(r"(?m)^\s*#{1,6}\s+(.+)$", body)
    captions = re.findall(r"!\[([^]]+)\]", body)
    metadata = " ".join(headings + captions + ([front[1]] if front else []))
    return {
        "final_prose_words": prose_words(markdown),
        "metadata_words": prose_words(metadata),
        "reference_words": prose_words(references[0]) if references else 0,
    }


def section_error(section: dict, text: str, finish_reason: str | None = None) -> str | None:
    if not section.get("id") or not str(section.get("title", "")).strip():
        return "Missing planned section identifier or title."
    if finish_reason == "length":
        return "Provider reached the completion token limit."
    if not isinstance(text, str) or not text.strip():
        return "Provider returned no article text."
    if re.match(r"(?is)^\s*(?:\{|\[\s*[\[{\x22]|<think>|sorry[, ]|error:|i (?:cannot|can't)|system:)", text):
        return "Provider returned an error, refusal, prompt or structured data."
    body = prose_text(text)
    words = prose_words(text)
    target = section.get("target_words", 250)
    if words < max(20, target // 2) or words > target * 2:
        return f"Section has {words} prose words for a target of {target}."
    paragraphs = [
        " ".join(part.casefold().split()) for part in re.split(r"\n[ \t]*\n", body)
        if len(part.split()) >= 8
    ]
    if len(paragraphs) != len(set(paragraphs)):
        return "Section repeats an identical prose paragraph."
    if re.search(r"(?i)\blorem ipsum\b|\[insert [^]]+\]|\bTODO\b|<\|", body):
        return "Section contains placeholder or internal text."
    return None


def assemble_sections(outline: dict, entries: list[tuple[int, str]]) -> tuple[str, list[int], list[tuple[int, str]]]:
    counts = Counter(section_id for section_id, _ in entries)
    normalized = Counter(re.sub(r"\W+", "", prose_text(text).casefold()) for _, text in entries)
    by_id = dict(entries)
    accepted, missing = [], []
    for section in outline["sections"]:
        section_id = section["id"]
        text = by_id.get(section_id, "")
        if counts[section_id] != 1 or normalized[re.sub(r"\W+", "", prose_text(text).casefold())] > 1 or section_error(section, text):
            missing.append(section_id)
        else:
            accepted.append((section_id, text))
    title = outline["blog_title"]
    return "\n\n".join([f"# {title}", *(text for _, text in accepted)]), missing, accepted
