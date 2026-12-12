"""Metadata that actually exists in the repository: README sections, links, changelog."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field

from owasp_hunting_mcp.constants import ROOT_CATEGORY
from owasp_hunting_mcp.ingestion.parser import count_payload_entries, file_title
from owasp_hunting_mcp.ingestion.scanner import SourceFile

_LINK = re.compile(r"\[([^\]\n]{1,300})\]\((https?://[^\s)]{1,2000})\)")
_H2 = re.compile(r"^##\s+(.+?)\s*$")
_CHANGELOG_VERSION = re.compile(r"^##\s+\[([^\]]+)\](?:\s*-\s*(\S+))?")
_BULLET = re.compile(r"^\s*[-*]\s+(.*)$")


def markdown_h2_sections(text: str) -> dict[str, str]:
    """Map each ``## heading`` to its body (fenced code respected)."""
    sections: dict[str, list[str]] = {}
    current: str | None = None
    in_fence = False
    for line in text.split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
        match = None if in_fence else _H2.match(line)
        if match:
            current = match.group(1).strip()
            sections.setdefault(current, [])
            continue
        if current is not None:
            sections[current].append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}


def extract_links(text: str) -> list[tuple[str, str]]:
    seen: set[str] = set()
    links = []
    for title, url in _LINK.findall(text):
        if url not in seen:
            seen.add(url)
            links.append((title.strip(), url))
    return links


@dataclass
class FileInfo:
    path: str
    category: str
    kind: str
    title: str
    size: int
    sha256: str
    payload_entries: int
    decode_errors: bool


@dataclass
class CategoryInfo:
    name: str
    title: str | None = None
    description: str | None = None
    attack_vectors: list[str] = field(default_factory=list)
    testing_approach: str | None = None
    readme_path: str | None = None
    files: list[str] = field(default_factory=list)
    payload_files: list[str] = field(default_factory=list)
    payload_entries: int = 0
    references: list[tuple[str, str]] = field(default_factory=list)
    sections: list[str] = field(default_factory=list)


@dataclass
class ChangelogEntry:
    version: str
    date: str | None
    body: str


@dataclass
class RepositoryMetadata:
    files: list[FileInfo]
    categories: dict[str, CategoryInfo]
    changelog: list[ChangelogEntry]
    contributing_sections: dict[str, str]
    security_policy: str | None
    disclaimer: str | None
    readme: str | None
    license_name: str | None


def _first_paragraph(text: str) -> str | None:
    para: list[str] = []
    for line in text.split("\n"):
        if not line.strip():
            if para:
                break
            continue
        para.append(line.strip())
    return " ".join(para) or None


def parse_changelog(text: str) -> list[ChangelogEntry]:
    entries: list[ChangelogEntry] = []
    current: ChangelogEntry | None = None
    body: list[str] = []
    for line in text.split("\n"):
        match = _CHANGELOG_VERSION.match(line)
        if match:
            if current is not None:
                current.body = "\n".join(body).strip()
                entries.append(current)
            current = ChangelogEntry(match.group(1), match.group(2), "")
            body = []
        elif current is not None:
            if line.startswith("[") and "]: http" in line:
                continue  # link reference definitions at the bottom
            body.append(line)
    if current is not None:
        current.body = "\n".join(body).strip()
        entries.append(current)
    return entries


def detect_license(text: str | None) -> str | None:
    if not text:
        return None
    head = text.strip().split("\n", 1)[0].strip()
    return head if head.lower().endswith("license") and len(head) < 80 else None


def build_metadata(files: list[SourceFile], license_text: str | None) -> RepositoryMetadata:
    infos: list[FileInfo] = []
    categories: dict[str, CategoryInfo] = {}
    by_category: dict[str, list[SourceFile]] = defaultdict(list)
    for source in files:
        entries = count_payload_entries(source.text) if source.kind == "payload" else 0
        infos.append(
            FileInfo(
                path=source.path,
                category=source.category,
                kind=source.kind,
                title=file_title(source),
                size=source.size,
                sha256=source.sha256,
                payload_entries=entries,
                decode_errors=source.decode_errors,
            )
        )
        by_category[source.category].append(source)
    for name, sources in sorted(by_category.items()):
        if name == ROOT_CATEGORY:
            continue
        info = CategoryInfo(name=name)
        for source in sources:
            info.files.append(source.path)
            if source.kind == "payload":
                info.payload_files.append(source.path)
                info.payload_entries += count_payload_entries(source.text)
            elif source.kind == "readme":
                info.readme_path = source.path
                info.title = file_title(source)
                sections = markdown_h2_sections(source.text)
                info.sections = list(sections)
                info.description = _first_paragraph(sections.get("Description", ""))
                info.testing_approach = _first_paragraph(sections.get("Testing Approach", ""))
                vectors = sections.get("Common Attack Vectors", "")
                info.attack_vectors = [
                    m.group(1).strip() for ln in vectors.split("\n") if (m := _BULLET.match(ln))
                ]
                info.references = extract_links(sections.get("References", ""))
        categories[name] = info
    root = {s.path: s for s in by_category.get(ROOT_CATEGORY, [])}
    changelog = parse_changelog(root["CHANGELOG.md"].text) if "CHANGELOG.md" in root else []
    contributing = (
        markdown_h2_sections(root["CONTRIBUTING.md"].text) if "CONTRIBUTING.md" in root else {}
    )
    return RepositoryMetadata(
        files=infos,
        categories=categories,
        changelog=changelog,
        contributing_sections=contributing,
        security_policy=root["SECURITY.md"].text if "SECURITY.md" in root else None,
        disclaimer=root["DISCLAIMER.md"].text if "DISCLAIMER.md" in root else None,
        readme=root["README.md"].text if "README.md" in root else None,
        license_name=detect_license(license_text),
    )
