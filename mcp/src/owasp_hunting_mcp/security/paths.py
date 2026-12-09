"""Repository boundary checks that behave the same on Windows and Linux.

Client-supplied paths are always *repository-relative POSIX strings*. They are
validated lexically first (no absolute paths, drive letters, UNC prefixes, ``..``,
NUL bytes, reserved device names), then resolved and checked against the repository
root, so a symlink, junction or reparse point cannot lead outside it.
"""

from __future__ import annotations

import fnmatch
import os
import re
import stat
from pathlib import Path, PurePosixPath

from owasp_hunting_mcp.constants import SECRET_NAME_PATTERNS, WINDOWS_RESERVED_NAMES
from owasp_hunting_mcp.exceptions import PathSecurityError

MAX_RELATIVE_PATH_CHARS = 512
_DRIVE_RE = re.compile(r"^[A-Za-z]:")
_FILE_ATTRIBUTE_REPARSE_POINT = 0x400


def normalize_relative_path(raw: str) -> str:
    """Validate a client-supplied repository-relative path and return it in POSIX form."""
    if not isinstance(raw, str) or not raw.strip():
        raise PathSecurityError("Path must be a non-empty repository-relative path.")
    if len(raw) > MAX_RELATIVE_PATH_CHARS:
        raise PathSecurityError("Path is too long.")
    if "\x00" in raw or any(ord(ch) < 32 for ch in raw):
        raise PathSecurityError("Path contains control characters.")
    candidate = raw.strip().replace("\\", "/")
    if candidate.startswith("/") or candidate.startswith("//") or _DRIVE_RE.match(candidate):
        raise PathSecurityError("Absolute paths are not accepted; use a repository-relative path.")
    parts = [p for p in PurePosixPath(candidate).parts if p not in ("", ".")]
    if not parts:
        raise PathSecurityError("Path must name a file or directory inside the repository.")
    for part in parts:
        if part == "..":
            raise PathSecurityError("Parent-directory segments ('..') are not allowed.")
        if ":" in part:
            raise PathSecurityError("Alternate data streams and drive specifiers are not allowed.")
        if part.split(".")[0].upper() in WINDOWS_RESERVED_NAMES:
            raise PathSecurityError("Reserved device names are not allowed.")
        if part.endswith((" ", ".")):
            raise PathSecurityError("Path segments may not end with a space or dot.")
    return "/".join(parts)


def is_link_or_reparse(path: Path) -> bool:
    """True for symlinks, Windows junctions and any other reparse point."""
    try:
        st = os.lstat(path)
    except OSError:
        return False
    if stat.S_ISLNK(st.st_mode):
        return True
    attrs = getattr(st, "st_file_attributes", 0)
    if attrs & _FILE_ATTRIBUTE_REPARSE_POINT:  # pragma: no cover - Windows only
        return True
    isjunction = getattr(os.path, "isjunction", None)
    return bool(isjunction and isjunction(path))


def resolve_inside(root: Path, relative: str) -> Path:
    """Resolve ``relative`` under ``root`` and refuse anything that escapes it."""
    clean = normalize_relative_path(relative)
    root_resolved = root.resolve()
    current = root_resolved
    for part in clean.split("/"):
        current = current / part
        if is_link_or_reparse(current):
            raise PathSecurityError(
                "Symbolic links, junctions and reparse points are not followed."
            )
    resolved = current.resolve()
    if resolved != root_resolved and root_resolved not in resolved.parents:
        raise PathSecurityError("Path resolves outside the repository.")
    return resolved


def looks_like_secret_file(name: str) -> bool:
    lowered = name.lower()
    return any(fnmatch.fnmatchcase(lowered, pattern) for pattern in SECRET_NAME_PATTERNS)
