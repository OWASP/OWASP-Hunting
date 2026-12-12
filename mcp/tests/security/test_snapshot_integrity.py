"""Snapshot integrity: every way a tampered or inconsistent index must be refused."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from owasp_hunting_mcp.exceptions import IndexDataError
from owasp_hunting_mcp.indexing import snapshot as snap


@pytest.fixture()
def copy_root(paths, built, tmp_path: Path) -> Path:  # type: ignore[no-untyped-def]
    dest = tmp_path / "integrity-copy"
    shutil.copytree(paths.index_root, dest)
    return dest


def _version_dir(root: Path) -> Path:
    pointer = snap.read_current(root)
    assert pointer is not None
    return snap.snapshot_dir(root, str(pointer["version"]))


def test_clean_copy_loads(copy_root: Path, settings) -> None:  # type: ignore[no-untyped-def]
    loaded = snap.load_current(copy_root, settings, verify=True)
    assert loaded is not None
    loaded.close()


def test_modified_file_is_refused(copy_root: Path, settings) -> None:  # type: ignore[no-untyped-def]
    target = _version_dir(copy_root) / "categories.json"
    target.write_bytes(target.read_bytes() + b" ")
    with pytest.raises(IndexDataError):
        snap.load_current(copy_root, settings, verify=True)


def test_extra_file_is_refused(copy_root: Path, settings) -> None:  # type: ignore[no-untyped-def]
    (_version_dir(copy_root) / "injected.bin").write_bytes(b"x")
    with pytest.raises(IndexDataError):
        snap.load_current(copy_root, settings, verify=True)


def test_missing_manifest_file_is_refused(copy_root: Path, settings) -> None:  # type: ignore[no-untyped-def]
    (_version_dir(copy_root) / "repository.json").unlink()
    with pytest.raises(IndexDataError):
        snap.load_current(copy_root, settings, verify=True)


def test_manifest_with_unsafe_path_is_refused(copy_root: Path, settings) -> None:  # type: ignore[no-untyped-def]
    manifest_file = _version_dir(copy_root) / snap.MANIFEST
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    manifest["files"]["../escape.json"] = {"sha256": "0" * 64, "bytes": 1}
    manifest_file.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(IndexDataError):
        snap.load_current(copy_root, settings, verify=True)


def test_schema_version_mismatch_is_refused(copy_root: Path, settings) -> None:  # type: ignore[no-untyped-def]
    manifest_file = _version_dir(copy_root) / snap.MANIFEST
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    manifest["schema_version"] = 999
    manifest_file.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(IndexDataError, match="schema"):
        snap.load_current(copy_root, settings, verify=False)


def test_malformed_current_pointer_is_refused(copy_root: Path) -> None:
    (copy_root / snap.CURRENT).write_text(json.dumps({"version": 5}), encoding="utf-8")
    with pytest.raises(IndexDataError):
        snap.read_current(copy_root)


def test_pointer_to_missing_snapshot_is_refused(copy_root: Path, settings) -> None:  # type: ignore[no-untyped-def]
    (copy_root / snap.CURRENT).write_text(json.dumps({"version": "deadbeef00"}), encoding="utf-8")
    with pytest.raises(IndexDataError, match="does not exist"):
        snap.load_current(copy_root, settings, verify=False)


@pytest.mark.parametrize("bad", ["../etc", "a/b", "", "x y"])
def test_invalid_version_identifiers_are_refused(tmp_path: Path, bad: str) -> None:
    with pytest.raises(IndexDataError):
        snap.snapshot_dir(tmp_path, bad)


def test_no_pointer_means_no_index(tmp_path: Path, settings) -> None:  # type: ignore[no-untyped-def]
    assert snap.load_current(tmp_path, settings, verify=True) is None


def test_document_count_mismatch_is_refused(copy_root: Path, settings) -> None:  # type: ignore[no-untyped-def]
    version = _version_dir(copy_root)
    docs = json.loads((version / snap.DOCUMENTS).read_text(encoding="utf-8"))
    docs = docs[:-1]
    (version / snap.DOCUMENTS).write_text(json.dumps(docs), encoding="utf-8")
    manifest_file = version / snap.MANIFEST
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    from hashlib import sha256

    data = (version / snap.DOCUMENTS).read_bytes()
    manifest["files"][snap.DOCUMENTS]["sha256"] = sha256(data).hexdigest()
    manifest["files"][snap.DOCUMENTS]["bytes"] = len(data)
    manifest_file.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(IndexDataError):
        snap.load_current(copy_root, settings, verify=True)
