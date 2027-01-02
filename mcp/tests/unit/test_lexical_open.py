"""``FTS5Backend.open`` must not leak its SQLite connection when validation fails."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pytest

from owasp_hunting_mcp.exceptions import IndexDataError
from owasp_hunting_mcp.retrieval.base import PreparedQuery
from owasp_hunting_mcp.retrieval.lexical import FILE_NAME, FTS5Backend

ROWS = [(0, "SQL Injection", "Overview", "union select"), (1, "XSS", "Overview", "script alert")]


class CloseFails(sqlite3.Connection):
    """Releases the connection, then reports an error while doing so."""

    def close(self) -> None:
        super().close()
        raise sqlite3.OperationalError("close failed")


@pytest.fixture
def db(tmp_path: Path) -> Path:
    path = tmp_path / FILE_NAME
    FTS5Backend.build(path, ROWS)
    return path


@pytest.fixture
def opened(monkeypatch: pytest.MonkeyPatch) -> list[sqlite3.Connection]:
    """Every file-backed connection opened during the test, held so GC cannot close it."""
    connections: list[sqlite3.Connection] = []
    real_connect = sqlite3.connect

    def connect(database: Any, *args: Any, **kwargs: Any) -> sqlite3.Connection:
        conn = real_connect(database, *args, **kwargs)
        if database != ":memory:":
            connections.append(conn)
        return conn

    monkeypatch.setattr(sqlite3, "connect", connect)
    return connections


def assert_all_closed(connections: list[sqlite3.Connection]) -> None:
    assert connections, "open() never connected to the index file"
    for conn in connections:
        with pytest.raises(sqlite3.ProgrammingError, match="closed"):
            conn.execute("SELECT 1")


def test_sqlite_error_closes_connection(tmp_path: Path, opened: list[sqlite3.Connection]) -> None:
    path = tmp_path / FILE_NAME
    path.write_bytes(b"this is not a sqlite database" * 100)

    with pytest.raises(IndexDataError, match="could not be opened: DatabaseError"):
        FTS5Backend.open(path, len(ROWS), 5.0, 2.0)

    assert_all_closed(opened)


def test_failed_integrity_check_closes_connection(
    db: Path, opened: list[sqlite3.Connection]
) -> None:
    # Claim free pages that do not exist (SQLite header offset 36): readable, but corrupt.
    data = bytearray(db.read_bytes())
    data[36:40] = (5).to_bytes(4, "big")
    db.write_bytes(data)

    with pytest.raises(IndexDataError, match="failed the integrity check"):
        FTS5Backend.open(db, len(ROWS), 5.0, 2.0)

    assert_all_closed(opened)


def test_document_count_mismatch_closes_connection(
    db: Path, opened: list[sqlite3.Connection]
) -> None:
    with pytest.raises(IndexDataError, match="does not match the document store"):
        FTS5Backend.open(db, len(ROWS) + 1, 5.0, 2.0)

    assert_all_closed(opened)


def test_cleanup_error_does_not_replace_original_error(
    db: Path, monkeypatch: pytest.MonkeyPatch, opened: list[sqlite3.Connection]
) -> None:
    recording_connect = sqlite3.connect
    monkeypatch.setattr(
        sqlite3, "connect", lambda *a, **kw: recording_connect(*a, **{"factory": CloseFails, **kw})
    )
    monkeypatch.setattr("owasp_hunting_mcp.retrieval.lexical.fts5_available", lambda: True)

    with pytest.raises(IndexDataError, match="does not match the document store"):
        FTS5Backend.open(db, len(ROWS) + 1, 5.0, 2.0)

    assert_all_closed(opened)


def test_successful_open_keeps_connection_usable(db: Path) -> None:
    backend = FTS5Backend.open(db, len(ROWS), 5.0, 2.0)
    try:
        hits = backend.search(PreparedQuery.from_text("union"), 5, None)
        assert hits.indices.tolist() == [0]
    finally:
        backend.close()
