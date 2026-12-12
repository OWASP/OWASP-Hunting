"""Checks against the real OWASP Hunting checkout. Skipped when the checkout is not present."""

from __future__ import annotations

import pytest

from owasp_hunting_mcp.indexing.builder import build_index, verify_index
from owasp_hunting_mcp.ingestion.parser import count_payload_entries
from owasp_hunting_mcp.ingestion.scanner import scan_repository
from owasp_hunting_mcp.services import HuntingService

pytestmark = pytest.mark.repo


def test_real_repository_index_builds_and_verifies(real_settings) -> None:  # type: ignore[no-untyped-def]
    from owasp_hunting_mcp.config import resolve_paths

    paths = resolve_paths(real_settings)
    report = build_index(paths, real_settings, incremental=False, force=True)
    assert report.chunks > 1000
    assert report.files_scanned > 100
    assert verify_index(paths, real_settings)["status"] == "valid"


def test_real_payload_entry_count_matches_duplicate_rule(real_settings) -> None:  # type: ignore[no-untyped-def]
    """The index's payload count must equal the project's own counting rule."""
    from owasp_hunting_mcp.config import resolve_paths
    from owasp_hunting_mcp.indexing import snapshot as snap

    paths = resolve_paths(real_settings)
    build_index(paths, real_settings, incremental=False, force=True)
    loaded = snap.load_current(paths.index_root, real_settings, verify=True)
    assert loaded is not None
    try:
        scanned = scan_repository(paths.repository, real_settings.max_file_bytes)
        expected = sum(count_payload_entries(f.text) for f in scanned.files if f.kind == "payload")
        assert loaded.manifest["corpus"]["payload_entries"] == expected
    finally:
        loaded.close()


def test_real_repository_queries_return_relevant_sources(real_settings) -> None:  # type: ignore[no-untyped-def]
    from owasp_hunting_mcp.config import resolve_paths

    paths = resolve_paths(real_settings)
    build_index(paths, real_settings, incremental=False, force=True)
    svc = HuntingService(real_settings, paths)
    try:
        assert svc.open()
        data, *_ = svc.search(
            "blind time based sql injection",
            mode="hybrid",
            category=None,
            kind=None,
            limit=5,
            offset=0,
        )
        assert any(r.category == "SQL-Injection" for r in data.results)
        cats = svc.list_categories(limit=200)
        assert cats.total >= 60
        cwe = svc.get_cwe_mapping("CRLF-Injection")
        assert any(i.identifier == "CWE-93" for i in cwe.items)
    finally:
        svc.close()
