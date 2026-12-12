"""Content hashes, corpus fingerprints and read-only Git metadata."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

GIT_TIMEOUT_S = 5.0
_SHA_RE = re.compile(r"^[0-9a-f]{40}([0-9a-f]{24})?$")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def corpus_fingerprint(entries: Iterable[tuple[str, str]]) -> str:
    """Order-independent fingerprint of (relative_path, sha256) pairs."""
    digest = hashlib.sha256()
    for path, file_hash in sorted(entries):
        digest.update(path.encode("utf-8"))
        digest.update(b"\0")
        digest.update(file_hash.encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


@dataclass(frozen=True)
class GitInfo:
    available: bool
    commit: str | None = None
    branch: str | None = None
    dirty: bool | None = None
    changed_paths: frozenset[str] = field(default_factory=frozenset)
    source: str = "unavailable"


def _run_git(repo: Path, *args: str) -> str | None:
    git = shutil.which("git")
    if git is None:
        return None
    env = dict(os.environ)
    env["GIT_OPTIONAL_LOCKS"] = "0"  # never take index.lock: we are strictly read-only
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [git, "-C", str(repo), *args],
            capture_output=True,
            timeout=GIT_TIMEOUT_S,
            env=env,
            check=False,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8", errors="replace")


def read_git_info(repo: Path) -> GitInfo:
    """Commit, branch and dirty state. Uses git when present, else reads .git directly."""
    head = _run_git(repo, "rev-parse", "HEAD")
    if head is not None and _SHA_RE.match(head.strip()):
        branch = (_run_git(repo, "rev-parse", "--abbrev-ref", "HEAD") or "").strip() or None
        status = _run_git(
            repo, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--", "."
        )
        changed: set[str] = set()
        if status is not None:
            records = status.split("\0")
            i = 0
            while i < len(records):
                rec = records[i]
                if len(rec) > 3:
                    changed.add(rec[3:])
                    if rec[0] in "RC":  # rename/copy: next record is the source path
                        i += 1
                i += 1
        return GitInfo(
            available=True,
            commit=head.strip(),
            branch=None if branch == "HEAD" else branch,
            dirty=None if status is None else bool(changed),
            changed_paths=frozenset(changed),
            source="git",
        )
    return _read_git_files(repo)


def _read_git_files(repo: Path) -> GitInfo:
    git_dir = repo / ".git"
    try:
        head = (git_dir / "HEAD").read_text(encoding="utf-8").strip()
    except OSError:
        return GitInfo(available=False)
    if _SHA_RE.match(head):
        return GitInfo(available=True, commit=head, source="git-files")
    if not head.startswith("ref: "):
        return GitInfo(available=False)
    ref = head[5:].strip()
    if ".." in ref.split("/") or ref.startswith("/"):
        # A HEAD must not point outside the git directory; refuse rather than read it.
        return GitInfo(available=False)
    branch = ref.removeprefix("refs/heads/")
    try:
        commit = (git_dir / Path(*ref.split("/"))).read_text(encoding="utf-8").strip()
    except OSError:
        commit = _packed_ref(git_dir, ref) or ""
    if commit and _SHA_RE.match(commit):
        return GitInfo(available=True, commit=commit, branch=branch, source="git-files")
    return GitInfo(available=True, branch=branch, source="git-files")


def _packed_ref(git_dir: Path, ref: str) -> str | None:
    try:
        for line in (git_dir / "packed-refs").read_text(encoding="utf-8").splitlines():
            parts = line.split(" ", 1)
            if len(parts) == 2 and parts[1].strip() == ref:
                return parts[0].strip()
    except OSError:
        return None
    return None


def tracked_files_missing_on_disk(repo: Path) -> list[str]:
    """Files git tracks at HEAD that are absent from the working tree.

    Antivirus quarantine and accidental deletion both produce this state. The scanner only
    sees files that exist, so without this check a missing file disappears from the index
    silently. Returns an empty list when git is unavailable.
    """
    out = _run_git(repo, "ls-files", "-z")
    if out is None:
        return []
    missing: list[str] = []
    for rel in out.split("\0"):
        if not rel or rel.startswith(".") or rel.split("/", 1)[0] in {"mcp", "scripts", ".github"}:
            continue
        if not (repo / rel).exists():
            missing.append(rel)
    return sorted(missing)
