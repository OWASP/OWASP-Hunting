"""Deterministic index build and incremental update.

Pipeline: scan -> chunk (unchanged files reuse their previous chunks) -> metadata ->
backends (FTS5, n-gram, exact, LSA, optional neural) -> manifest -> reload and verify ->
atomic activation -> prune old snapshots. Any failure before activation leaves the previous
snapshot untouched and active.
"""

from __future__ import annotations

import logging
import os
import secrets
import time
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from owasp_hunting_mcp.config import ResolvedPaths, Settings
from owasp_hunting_mcp.constants import INDEX_SCHEMA_VERSION
from owasp_hunting_mcp.embeddings.runtime import load_neural
from owasp_hunting_mcp.exceptions import IndexDataError, RepositoryError
from owasp_hunting_mcp.indexing import snapshot as snap
from owasp_hunting_mcp.indexing.storage import read_array, write_array, write_json
from owasp_hunting_mcp.ingestion.fingerprint import (
    corpus_fingerprint,
    read_git_info,
    sha256_text,
    tracked_files_missing_on_disk,
)
from owasp_hunting_mcp.ingestion.metadata import build_metadata
from owasp_hunting_mcp.ingestion.parser import Chunk, chunk_file, count_payload_entries
from owasp_hunting_mcp.ingestion.scanner import ScanResult, scan_repository
from owasp_hunting_mcp.platform.fsutil import remove_tree_best_effort
from owasp_hunting_mcp.platform.locking import exclusive_lock
from owasp_hunting_mcp.retrieval.base import tokenize
from owasp_hunting_mcp.retrieval.exact import ExactBackend
from owasp_hunting_mcp.retrieval.lexical import FILE_NAME as LEXICAL_FILE
from owasp_hunting_mcp.retrieval.lexical import FTS5Backend
from owasp_hunting_mcp.retrieval.lsa import LSABackend
from owasp_hunting_mcp.retrieval.ngram import NgramBackend

_log = logging.getLogger(__name__)
LOCK_NAME = ".build.lock"
LICENSE_MAX_BYTES = 64 * 1024


@dataclass
class BuildReport:
    action: str  # "built" | "up_to_date"
    version: str
    previous_version: str | None
    commit: str | None
    files_scanned: int = 0
    files_unchanged: int = 0
    files_changed: int = 0
    files_added: int = 0
    files_removed: int = 0
    chunks: int = 0
    chunks_reused: int = 0
    chunks_rebuilt: int = 0
    payload_entries: int = 0
    backends: list[str] = field(default_factory=list)
    skipped: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    duration_ms: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _read_license(repo: Path) -> str | None:
    path = repo / "LICENSE"
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > LICENSE_MAX_BYTES:
            return None
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _read_version(repo: Path) -> str | None:
    """The repository's own VERSION file (a small, plain-text file at the root)."""
    path = repo / "VERSION"
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 256:
            return None
        return path.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def _version_for(fingerprint: str, params_hash: str) -> str:
    return sha256_text(f"{fingerprint}|{params_hash}|{INDEX_SCHEMA_VERSION}")[:16]


def _chunk_files(
    scan: ScanResult, previous: dict[str, list[Chunk]], prev_hashes: dict[str, str], reuse: bool
) -> tuple[list[Chunk], dict[str, int]]:
    counts = {"unchanged": 0, "changed": 0, "added": 0, "reused": 0, "rebuilt": 0}
    chunks: list[Chunk] = []
    for source in scan.files:
        old = prev_hashes.get(source.path)
        if reuse and old == source.sha256 and source.path in previous:
            counts["unchanged"] += 1
            counts["reused"] += len(previous[source.path])
            chunks.extend(previous[source.path])
            continue
        if old is None:
            counts["added"] += 1
        else:
            counts["changed"] += 1
        new = chunk_file(source)
        counts["rebuilt"] += len(new)
        chunks.extend(new)
    return chunks, counts


def _previous_state(
    index_root: Path, settings: Settings
) -> tuple[str | None, dict[str, str], dict[str, list[Chunk]], dict[str, np.ndarray]]:
    """Previous version, per-file hashes, chunks by path and per-content-hash embeddings."""
    pointer = snap.read_current(index_root)
    if pointer is None:
        return None, {}, {}, {}
    root = snap.snapshot_dir(index_root, str(pointer["version"]))
    try:
        manifest = snap.read_manifest(root)
        if manifest.get("parameters_hash") != settings.index_parameters_hash():
            return str(pointer["version"]), {}, {}, {}
        snap.verify_files(root, manifest)
        documents = snap.read_documents(root)
    except IndexDataError:
        _log.warning("Previous snapshot is unusable; rebuilding from scratch.")
        return None, {}, {}, {}
    by_path: dict[str, list[Chunk]] = defaultdict(list)
    for chunk in documents:
        by_path[chunk.path].append(chunk)
    hashes = {path: str(info.get("sha256")) for path, info in manifest.get("sources", {}).items()}
    embeddings: dict[str, np.ndarray] = {}
    if "neural" in manifest.get("backends", []):
        matrix = read_array(root / snap.NEURAL_EMBEDDINGS, np.float32, 2)
        for chunk, row in zip(documents, matrix, strict=True):
            embeddings[chunk.content_hash] = row
    return str(pointer["version"]), hashes, dict(by_path), embeddings


def build_index(
    paths: ResolvedPaths,
    settings: Settings,
    *,
    incremental: bool = True,
    force: bool = False,
) -> BuildReport:
    """Build or update the active index. ``force`` ignores previous chunks and versions."""
    started = time.perf_counter()
    index_root = paths.index_root
    index_root.mkdir(parents=True, exist_ok=True)
    with exclusive_lock(index_root / LOCK_NAME):
        return _build_locked(paths, settings, incremental=incremental, force=force, started=started)


def _build_locked(
    paths: ResolvedPaths, settings: Settings, *, incremental: bool, force: bool, started: float
) -> BuildReport:
    index_root = paths.index_root
    repo = paths.repository
    scan = scan_repository(repo, settings.max_file_bytes)
    if not scan.files:
        raise RepositoryError("No documentation or payload files were found in the repository.")
    git = read_git_info(repo)
    fingerprint = corpus_fingerprint((f.path, f.sha256) for f in scan.files)
    params_hash = settings.index_parameters_hash()
    version = _version_for(fingerprint, params_hash)
    previous_version, prev_hashes, prev_chunks, prev_embeddings = (
        _previous_state(index_root, settings) if (incremental and not force) else (None, {}, {}, {})
    )
    current = snap.read_current(index_root)
    current_version = str(current["version"]) if current else None
    if (
        current_version == version
        and not force
        and (index_root / snap.SNAPSHOTS / version).is_dir()
    ):
        return BuildReport(
            action="up_to_date",
            version=version,
            previous_version=previous_version,
            commit=git.commit,
            files_scanned=len(scan.files),
            files_unchanged=len(scan.files),
            skipped=dict(scan.skipped),
            duration_ms=round((time.perf_counter() - started) * 1000, 1),
        )

    chunks, counts = _chunk_files(scan, prev_chunks, prev_hashes, reuse=incremental and not force)
    if not chunks:
        raise RepositoryError("The repository produced no indexable chunks.")
    removed = sorted(set(prev_hashes) - {f.path for f in scan.files})
    warnings = []
    if scan.case_collisions:
        warnings.append(f"{len(scan.case_collisions)} path(s) differ only by letter case")
    missing = tracked_files_missing_on_disk(paths.repository)
    if missing:
        warnings.append(
            f"{len(missing)} tracked file(s) are missing from the working tree and were NOT "
            "indexed (antivirus quarantine or deletion?): " + ", ".join(missing[:10])
        )
    if scan.unreadable:
        warnings.append(
            f"{len(scan.unreadable)} file(s) could not be read and were NOT indexed: "
            + ", ".join(scan.unreadable[:10])
        )

    staging = (
        index_root / snap.SNAPSHOTS / f".staging-{version}-{os.getpid()}-{secrets.token_hex(4)}"
    )
    try:
        staging.mkdir(parents=True, exist_ok=False)
        write_json(staging / snap.DOCUMENTS, [asdict(c) for c in chunks])
        backends = _write_backends(staging, chunks, settings, paths, prev_embeddings, warnings)
        _write_metadata(staging, scan, chunks, git, repo, version, fingerprint)
        files = snap.list_file_entries(staging)
        sources = {f.path: {"sha256": f.sha256, "bytes": f.size} for f in scan.files}
        manifest: dict[str, Any] = {
            "schema_version": INDEX_SCHEMA_VERSION,
            "version": version,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "parameters_hash": params_hash,
            "parameters": settings.index_parameters(),
            "repository": {
                "name": "OWASP/OWASP-Hunting",
                "commit": git.commit,
                "branch": git.branch,
                "dirty": git.dirty,
                "git_source": git.source,
            },
            "corpus": {
                "files": len(scan.files),
                "chunks": len(chunks),
                "payload_entries": sum(
                    count_payload_entries(f.text) for f in scan.files if f.kind == "payload"
                ),
                "fingerprint": fingerprint,
            },
            "backends": backends,
            "sources": sources,
            "files": files,
        }
        write_json(staging / snap.MANIFEST, manifest)
        # Validate exactly what will be served: full reload with checksum verification.
        loaded = snap.load_snapshot(staging, settings, verify=True)
        loaded.close()
        target = snap.snapshot_dir(index_root, version)
        if target.exists():
            remove_tree_best_effort(staging)
        else:
            staging.rename(target)
    except BaseException:
        remove_tree_best_effort(staging)
        raise
    snap.activate(index_root, version)
    _prune(index_root, version, settings.keep_index_versions)
    chunks_rebuilt = counts["rebuilt"]
    return BuildReport(
        action="built",
        version=version,
        previous_version=previous_version,
        commit=git.commit,
        files_scanned=len(scan.files),
        files_unchanged=counts["unchanged"],
        files_changed=counts["changed"],
        files_added=counts["added"],
        files_removed=len(removed),
        chunks=len(chunks),
        chunks_reused=counts["reused"],
        chunks_rebuilt=chunks_rebuilt,
        payload_entries=manifest["corpus"]["payload_entries"],
        backends=backends,
        skipped=dict(scan.skipped),
        warnings=warnings,
        duration_ms=round((time.perf_counter() - started) * 1000, 1),
    )


def _write_backends(  # noqa: PLR0917
    staging: Path,
    chunks: list[Chunk],
    settings: Settings,
    paths: ResolvedPaths,
    prev_embeddings: dict[str, np.ndarray],
    warnings: list[str],
) -> list[str]:
    backends = ["lexical", "ngram", "exact"]
    FTS5Backend.build(
        staging / LEXICAL_FILE,
        [(i, c.title, c.section, c.text) for i, c in enumerate(chunks)],
    )
    texts = [f"{c.title}\n{c.section}\n{c.text}" for c in chunks]
    NgramBackend.build(texts, settings.ngram_sizes, settings.ngram_max_df_ratio).save(staging)
    ExactBackend.build(
        [(c.doc_id, c.path, c.category, c.kind, c.line_start, c.text) for c in chunks],
        case_sensitive_default=settings.exact_case_sensitive,
    ).save(staging)
    corpus_tokens = [tokenize(f"{c.title} {c.title} {c.section} {c.text}") for c in chunks]
    lsa = LSABackend.build(corpus_tokens, settings.lsa_dimensions, settings.lsa_seed)
    if lsa is None:
        warnings.append(
            "LSA backend unavailable for this corpus size; semantic mode uses neural only"
        )
    else:
        lsa.save(staging)
        backends.append("lsa")
    if settings.neural_enabled:
        runtime = load_neural(settings, paths)
        if runtime.embedder is None:
            warnings.append(f"neural embeddings skipped: {runtime.embedder_reason}")
        else:
            matrix = _embed_chunks(runtime.embedder, chunks, prev_embeddings)
            write_array(staging / snap.NEURAL_EMBEDDINGS, matrix)
            write_json(
                staging / snap.NEURAL_META,
                {
                    "model": runtime.embedder.name,
                    "dimensions": int(matrix.shape[1]),
                    "documents": int(matrix.shape[0]),
                },
            )
            backends.append("neural")
    return backends


def _embed_chunks(embedder: Any, chunks: list[Chunk], reuse: dict[str, np.ndarray]) -> np.ndarray:
    """Embed chunks, reusing vectors of unchanged content (same content hash)."""
    missing = [i for i, c in enumerate(chunks) if c.content_hash not in reuse]
    dim: int | None = None
    fresh: dict[int, np.ndarray] = {}
    if missing:
        vectors = embedder.encode(
            [f"{chunks[i].title}\n{chunks[i].section}\n{chunks[i].text}" for i in missing]
        )
        dim = int(vectors.shape[1])
        fresh = {i: vectors[n] for n, i in enumerate(missing)}
    if dim is None:
        dim = int(next(iter(reuse.values())).shape[0])
    out = np.zeros((len(chunks), dim), dtype=np.float32)
    for i, chunk in enumerate(chunks):
        out[i] = fresh[i] if i in fresh else reuse[chunk.content_hash]
    return out


def _write_metadata(  # noqa: PLR0917
    staging: Path,
    scan: ScanResult,
    chunks: list[Chunk],
    git: Any,
    repo: Path,
    version: str,
    fingerprint: str,
) -> None:
    meta = build_metadata(scan.files, _read_license(repo))
    repo_version = _read_version(repo)
    categories = {name: asdict(info) for name, info in meta.categories.items()}
    write_json(staging / snap.CATEGORIES, categories)
    write_json(
        staging / snap.REPOSITORY,
        {
            "version": version,
            "repository_version": repo_version,
            "commit": git.commit,
            "branch": git.branch,
            "dirty": git.dirty,
            "git_source": git.source,
            "fingerprint": fingerprint,
            "license": meta.license_name,
            "files": len(scan.files),
            "chunks": len(chunks),
            "changelog": [asdict(entry) for entry in meta.changelog[:20]],
            "skipped": dict(scan.skipped),
            "case_collisions": [list(pair) for pair in scan.case_collisions[:50]],
            "file_index": [
                {"path": f.path, "category": f.category, "kind": f.kind, "sha256": f.sha256}
                for f in scan.files
            ],
        },
    )


def _prune(index_root: Path, active: str, keep: int) -> None:
    base = index_root / snap.SNAPSHOTS
    versions = [p for p in base.iterdir() if p.is_dir() and not p.name.startswith(".")]
    versions.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    kept = {active}
    for path in versions:
        if path.name in kept:
            continue
        if len(kept) < keep:
            kept.add(path.name)
            continue
        remove_tree_best_effort(path)
    for stale in base.glob(".staging-*"):
        remove_tree_best_effort(stale)


def verify_index(paths: ResolvedPaths, settings: Settings) -> dict[str, Any]:
    """Full integrity check of the active snapshot (checksums and backend consistency)."""
    current = snap.read_current(paths.index_root)
    if current is None:
        raise IndexDataError("No index is active. Run: owasp-hunting-mcp index build")
    loaded = snap.load_current(paths.index_root, settings, verify=True)
    if loaded is None:  # pragma: no cover - guarded by read_current above
        raise IndexDataError("No index is active.")
    try:
        return {
            "version": loaded.version,
            "documents": loaded.num_docs,
            "backends": loaded.manifest["backends"],
            "status": "valid",
        }
    finally:
        loaded.close()
