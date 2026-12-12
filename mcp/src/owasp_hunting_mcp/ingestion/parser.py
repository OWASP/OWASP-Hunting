"""Split source files into retrievable chunks ("documents") with line provenance.

* Payload files (``*.txt``): a chunk is a ``# heading`` plus the payload lines under it,
  following the project's comment rule (``# ``, ``##``, ``#\\t``). Payload lines such as
  ``#foo`` are payloads, as in scripts/check_duplicates.py.
* Markdown files: a chunk is a heading (levels 1-3) plus its body; headings inside
  fenced code blocks are ignored.

Original text is preserved exactly (after newline normalization).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from owasp_hunting_mcp.constants import PAYLOAD_COMMENT_PREFIXES
from owasp_hunting_mcp.ingestion.fingerprint import sha256_text
from owasp_hunting_mcp.ingestion.scanner import SourceFile

MAX_CHUNK_CHARS = 6000
MAX_CHUNK_ENTRIES = 80
_MD_HEADING = re.compile(r"^(#{1,3})\s+(.+?)\s*#*\s*$")
_FENCE = re.compile(r"^\s*(```|~~~)")
_SLUG_STRIP = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True)
class Chunk:
    doc_id: str
    path: str
    category: str
    kind: str
    title: str
    section: str
    line_start: int  # 1-based, inclusive
    line_end: int
    text: str
    content_hash: str
    entry_count: int


def is_payload_comment(line: str) -> bool:
    return line.strip().startswith(PAYLOAD_COMMENT_PREFIXES)


def is_payload_entry(line: str) -> bool:
    stripped = line.strip()
    return bool(stripped) and not is_payload_comment(line)


def slugify(text: str) -> str:
    slug = _SLUG_STRIP.sub("-", text.casefold()).strip("-")
    return slug[:60].strip("-") or "section"


def _comment_text(line: str) -> str:
    return line.strip().lstrip("#").strip()


def file_title(source: SourceFile) -> str:
    for line in source.text.split("\n"):
        stripped = line.strip()
        if not stripped:
            continue
        if source.path.endswith(".md"):
            match = _MD_HEADING.match(stripped)
            if match and len(match.group(1)) == 1:
                return match.group(2).strip()
            continue
        if is_payload_comment(line):
            return _comment_text(line) or source.path
        break
    return source.path.rsplit("/", 1)[-1]


@dataclass
class _Section:
    heading: str
    start: int  # 0-based line index
    lines: list[str]
    entries: int = 0


def _split_oversized(section: _Section) -> list[_Section]:
    """Split long sections on line boundaries so each chunk stays reasonably sized."""
    parts: list[_Section] = []
    current = _Section(section.heading, section.start, [])
    chars = 0
    for offset, line in enumerate(section.lines):
        entry = 1 if is_payload_entry(line) else 0
        too_big = current.lines and (
            chars + len(line) + 1 > MAX_CHUNK_CHARS or current.entries + entry > MAX_CHUNK_ENTRIES
        )
        if too_big:
            parts.append(current)
            current = _Section(section.heading, section.start + offset, [])
            chars = 0
        current.lines.append(line)
        current.entries += entry
        chars += len(line) + 1
    parts.append(current)
    return parts


def _payload_sections(lines: list[str]) -> list[_Section]:
    sections: list[_Section] = []
    current: _Section | None = None
    for idx, line in enumerate(lines):
        if is_payload_comment(line):
            if current is None or current.entries > 0:
                if current is not None:
                    sections.append(current)
                current = _Section(_comment_text(line), idx, [line])
            else:
                current.lines.append(line)
                heading = _comment_text(line)
                if heading:
                    current.heading = heading
            continue
        if current is None:
            current = _Section("", idx, [])
        current.lines.append(line)
        if is_payload_entry(line):
            current.entries += 1
    if current is not None:
        sections.append(current)
    return sections


def _markdown_sections(lines: list[str]) -> list[_Section]:
    """Split on headings (levels 1-3). A level-3 heading inside a level-1/2 section is named
    ``Parent > Child`` so that section-based lookups (for example Remediation) still see the
    parent heading, which is where the author put the topic."""
    sections: list[_Section] = []
    current: _Section | None = None
    parent = ""
    in_fence = False
    for idx, line in enumerate(lines):
        if _FENCE.match(line):
            in_fence = not in_fence
        match = None if in_fence else _MD_HEADING.match(line.strip())
        if match:
            level = len(match.group(1))
            text = match.group(2).strip()
            if level <= 2:
                parent = text
                name = text
            else:
                name = f"{parent} > {text}" if parent else text
            if current is not None and any(ln.strip() for ln in current.lines[1:]):
                sections.append(current)
                current = _Section(name, idx, [line])
            elif current is not None:
                # Heading with no body yet: fold it into the next heading.
                current.lines.append(line)
                current.heading = name
            else:
                current = _Section(name, idx, [line])
            continue
        if current is None:
            current = _Section("", idx, [])
        current.lines.append(line)
    if current is not None:
        sections.append(current)
    return sections


def _trim(section: _Section) -> _Section | None:
    """Drop leading/trailing blank lines (keeping line numbers right)."""
    lines = section.lines
    start = 0
    while start < len(lines) and not lines[start].strip():
        start += 1
    end = len(lines)
    while end > start and not lines[end - 1].strip():
        end -= 1
    if start == end:
        return None
    return _Section(section.heading, section.start + start, lines[start:end], section.entries)


def chunk_file(source: SourceFile) -> list[Chunk]:
    lines = source.text.split("\n")
    is_payload = source.kind == "payload"
    raw_sections = _payload_sections(lines) if is_payload else _markdown_sections(lines)
    title = file_title(source)
    chunks: list[Chunk] = []
    used_ids: dict[str, int] = {}
    for raw in raw_sections:
        for part_no, part in enumerate(_split_oversized(raw), start=1):
            trimmed = _trim(part)
            if trimmed is None:
                continue
            entries = sum(1 for ln in trimmed.lines if is_payload_entry(ln)) if is_payload else 0
            if is_payload and entries == 0 and not chunks and len(trimmed.lines) == 1:
                continue  # a lone file-title comment: no content of its own
            heading = trimmed.heading or title
            slug = slugify(heading) + (f"-part-{part_no}" if part_no > 1 else "")
            used_ids[slug] = used_ids.get(slug, 0) + 1
            if used_ids[slug] > 1:
                slug = f"{slug}-{used_ids[slug]}"
            text = "\n".join(trimmed.lines)
            chunks.append(
                Chunk(
                    doc_id=f"{source.path}#{slug}",
                    path=source.path,
                    category=source.category,
                    kind=source.kind,
                    title=title,
                    section=heading + (f" (part {part_no})" if part_no > 1 else ""),
                    line_start=trimmed.start + 1,
                    line_end=trimmed.start + len(trimmed.lines),
                    text=text,
                    content_hash=sha256_text(text),
                    entry_count=entries,
                )
            )
    return chunks


def count_payload_entries(text: str) -> int:
    return sum(1 for line in text.split("\n") if is_payload_entry(line))
