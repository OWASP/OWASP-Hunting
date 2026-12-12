"""Regression: a tracked file deleted or quarantined from the working tree must be reported."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from owasp_hunting_mcp.ingestion.fingerprint import tracked_files_missing_on_disk

GIT = shutil.which("git")


@pytest.mark.skipif(GIT is None, reason="git not installed")
def test_deleted_tracked_file_is_reported(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "XSS").mkdir(parents=True)
    (repo / "XSS" / "README.md").write_text("# XSS\n", encoding="utf-8")
    (repo / "XSS" / "payloads.txt").write_text("<script>\n", encoding="utf-8")
    env = {
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
        "HOME": str(tmp_path),
    }
    subprocess.run([GIT, "-C", str(repo), "init", "-q"], check=True)
    subprocess.run([GIT, "-C", str(repo), "add", "."], check=True, env=env)
    subprocess.run(
        [GIT, "-C", str(repo), "-c", "commit.gpgsign=false", "commit", "-q", "-m", "x"],
        check=True,
        env=env,
    )
    assert tracked_files_missing_on_disk(repo) == []
    (repo / "XSS" / "payloads.txt").unlink()
    assert tracked_files_missing_on_disk(repo) == ["XSS/payloads.txt"]


def test_non_git_directory_reports_nothing(tmp_path: Path) -> None:
    (tmp_path / "XSS").mkdir()
    (tmp_path / "XSS" / "README.md").write_text("x", encoding="utf-8")
    assert tracked_files_missing_on_disk(tmp_path) == []
