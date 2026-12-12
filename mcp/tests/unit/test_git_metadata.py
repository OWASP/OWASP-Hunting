"""Regression: git metadata is read correctly for branches, packed refs and detached HEADs,
and a hostile HEAD cannot make the reader escape the git directory."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from owasp_hunting_mcp.ingestion.fingerprint import read_git_info

GIT = shutil.which("git")
pytestmark = pytest.mark.skipif(GIT is None, reason="git not installed")


def _git(repo: Path, *args: str) -> str:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
    }
    out = subprocess.run(
        [GIT, "-C", str(repo), "-c", "commit.gpgsign=false", *args],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    return out.stdout.strip()


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    path = tmp_path / "repo"
    path.mkdir()
    _git(path, "init", "-q", "-b", "main")
    (path / "README.md").write_text("x\n", encoding="utf-8")
    _git(path, "add", ".")
    _git(path, "commit", "-q", "-m", "init")
    return path


def test_git_cli_reports_branch_and_commit(repo: Path) -> None:
    info = read_git_info(repo)
    assert info.available and info.branch == "main"
    assert len(info.commit or "") == 40
    assert info.dirty is False


def test_dirty_tree_lists_changed_paths(repo: Path) -> None:
    (repo / "README.md").write_text("changed\n", encoding="utf-8")
    info = read_git_info(repo)
    assert info.dirty is True
    assert "README.md" in info.changed_paths


def test_file_reader_handles_packed_refs(repo: Path) -> None:
    from owasp_hunting_mcp.ingestion.fingerprint import _read_git_files

    _git(repo, "pack-refs", "--all")
    info = _read_git_files(repo)
    assert info.available and info.branch == "main" and len(info.commit or "") == 40


def test_detached_head_has_no_branch(repo: Path) -> None:
    sha = _git(repo, "rev-parse", "HEAD")
    _git(repo, "checkout", "-q", "--detach", sha)
    info = read_git_info(repo)
    assert info.commit == sha
    assert info.branch is None


def test_hostile_head_cannot_escape_git_dir(tmp_path: Path) -> None:
    from owasp_hunting_mcp.ingestion.fingerprint import _read_git_files

    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / ".git" / "HEAD").write_text("ref: refs/../../../secret\n", encoding="utf-8")
    info = _read_git_files(repo)
    assert info.available is False
