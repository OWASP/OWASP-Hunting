"""Utilities: benchmark statistics, build lock, memory probe, path/locking helpers."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from owasp_hunting_mcp.benchmarking import run_benchmark, summarize
from owasp_hunting_mcp.exceptions import IndexLockedError
from owasp_hunting_mcp.platform import memory
from owasp_hunting_mcp.platform.fsutil import atomic_write_bytes, remove_tree_best_effort
from owasp_hunting_mcp.platform.locking import exclusive_lock


def test_summarize_reports_all_percentiles() -> None:
    stats = summarize([1.0, 2.0, 3.0, 4.0, 100.0])
    assert stats["n"] == 5
    assert stats["min"] == 1.0 and stats["max"] == 100.0
    assert stats["median"] == 3.0
    assert stats["p90"] <= stats["p95"] <= stats["p99"] <= stats["max"]
    assert summarize([]) == {"n": 0}


def test_benchmark_reports_measured_values_only(settings, paths, built, tmp_path) -> None:  # type: ignore[no-untyped-def]
    queries = tmp_path / "queries.json"
    queries.write_text(json.dumps(["sql injection", "cross site scripting"]), encoding="utf-8")
    report = run_benchmark(settings, paths, iterations=2, queries_file=queries)
    assert report["startup_ms"]["cold"] > 0
    assert report["uncached_search"]["hybrid"]["latency_ms"]["n"] == 4
    assert report["cached_search_ms"]["n"] == 4
    assert {"1", "5", "10", "20"} == set(report["concurrency"])
    assert report["environment"]["index_version"] == built.version
    assert report["query_embedding_ms"].get("skipped")  # neural disabled: not measured


def test_benchmark_rejects_bad_query_file(settings, paths, built, tmp_path) -> None:  # type: ignore[no-untyped-def]
    bad = tmp_path / "bad.json"
    bad.write_text('{"not": "a list"}', encoding="utf-8")
    with pytest.raises(ValueError):
        run_benchmark(settings, paths, iterations=1, queries_file=bad)


def test_benchmark_without_index_reports_error(settings, paths) -> None:  # type: ignore[no-untyped-def]
    report = run_benchmark(settings, paths, iterations=1)
    assert "error" in report


def test_build_lock_excludes_second_holder(tmp_path: Path) -> None:
    lock = tmp_path / ".build.lock"
    with exclusive_lock(lock, timeout_s=0.2, poll_s=0.01):
        assert lock.exists()
        with pytest.raises(IndexLockedError), exclusive_lock(lock, timeout_s=0.2, poll_s=0.01):
            pass
    assert not lock.exists()


def test_stale_lock_is_recovered(tmp_path: Path) -> None:
    import os
    import time

    lock = tmp_path / ".build.lock"
    lock.write_text("{}", encoding="utf-8")
    old = time.time() - 10_000
    os.utime(lock, (old, old))
    with exclusive_lock(lock, timeout_s=0.5, stale_after_s=60, poll_s=0.01):
        assert lock.exists()
    assert not lock.exists()


def test_atomic_write_and_tree_removal(tmp_path: Path) -> None:
    target = tmp_path / "nested" / "file.json"
    atomic_write_bytes(target, b"one")
    atomic_write_bytes(target, b"two")
    assert target.read_bytes() == b"two"
    assert not list(target.parent.glob(".file.json.*.tmp"))
    assert remove_tree_best_effort(tmp_path / "nested") is True
    assert remove_tree_best_effort(tmp_path / "missing") is True


def test_memory_probe_returns_numeric_or_none() -> None:
    usage = memory.rss_bytes()
    assert set(usage) == {"current", "peak"}
    for value in usage.values():
        assert value is None or value > 0


def test_lock_left_by_dead_process_is_taken_over_immediately(tmp_path: Path) -> None:
    """Regression: a crashed build blocked every later build for the full stale window."""
    import json as _json

    lock = tmp_path / ".build.lock"
    # PID 2**31-2 is not a live process on Windows or POSIX here.
    lock.write_text(_json.dumps({"pid": 2**31 - 2, "created": 0}), encoding="utf-8")
    with exclusive_lock(lock, timeout_s=0.5, stale_after_s=10_000, poll_s=0.01):
        assert lock.exists()
    assert not lock.exists()


def test_lock_held_by_live_process_is_respected(tmp_path: Path) -> None:
    import json as _json
    import os as _os

    lock = tmp_path / ".build.lock"
    lock.write_text(_json.dumps({"pid": _os.getpid(), "created": 0}), encoding="utf-8")
    # Owner == this process is treated as alive, so the lock must not be stolen.
    with (
        pytest.raises(IndexLockedError),
        exclusive_lock(lock, timeout_s=0.05, stale_after_s=10_000, poll_s=0.01),
    ):
        pass
