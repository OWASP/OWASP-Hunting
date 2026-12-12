"""Regression: empty array files are corrupt data, not EOFError; no questions is a clear error."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from owasp_hunting_mcp.evaluation import run_evaluation
from owasp_hunting_mcp.exceptions import IndexDataError, InvalidRequestError
from owasp_hunting_mcp.indexing.storage import read_array


def test_empty_array_file_is_index_data_error(tmp_path: Path) -> None:
    target = tmp_path / "vectors.npy"
    target.write_bytes(b"")
    with pytest.raises(IndexDataError, match="corrupted"):
        read_array(target)


def test_truncated_array_file_is_index_data_error(tmp_path: Path) -> None:
    target = tmp_path / "vectors.npy"
    np.save(target, np.arange(100, dtype=np.float32))
    target.write_bytes(target.read_bytes()[:40])
    with pytest.raises(IndexDataError):
        read_array(target)


def test_evaluation_with_no_questions_is_invalid_request(settings, paths) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(InvalidRequestError, match="No questions"):
        run_evaluation(settings, paths, [])
