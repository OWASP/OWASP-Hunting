"""Reproducible local latency measurements against the active index.

Reports minimum, mean, median, p90, p95, p99 and maximum (milliseconds) for every operation,
together with the environment. Values are only what this machine measured; nothing is
estimated or copied from elsewhere.
"""

from __future__ import annotations

import json
import os
import platform
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

from owasp_hunting_mcp.config import ResolvedPaths, Settings
from owasp_hunting_mcp.embeddings.runtime import load_neural
from owasp_hunting_mcp.indexing import snapshot as snap
from owasp_hunting_mcp.platform.memory import rss_bytes
from owasp_hunting_mcp.search.engine import SearchEngine
from owasp_hunting_mcp.security.text import clean_query
from owasp_hunting_mcp.services import HuntingService

DEFAULT_QUERIES = [
    "blind time based sql injection",
    "cross site scripting payloads",
    "server side request forgery cloud metadata",
    "xxe external entity",
    "jwt none algorithm",
    "path traversal file read",
    "command injection argument",
    "csrf token bypass",
    "open redirect",
    "ssti template injection",
]
CONCURRENCY_LEVELS = (1, 5, 10, 20)


def summarize(samples_ms: list[float]) -> dict[str, float | int]:
    if not samples_ms:
        return {"n": 0}
    arr = np.asarray(samples_ms, dtype=np.float64)
    return {
        "n": int(arr.size),
        "min": round(float(np.min(arr)), 3),
        "mean": round(float(arr.mean()), 3),
        "median": round(float(np.median(arr)), 3),
        "p90": round(float(np.percentile(arr, 90)), 3),
        "p95": round(float(np.percentile(arr, 95)), 3),
        "p99": round(float(np.percentile(arr, 99)), 3),
        "max": round(float(np.max(arr)), 3),
    }


def _environment(paths: ResolvedPaths) -> dict[str, Any]:
    import importlib.metadata as md

    pointer = snap.read_current(paths.index_root)
    return {
        "os": f"{platform.system()} {platform.release()}",
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "python": platform.python_version(),
        "mcp_sdk": md.version("mcp"),
        "numpy": np.__version__,
        "index_version": pointer["version"] if pointer else None,
        "executable": Path(sys.executable).name,
    }


def _queries(queries_file: Path | None) -> list[str]:
    if queries_file is None:
        return list(DEFAULT_QUERIES)
    data = json.loads(queries_file.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not all(isinstance(q, str) for q in data) or not data:
        raise ValueError("queries file must contain a non-empty JSON list of strings")
    return data[:200]


def run_benchmark(
    settings: Settings,
    paths: ResolvedPaths,
    *,
    iterations: int = 30,
    queries_file: Path | None = None,
) -> dict[str, Any]:
    queries = _queries(queries_file)
    report: dict[str, Any] = {
        "environment": _environment(paths),
        "iterations": iterations,
        "queries": len(queries),
    }

    # Cold and warm startup: snapshot load with full checksum verification.
    cold_service = HuntingService(settings, paths)
    t0 = time.perf_counter()
    loaded_ok = cold_service.open()
    cold_ms = (time.perf_counter() - t0) * 1000
    if not loaded_ok:
        return {**report, "error": "no active index; run: owasp-hunting-mcp index build"}
    warm_samples = []
    for _ in range(5):
        svc = HuntingService(settings, paths)
        t1 = time.perf_counter()
        svc.open()
        warm_samples.append((time.perf_counter() - t1) * 1000)
        svc.close()
    report["startup_ms"] = {"cold": round(cold_ms, 3), "warm": summarize(warm_samples)}

    loaded = cold_service._loaded
    assert loaded is not None
    snapshot = loaded.snapshot
    report["index"] = {
        "documents": snapshot.num_docs,
        "payload_entries": int(snapshot.manifest["corpus"]["payload_entries"]),
        "bytes": sum(int(info["bytes"]) for info in snapshot.manifest["files"].values()),
        "backends": snapshot.manifest.get("backends", []),
    }

    # Uncached search by mode: the engine itself, no response cache.
    uncached: dict[str, Any] = {}
    engine = loaded.engine
    for mode in ("lexical", "semantic", "hybrid"):
        samples: list[float] = []
        active: dict[str, str] = {}
        for _ in range(iterations):
            for query in queries:
                started = time.perf_counter()
                outcome = engine.search(query, mode=mode, limit=10)
                samples.append((time.perf_counter() - started) * 1000)
                active[query] = outcome.mode_active
        uncached[mode] = {
            "latency_ms": summarize(samples),
            "active_modes": sorted(set(active.values())),
        }
    report["uncached_search"] = uncached

    # Cached search through the service (response cache enabled).
    cached_service = HuntingService(
        settings.model_copy(update={"cache_capacity": max(settings.cache_capacity, 256)}), paths
    )
    cached_service.open()
    cached_service.search(queries[0], mode="hybrid", category=None, kind=None, limit=10, offset=0)
    cached: list[float] = []
    for _ in range(iterations * len(queries)):
        started = time.perf_counter()
        cached_service.search(
            queries[0], mode="hybrid", category=None, kind=None, limit=10, offset=0
        )
        cached.append((time.perf_counter() - started) * 1000)
    report["cached_search_ms"] = summarize(cached)
    cached_service.close()

    # Concurrency: throughput and latency for N simultaneous uncached requests.
    concurrency: dict[str, Any] = {}
    for workers in CONCURRENCY_LEVELS:
        total = max(workers * 4, 20)
        work = [queries[i % len(queries)] for i in range(total)]
        latencies: list[float] = []

        def one(q: str, eng: SearchEngine = engine) -> float:
            started = time.perf_counter()
            eng.search(q, mode="hybrid", limit=10)
            return (time.perf_counter() - started) * 1000

        wall = time.perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            latencies = list(pool.map(one, work))
        elapsed = time.perf_counter() - wall
        concurrency[str(workers)] = {
            "requests": total,
            "throughput_rps": round(total / elapsed, 2),
            "latency_ms": summarize(latencies),
        }
    report["concurrency"] = concurrency

    # Query embedding and reranking are measured only when the neural extra is provisioned.
    neural = load_neural(settings, paths, want_rerank=False)
    if neural.embedder is not None:
        emb: list[float] = []
        for q in queries * max(1, iterations // 5):
            started = time.perf_counter()
            neural.embedder.encode_query(clean_query(q, settings.max_query_length))
            emb.append((time.perf_counter() - started) * 1000)
        report["query_embedding_ms"] = summarize(emb)
    else:
        report["query_embedding_ms"] = {"skipped": neural.embedder_reason}

    report["memory_bytes"] = rss_bytes()
    report["stats_note"] = "Percentiles use linear interpolation over the recorded samples."
    cold_service.close()
    return report
