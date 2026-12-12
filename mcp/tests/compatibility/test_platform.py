"""Platform and environment compatibility: paths, encodings, line endings, optional extras."""

from __future__ import annotations

import socket
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from owasp_hunting_mcp.config import Settings, resolve_paths
from owasp_hunting_mcp.indexing.builder import build_index
from owasp_hunting_mcp.ingestion.scanner import decode_text
from owasp_hunting_mcp.retrieval.lexical import fts5_available
from owasp_hunting_mcp.services import HuntingService
from tests.conftest import make_repo


def test_sqlite_has_fts5() -> None:
    assert fts5_available(), "the Python build must include SQLite FTS5"
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
    conn.close()


def test_paths_with_spaces_and_unicode_build_and_serve(tmp_path: Path) -> None:
    root = make_repo(tmp_path / "dir with spaces" / "Ünïcode checkout")
    settings = Settings(
        repository_dir=root,
        index_dir=tmp_path / "index dir ü",
        cache_dir=tmp_path / "cache dir",
    )
    paths = resolve_paths(settings)
    report = build_index(paths, settings, incremental=False, force=True)
    assert report.action == "built"
    svc = HuntingService(settings, paths)
    try:
        assert svc.open()
        data, *_ = svc.search(
            "unicode probe", mode="lexical", category=None, kind=None, limit=5, offset=0
        )
        assert any(r.category == "Café Injection" for r in data.results)
    finally:
        svc.close()


@pytest.mark.parametrize(
    ("raw", "expected"), [(b"a\r\nb\r\n", "a\nb\n"), (b"a\nb\n", "a\nb\n"), (b"a\rb", "a\nb")]
)
def test_line_endings_normalize_identically(raw: bytes, expected: str) -> None:
    text, errors = decode_text(raw)
    assert text == expected and errors is False


def test_invalid_utf8_is_replaced_and_flagged() -> None:
    text, errors = decode_text(b"caf\xe9 payload")
    assert errors is True and "payload" in text


def test_utf8_bom_is_tolerated() -> None:
    text, _ = decode_text("﻿# Title\n".encode())
    assert text.startswith("# Title")


def test_ordinary_search_makes_no_socket_calls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Offline import and a fresh process must not open network sockets during search.
    calls: list[str] = []

    class Guard(socket.socket):
        def connect(self, *args, **kwargs):
            calls.append("connect")
            raise OSError("network disabled in tests")

    monkeypatch.setattr(socket, "socket", Guard)
    root = make_repo(tmp_path / "offline")
    settings = Settings(repository_dir=root, index_dir=tmp_path / "i", cache_dir=tmp_path / "c")
    paths = resolve_paths(settings)
    build_index(paths, settings, incremental=False, force=True)
    svc = HuntingService(settings, paths)
    assert svc.open()
    svc.search("payload", mode="hybrid", category=None, kind=None, limit=2, offset=0)
    svc.close()
    assert calls == []


def test_cli_runs_as_a_module_with_version() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "owasp_hunting_mcp", "--version"],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert proc.returncode == 0
    assert "1.0.4" in proc.stdout


def test_neural_extra_is_optional() -> None:
    from owasp_hunting_mcp.embeddings.onnx import neural_dependencies_available

    assert isinstance(neural_dependencies_available(), bool)


def test_readonly_install_location_is_not_required(tmp_path: Path) -> None:
    # Index/cache are configurable, so a read-only package directory never needs writes.
    settings = Settings(index_dir=tmp_path / "idx", cache_dir=tmp_path / "cache")
    assert settings.index_dir is not None and settings.index_dir.is_absolute()
