"""Index JSON storage: byte-stable output, and bad input becomes IndexDataError."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from owasp_hunting_mcp.exceptions import IndexDataError
from owasp_hunting_mcp.indexing.storage import read_json, write_json


def test_round_trip_is_sorted_compact_utf8(tmp_path: Path) -> None:
    target = tmp_path / "doc.json"
    write_json(target, {"b": 1, "a": "naïve ✓"})
    raw = target.read_bytes()
    assert raw == '{"a":"naïve ✓","b":1}'.encode()
    assert read_json(target) == {"a": "naïve ✓", "b": 1}


def test_writing_nan_fails_instead_of_emitting_invalid_json(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        write_json(tmp_path / "bad.json", {"score": math.nan})
    assert not (tmp_path / "bad.json").exists()


def test_invalid_utf8_is_reported_as_index_error(tmp_path: Path) -> None:
    target = tmp_path / "bad.json"
    target.write_bytes(b'{"k": "\xff\xfe"}')
    with pytest.raises(IndexDataError, match="not valid JSON"):
        read_json(target)


def test_truncated_json_is_reported_as_index_error(tmp_path: Path) -> None:
    target = tmp_path / "trunc.json"
    target.write_bytes(b'{"k": [1, 2')
    with pytest.raises(IndexDataError, match="not valid JSON"):
        read_json(target)


def test_excessive_nesting_is_reported_as_index_error(tmp_path: Path) -> None:
    target = tmp_path / "deep.json"
    target.write_bytes(b"[" * 100_000 + b"]" * 100_000)
    with pytest.raises(IndexDataError, match="not valid JSON"):
        read_json(target)


def test_missing_file_is_reported_as_index_error(tmp_path: Path) -> None:
    with pytest.raises(IndexDataError, match="missing"):
        read_json(tmp_path / "absent.json")
