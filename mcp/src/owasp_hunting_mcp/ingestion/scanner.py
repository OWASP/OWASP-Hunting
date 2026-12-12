"""Discover indexable files inside the repository boundary."""

from __future__ import annotations

import os
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from owasp_hunting_mcp.constants import (
    EXCLUDED_DIRS,
    PAYLOAD_SUFFIX,
    ROOT_CATEGORY,
    SUPPORTED_SUFFIXES,
)
from owasp_hunting_mcp.ingestion.fingerprint import sha256_bytes
from owasp_hunting_mcp.security.paths import is_link_or_reparse, looks_like_secret_file

# Directories pruned wherever they appear (not only at the top level).
ALWAYS_PRUNED = frozenset({".git", "node_modules", "__pycache__", ".venv", "venv"})
BINARY_SNIFF_BYTES = 8192


@dataclass(frozen=True)
class SourceFile:
    path: str  # repository-relative, POSIX separators
    category: str
    kind: str  # payload | readme | project_doc | changelog | release_notes
    size: int
    sha256: str
    text: str
    decode_errors: bool


@dataclass
class ScanResult:
    files: list[SourceFile] = field(default_factory=list)
    skipped: Counter[str] = field(default_factory=Counter)
    case_collisions: list[tuple[str, str]] = field(default_factory=list)
    unreadable: list[str] = field(default_factory=list)


def classify(rel_path: str) -> tuple[str, str]:
    """Return (category, kind) for a repository-relative path."""
    parts = rel_path.split("/")
    name = parts[-1]
    lower = name.lower()
    if len(parts) == 1:
        if lower == "changelog.md":
            return ROOT_CATEGORY, "changelog"
        if lower.startswith("release_notes"):
            return ROOT_CATEGORY, "release_notes"
        return ROOT_CATEGORY, "project_doc"
    category = parts[0]
    if lower == "readme.md":
        return category, "readme"
    if lower.endswith(PAYLOAD_SUFFIX):
        return category, "payload"
    return category, "category_doc"


def decode_text(data: bytes) -> tuple[str, bool]:
    """UTF-8 (BOM tolerated) with replacement; normalize CRLF/CR to LF."""
    try:
        text = data.decode("utf-8-sig")
        errors = False
    except UnicodeDecodeError:
        text = data.decode("utf-8-sig", errors="replace")
        errors = True
    return text.replace("\r\n", "\n").replace("\r", "\n"), errors


def scan_repository(root: Path, max_file_bytes: int) -> ScanResult:
    root = root.resolve()
    result = ScanResult()
    seen_casefold: dict[str, str] = {}
    for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        current = Path(dirpath)
        rel_dir = current.relative_to(root)
        keep = []
        for name in sorted(dirnames):
            full = current / name
            if name in ALWAYS_PRUNED or (not rel_dir.parts and name in EXCLUDED_DIRS):
                result.skipped["excluded_directory"] += 1
            elif name.startswith("."):
                result.skipped["hidden_directory"] += 1
            elif is_link_or_reparse(full):
                result.skipped["symlink_or_reparse_point"] += 1
            else:
                keep.append(name)
        dirnames[:] = keep
        for name in sorted(filenames):
            full = current / name
            rel = (rel_dir / name).as_posix()
            suffix = Path(name).suffix.lower()
            if suffix not in SUPPORTED_SUFFIXES:
                result.skipped["unsupported_type"] += 1
                continue
            if name.startswith(".") or looks_like_secret_file(name):
                result.skipped["sensitive_or_hidden_name"] += 1
                continue
            if is_link_or_reparse(full):
                result.skipped["symlink_or_reparse_point"] += 1
                continue
            try:
                resolved = full.resolve()
                if root not in resolved.parents:
                    result.skipped["outside_repository"] += 1
                    continue
                size = full.stat().st_size
                if size > max_file_bytes:
                    result.skipped["too_large"] += 1
                    continue
                data = full.read_bytes()
            except OSError:
                result.skipped["unreadable"] += 1
                result.unreadable.append(rel)
                continue
            if b"\x00" in data[:BINARY_SNIFF_BYTES]:
                result.skipped["binary"] += 1
                continue
            key = rel.casefold()
            if key in seen_casefold:
                result.case_collisions.append((seen_casefold[key], rel))
            seen_casefold[key] = rel
            text, decode_errors = decode_text(data)
            category, kind = classify(rel)
            result.files.append(
                SourceFile(
                    path=rel,
                    category=category,
                    kind=kind,
                    size=size,
                    sha256=sha256_bytes(data),
                    text=text,
                    decode_errors=decode_errors,
                )
            )
    result.files.sort(key=lambda f: f.path)
    return result
