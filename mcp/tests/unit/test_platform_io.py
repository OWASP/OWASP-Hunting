"""Atomic writes, retry on locked files, best-effort removal, and the memory probe."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from owasp_hunting_mcp.platform import fsutil, memory


def test_atomic_write_leaves_no_temp_files_on_failure(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    target = tmp_path / "state.json"
    target.write_text("old", encoding="utf-8")

    def refuse(src: Path, dst: Path) -> None:
        raise OSError("disk went away")

    monkeypatch.setattr(fsutil, "replace_with_retry", refuse)
    with pytest.raises(OSError):
        fsutil.atomic_write_bytes(target, b"new")
    assert target.read_text(encoding="utf-8") == "old"
    assert not list(tmp_path.glob(".state.json.*.tmp"))


def test_replace_retries_while_destination_is_locked(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    src = tmp_path / "src.tmp"
    dst = tmp_path / "dst.json"
    src.write_text("v", encoding="utf-8")
    calls = {"n": 0}
    real_replace = Path.replace

    def flaky(self: Path, target: Path) -> Path:  # type: ignore[no-untyped-def]
        calls["n"] += 1
        if calls["n"] < 3:
            raise PermissionError("held open by another process")
        return real_replace(self, target)

    monkeypatch.setattr(fsutil.time, "sleep", lambda _s: None)
    monkeypatch.setattr(Path, "replace", flaky)
    fsutil.replace_with_retry(src, dst)
    assert calls["n"] == 3
    assert dst.read_text(encoding="utf-8") == "v"


def test_replace_gives_up_after_attempt_limit(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    src = tmp_path / "a"
    src.write_text("x", encoding="utf-8")

    def locked(self: Path, target: Path) -> Path:  # type: ignore[no-untyped-def]
        raise PermissionError("locked")

    monkeypatch.setattr(fsutil.time, "sleep", lambda _s: None)
    monkeypatch.setattr(Path, "replace", locked)
    with pytest.raises(PermissionError):
        fsutil.replace_with_retry(src, tmp_path / "b")


def test_remove_tree_reports_failure_without_raising(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    folder = tmp_path / "busy"
    folder.mkdir()

    def busy(path):  # type: ignore[no-untyped-def]
        raise PermissionError("in use")

    monkeypatch.setattr(fsutil.shutil, "rmtree", busy)
    assert fsutil.remove_tree_best_effort(folder) is False


def test_memory_probe_reports_positive_values_where_supported() -> None:
    usage = memory.rss_bytes()
    if sys.platform in ("win32", "linux"):
        assert usage["peak"] is not None and usage["peak"] > 0
        assert usage["current"] is not None and usage["current"] > 0
    else:  # pragma: no cover - other platforms
        assert set(usage) == {"current", "peak"}
