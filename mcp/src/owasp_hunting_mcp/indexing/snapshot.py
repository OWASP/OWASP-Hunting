"""Versioned index snapshots: layout, integrity verification, loading and activation.

Layout under the index root::

    CURRENT.json                 pointer to the active snapshot (atomically replaced)
    snapshots/<version>/         one immutable directory per built version
        manifest.json            schema, repository provenance, parameters, SHA-256 of every file
        documents.json           chunk records (text, path, line range, hashes)
        categories.json          category metadata derived from README and payload files
        repository.json          commit, branch, dirty state, fingerprint, skipped files
        lexical.sqlite           FTS5 BM25 index
        exact.json, ngram/, lsa/, neural/   other retrieval artifacts

A snapshot is loaded only if every file listed in its manifest exists with the recorded size
and SHA-256, and no unlisted file is present. Snapshots are never modified after activation.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from owasp_hunting_mcp.config import Settings
from owasp_hunting_mcp.constants import INDEX_SCHEMA_VERSION
from owasp_hunting_mcp.exceptions import IndexDataError
from owasp_hunting_mcp.indexing.storage import read_array, read_json, write_json
from owasp_hunting_mcp.ingestion.fingerprint import sha256_bytes
from owasp_hunting_mcp.ingestion.parser import Chunk
from owasp_hunting_mcp.retrieval.exact import ExactBackend
from owasp_hunting_mcp.retrieval.lexical import FILE_NAME as LEXICAL_FILE
from owasp_hunting_mcp.retrieval.lexical import FTS5Backend
from owasp_hunting_mcp.retrieval.lsa import LSABackend
from owasp_hunting_mcp.retrieval.ngram import NgramBackend

MANIFEST = "manifest.json"
CURRENT = "CURRENT.json"
SNAPSHOTS = "snapshots"
DOCUMENTS = "documents.json"
CATEGORIES = "categories.json"
REPOSITORY = "repository.json"
NEURAL_EMBEDDINGS = "neural/doc_embeddings.npy"
NEURAL_META = "neural/meta.json"
F32 = npt.NDArray[np.float32]


@dataclass
class Snapshot:
    root: Path
    manifest: dict[str, Any]
    documents: list[Chunk]
    categories: dict[str, Any]
    repository: dict[str, Any]
    lexical: FTS5Backend
    ngram: NgramBackend
    exact: ExactBackend
    lsa: LSABackend | None
    doc_embeddings: F32 | None

    @property
    def version(self) -> str:
        return str(self.manifest["version"])

    @property
    def num_docs(self) -> int:
        return len(self.documents)

    def close(self) -> None:
        self.lexical.close()


def snapshot_dir(index_root: Path, version: str) -> Path:
    if not version.isalnum():
        raise IndexDataError("Invalid snapshot version.")
    return index_root / SNAPSHOTS / version


def read_current(index_root: Path) -> dict[str, Any] | None:
    path = index_root / CURRENT
    if not path.is_file():
        return None
    data = read_json(path, max_bytes=64 * 1024)
    if not isinstance(data, dict) or not isinstance(data.get("version"), str):
        raise IndexDataError("CURRENT.json is malformed.")
    return data


def activate(index_root: Path, version: str) -> None:
    """Point CURRENT at ``version``. The previous pointer stays valid until the replace."""
    payload = {
        "version": version,
        "activated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    write_json(index_root / CURRENT, payload)


def list_file_entries(root: Path) -> dict[str, dict[str, Any]]:
    entries: dict[str, dict[str, Any]] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.name != MANIFEST:
            rel = path.relative_to(root).as_posix()
            data = path.read_bytes()
            entries[rel] = {"sha256": sha256_bytes(data), "bytes": len(data)}
    return entries


def verify_files(root: Path, manifest: dict[str, Any]) -> None:
    """Every manifest file must match, and no other file may be present."""
    expected = manifest.get("files")
    if not isinstance(expected, dict) or not expected:
        raise IndexDataError("Snapshot manifest lists no files.")
    for rel, info in expected.items():
        if not isinstance(rel, str) or rel.startswith(("/", "..")) or ".." in rel.split("/"):
            raise IndexDataError("Snapshot manifest contains an unsafe path.")
        path = root / rel
        if not path.is_file():
            raise IndexDataError(f"Snapshot file {rel} is missing.")
        data = path.read_bytes()
        if len(data) != info.get("bytes") or sha256_bytes(data) != info.get("sha256"):
            raise IndexDataError(f"Snapshot file {rel} failed its integrity check.")
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    unexpected = actual - set(expected) - {MANIFEST}
    if unexpected:
        raise IndexDataError("Snapshot contains files that are not in its manifest.")


def read_manifest(root: Path) -> dict[str, Any]:
    manifest = read_json(root / MANIFEST, max_bytes=16 * 1024 * 1024)
    if not isinstance(manifest, dict):
        raise IndexDataError("Snapshot manifest is malformed.")
    if manifest.get("schema_version") != INDEX_SCHEMA_VERSION:
        raise IndexDataError(
            "Snapshot schema version differs from this server. Run: owasp-hunting-mcp index build"
        )
    return manifest


def read_documents(root: Path) -> list[Chunk]:
    raw = read_json(root / DOCUMENTS)
    if not isinstance(raw, list):
        raise IndexDataError("documents.json has an unexpected format.")
    try:
        return [Chunk(**item) for item in raw]
    except TypeError:
        raise IndexDataError("documents.json has an unexpected record format.") from None


def load_snapshot(root: Path, settings: Settings, verify: bool = True) -> Snapshot:
    """Load and validate a snapshot. Raises IndexDataError on any inconsistency."""
    manifest = read_manifest(root)
    if verify:
        verify_files(root, manifest)
    if manifest.get("parameters_hash") != settings.index_parameters_hash():
        raise IndexDataError(
            "Index was built with different settings. Run: owasp-hunting-mcp index build"
        )
    documents = read_documents(root)
    if len(documents) != manifest.get("corpus", {}).get("chunks"):
        raise IndexDataError("Document count does not match the manifest.")
    num_docs = len(documents)
    backends = set(manifest.get("backends", []))
    lexical = FTS5Backend.open(
        root / LEXICAL_FILE, num_docs, settings.title_weight, settings.section_weight
    )
    try:
        ngram = NgramBackend.load(root, num_docs, settings.ngram_max_df_ratio)
        exact = ExactBackend.load(
            root, num_docs, case_sensitive_default=settings.exact_case_sensitive
        )
        lsa = LSABackend.load(root, num_docs) if "lsa" in backends else None
        embeddings: F32 | None = None
        if "neural" in backends:
            embeddings = read_array(root / NEURAL_EMBEDDINGS, np.float32, 2)
            if embeddings.shape[0] != num_docs:
                raise IndexDataError("Neural embeddings do not match the document store.")
        categories = read_json(root / CATEGORIES)
        repository = read_json(root / REPOSITORY)
    except IndexDataError:
        lexical.close()
        raise
    return Snapshot(
        root=root,
        manifest=manifest,
        documents=documents,
        categories=categories if isinstance(categories, dict) else {},
        repository=repository if isinstance(repository, dict) else {},
        lexical=lexical,
        ngram=ngram,
        exact=exact,
        lsa=lsa,
        doc_embeddings=embeddings,
    )


def load_current(index_root: Path, settings: Settings, verify: bool = True) -> Snapshot | None:
    pointer = read_current(index_root)
    if pointer is None:
        return None
    root = snapshot_dir(index_root, str(pointer["version"]))
    if not root.is_dir():
        raise IndexDataError("CURRENT points to a snapshot that does not exist.")
    return load_snapshot(root, settings, verify=verify)
