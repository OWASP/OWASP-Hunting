"""Regression: a file given as the repository must say it is a file, not a missing directory."""

from __future__ import annotations

from pathlib import Path

import pytest

from owasp_hunting_mcp.config import resolve_paths
from owasp_hunting_mcp.exceptions import RepositoryError


def test_file_as_repository_is_reported_as_file(tmp_path: Path, settings) -> None:  # type: ignore[no-untyped-def]
    target = tmp_path / "VERSION"
    target.write_text("1.0.0\n", encoding="utf-8")
    settings = settings.model_copy(update={"repository_dir": target})
    with pytest.raises(RepositoryError, match="is a file, not a directory"):
        resolve_paths(settings)
