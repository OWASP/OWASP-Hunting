"""Safe serialization: JSON (standard library) and NumPy ``.npy`` with ``allow_pickle=False`` only.

No pickle, joblib or other code-executing formats are ever read.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from owasp_hunting_mcp.exceptions import IndexDataError
from owasp_hunting_mcp.platform.fsutil import atomic_write_bytes

MAX_JSON_BYTES = 256 * 1024 * 1024


def write_json(path: Path, data: Any) -> None:
    # Sorted keys and compact separators keep index files byte-stable across rebuilds.
    # allow_nan=False makes a NaN fail the build instead of being written as an invalid token.
    payload = json.dumps(
        data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    atomic_write_bytes(path, payload.encode("utf-8"))


def read_json(path: Path, max_bytes: int = MAX_JSON_BYTES) -> Any:
    try:
        size = path.stat().st_size
        if size > max_bytes:
            raise IndexDataError(f"Index file {path.name} exceeds the size limit.")
        return json.loads(path.read_bytes())
    except FileNotFoundError:
        raise IndexDataError(f"Index file {path.name} is missing.") from None
    except (ValueError, RecursionError):  # JSONDecodeError, bad UTF-8, excessive nesting
        raise IndexDataError(f"Index file {path.name} is not valid JSON.") from None


def write_array(path: Path, array: npt.NDArray[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as fh:
        np.save(fh, np.ascontiguousarray(array), allow_pickle=False)


def read_array(path: Path, dtype: Any | None = None, ndim: int | None = None) -> npt.NDArray[Any]:
    try:
        array = np.load(path, allow_pickle=False, mmap_mode=None)
    except FileNotFoundError:
        raise IndexDataError(f"Index file {path.name} is missing.") from None
    except (ValueError, OSError, EOFError):
        raise IndexDataError(f"Index file {path.name} is corrupted or not a NumPy array.") from None
    if not isinstance(array, np.ndarray) or array.dtype == object:
        raise IndexDataError(f"Index file {path.name} has an unsupported format.")
    if dtype is not None and array.dtype != np.dtype(dtype):
        raise IndexDataError(f"Index file {path.name} has dtype {array.dtype}, expected {dtype}.")
    if ndim is not None and array.ndim != ndim:
        raise IndexDataError(
            f"Index file {path.name} has {array.ndim} dimensions, expected {ndim}."
        )
    return array
