from __future__ import annotations

import json
from pathlib import Path

import pytest

from owasp_hunting_mcp.constants import INDEX_SCHEMA_VERSION
from owasp_hunting_mcp.exceptions import IndexDataError, RepositoryError
from owasp_hunting_mcp.indexing import snapshot as snap
from owasp_hunting_mcp.indexing.builder import build_index, verify_index
from tests.conftest import write


def test_build_creates_verified_snapshot(settings, paths, built, snapshot_root: Path) -> None:
    assert built.action == "built"
    assert built.files_scanned >= 5
    assert built.chunks > 0
    assert set(built.backends) >= {"lexical", "ngram", "exact", "lsa"}
    loaded = snap.load_snapshot(snapshot_root, settings, verify=True)
    try:
        assert loaded.num_docs == built.chunks
        assert loaded.version == built.version
        assert loaded.repository.get("repository_version") == "1.0.0"
    finally:
        loaded.close()
    assert snap.read_current(paths.index_root)["version"] == built.version  # type: ignore[index]


def test_update_without_changes_is_up_to_date(settings, paths, built) -> None:
    report = build_index(paths, settings, incremental=True, force=False)
    assert report.action == "up_to_date"
    assert report.version == built.version


def test_incremental_update_reuses_unchanged_documents(settings, paths, repo, built) -> None:
    write(repo / "XSS" / "xss-payloads.txt", "# Changed\n<svg onload=alert(1)>\n", newline=None)
    report = build_index(paths, settings, incremental=True, force=False)
    assert report.action == "built"
    assert report.files_changed == 1
    assert report.files_unchanged == report.files_scanned - 1
    assert report.chunks_reused > 0
    assert report.version != built.version
    assert report.previous_version == built.version


def test_update_detects_added_and_removed_files(settings, paths, repo, built) -> None:
    write(repo / "Brand-New" / "README.md", "# Brand New\n\n## Description\n\nNew category.\n")
    (repo / "Café Injection" / "unicode-payloads.txt").unlink()
    report = build_index(paths, settings, incremental=True, force=False)
    assert report.files_added == 1
    assert report.files_removed == 1
    loaded = snap.load_current(paths.index_root, settings, verify=True)
    assert loaded is not None
    try:
        cats = {d.category for d in loaded.documents}
        assert "Brand-New" in cats
        assert "Café Injection" in cats  # README remains
    finally:
        loaded.close()


def test_failed_rebuild_preserves_last_valid_index(
    settings, paths, repo, built, monkeypatch
) -> None:
    from owasp_hunting_mcp.retrieval.lexical import FTS5Backend

    before = snap.read_current(paths.index_root)
    write(repo / "XSS" / "xss-payloads.txt", "# Broken\nx\n")

    def boom(*args, **kwargs):
        raise RuntimeError("simulated failure during lexical build")

    monkeypatch.setattr(FTS5Backend, "build", staticmethod(boom))
    with pytest.raises(RuntimeError):
        build_index(paths, settings, incremental=True, force=False)
    assert snap.read_current(paths.index_root) == before
    assert not list((paths.index_root / "snapshots").glob(".staging-*"))
    # The previous snapshot still verifies and serves.
    assert verify_index(paths, settings)["status"] == "valid"


def test_tampered_snapshot_file_is_rejected(settings, paths, snapshot_root: Path) -> None:
    target = snapshot_root / "exact.json"
    original = target.read_bytes()
    target.write_bytes(original + b" ")
    with pytest.raises(IndexDataError, match="integrity"):
        snap.load_snapshot(snapshot_root, settings, verify=True)
    target.write_bytes(original)
    loaded = snap.load_snapshot(snapshot_root, settings, verify=True)
    loaded.close()


def test_missing_and_unexpected_files_are_rejected(settings, snapshot_root: Path) -> None:
    original = (snapshot_root / "lsa" / "vocab.json").read_bytes()
    (snapshot_root / "lsa" / "vocab.json").unlink()
    with pytest.raises(IndexDataError, match="missing"):
        snap.load_snapshot(snapshot_root, settings, verify=True)
    (snapshot_root / "lsa" / "vocab.json").write_bytes(original)
    (snapshot_root / "lsa" / "vocab.json").write_text(original.decode() + " ", encoding="utf-8")
    with pytest.raises(IndexDataError, match="integrity"):
        snap.load_snapshot(snapshot_root, settings, verify=True)
    (snapshot_root / "lsa" / "vocab.json").write_bytes(original)
    (snapshot_root / "lsa" / "stray.bin").write_bytes(b"x")
    with pytest.raises(IndexDataError, match="not in its manifest"):
        snap.load_snapshot(snapshot_root, settings, verify=True)


def test_manifest_schema_and_parameter_mismatch(settings, snapshot_root: Path) -> None:
    manifest = json.loads((snapshot_root / "manifest.json").read_text(encoding="utf-8"))
    manifest["schema_version"] = 999
    (snapshot_root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(IndexDataError, match="schema"):
        snap.load_snapshot(snapshot_root, settings, verify=False)
    manifest["schema_version"] = INDEX_SCHEMA_VERSION
    manifest["parameters_hash"] = "0" * 64
    (snapshot_root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(IndexDataError, match="different settings"):
        snap.load_snapshot(snapshot_root, settings, verify=False)


def test_unsafe_manifest_paths_are_rejected(snapshot_root: Path) -> None:
    manifest = json.loads((snapshot_root / "manifest.json").read_text(encoding="utf-8"))
    manifest["files"]["../escape.txt"] = {"sha256": "0", "bytes": 0}
    with pytest.raises(IndexDataError, match="unsafe path"):
        snap.verify_files(snapshot_root, manifest)


def test_corrupted_lexical_database_is_detected(settings, snapshot_root: Path) -> None:
    from owasp_hunting_mcp.retrieval.lexical import FILE_NAME

    db = snapshot_root / FILE_NAME
    data = bytearray(db.read_bytes())
    for i in range(100, min(len(data), 400)):
        data[i] = 0
    db.write_bytes(bytes(data))
    # Rewrite the manifest entry so the byte checksum passes and the SQLite check is exercised.
    manifest = json.loads((snapshot_root / "manifest.json").read_text(encoding="utf-8"))
    import hashlib

    manifest["files"][FILE_NAME] = {
        "sha256": hashlib.sha256(bytes(data)).hexdigest(),
        "bytes": len(data),
    }
    (snapshot_root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(IndexDataError):
        snap.load_snapshot(snapshot_root, settings, verify=False)


def test_build_rejects_repository_without_content(settings, paths, tmp_path) -> None:  # type: ignore[no-untyped-def]
    for path in paths.repository.rglob("*"):
        if path.is_file():
            path.unlink()
    with pytest.raises(RepositoryError):
        build_index(paths, settings, incremental=False, force=True)


def test_old_versions_are_pruned(settings, paths, repo, built) -> None:
    for i in range(3):
        write(repo / "XSS" / "xss-payloads.txt", f"# Revision {i}\npayload-{i}\n")
        build_index(paths, settings, incremental=True, force=False)
    versions = [p for p in (paths.index_root / "snapshots").iterdir() if p.is_dir()]
    assert len(versions) <= settings.keep_index_versions


def test_unreadable_files_are_reported_by_name(settings, paths, repo, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import owasp_hunting_mcp.ingestion.scanner as scanner

    real_read = Path.read_bytes

    def flaky(self: Path) -> bytes:
        if self.name == "sql-payloads.txt":
            raise OSError(22, "Invalid argument")
        return real_read(self)

    monkeypatch.setattr(Path, "read_bytes", flaky)
    report = build_index(paths, settings, incremental=False, force=True)
    assert any("sql-payloads.txt" in w for w in report.warnings)
    assert report.skipped.get("unreadable") == 1
    assert scanner  # module imported for the patched path


def test_repository_metadata_is_recorded(settings, paths, built, snapshot_root: Path) -> None:
    repo_info = json.loads((snapshot_root / "repository.json").read_text(encoding="utf-8"))
    assert repo_info["license"] == "MIT License"
    assert any(entry["path"] == "XSS/README.md" for entry in repo_info["file_index"])
    categories = json.loads((snapshot_root / "categories.json").read_text(encoding="utf-8"))
    assert "SQL-Injection" in categories
    assert categories["SQL-Injection"]["attack_vectors"]
