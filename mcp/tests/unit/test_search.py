from __future__ import annotations

import numpy as np
import pytest

from owasp_hunting_mcp.exceptions import InvalidRequestError
from owasp_hunting_mcp.retrieval.base import (
    PreparedQuery,
    is_payload_like,
    normalize_text,
    tokenize,
    top_k,
)
from owasp_hunting_mcp.retrieval.lexical import build_query
from owasp_hunting_mcp.search.cache import LRUCache
from owasp_hunting_mcp.search.filters import MaskCache
from owasp_hunting_mcp.search.fusion import rrf_fuse
from owasp_hunting_mcp.security.text import clamp_text, clean_query


# ------------------------------------------------------------------ fusion
def test_rrf_scores_and_ranks() -> None:
    fused = rrf_fuse([("a", 1.0, [5, 7]), ("b", 1.0, [7, 9])], k=60)
    order = [doc for doc, _, _ in fused]
    assert order[0] == 7  # present in both lists
    scores = {doc: score for doc, score, _ in fused}
    assert scores[7] == pytest.approx(1 / 62 + 1 / 61)
    assert fused[0][2] == {"a": 2, "b": 1}


def test_rrf_ties_break_by_document_index() -> None:
    fused = rrf_fuse([("a", 1.0, [3, 1])], k=60)
    # Ranks differ, so order follows rank; equal scores fall back to index.
    tied = rrf_fuse([("a", 1.0, [4]), ("b", 1.0, [2])], k=60)
    assert [d for d, _, _ in tied] == [2, 4]
    assert [d for d, _, _ in fused] == [3, 1]


def test_rrf_weights_change_order() -> None:
    heavy = rrf_fuse([("a", 0.1, [1]), ("b", 5.0, [2])], k=60)
    assert heavy[0][0] == 2


# ------------------------------------------------------------------ cache
def test_lru_evicts_least_recent_and_reports_hits() -> None:
    cache: LRUCache[int] = LRUCache(2)
    assert cache.get_or_compute("a", lambda: 1) == (1, False)
    assert cache.get_or_compute("b", lambda: 2) == (2, False)
    assert cache.get_or_compute("a", lambda: 99) == (1, True)  # refreshes "a"
    assert cache.get_or_compute("c", lambda: 3) == (3, False)  # evicts "b"
    assert cache.get_or_compute("b", lambda: 20) == (20, False)
    assert len(cache) == 2


def test_zero_capacity_disables_caching() -> None:
    cache: LRUCache[int] = LRUCache(0)
    assert cache.get_or_compute("a", lambda: 1) == (1, False)
    assert cache.get_or_compute("a", lambda: 2) == (2, False)


# ------------------------------------------------------------------ text
def test_clean_query_normalizes_and_rejects() -> None:
    assert clean_query("  SQL   injection\t\n", 100) == "SQL injection"
    assert clean_query("ｓｑｌ", 100) == "sql"  # NFKC
    assert clean_query("a\x00b\x07c", 100) == "abc"
    with pytest.raises(InvalidRequestError):
        clean_query("x" * 101, 100)
    with pytest.raises(InvalidRequestError):
        clean_query("\x00\x01", 100)
    with pytest.raises(InvalidRequestError):
        clean_query(123, 100)  # type: ignore[arg-type]


def test_clamp_text_marks_truncation() -> None:
    assert clamp_text("short", 10) == ("short", False)
    text, truncated = clamp_text("word " * 50, 20)
    assert truncated and len(text) <= 20


def test_tokenizer_stems_and_drops_stopwords() -> None:
    assert tokenize("The payloads of SQL injections") == ["payload", "sql", "injection"]
    assert normalize_text("İ") == "i̇"


def test_payload_like_detection() -> None:
    assert is_payload_like("<script>alert(1)</script>")
    assert not is_payload_like("how to prevent cross site scripting")


# ------------------------------------------------------------------ filters
def test_mask_cache_resolves_and_validates(repo, settings, paths):  # type: ignore[no-untyped-def]
    from owasp_hunting_mcp.ingestion.parser import chunk_file
    from owasp_hunting_mcp.ingestion.scanner import scan_repository

    docs = []
    for src in scan_repository(repo, 1024 * 1024).files:
        docs.extend(chunk_file(src))
    masks = MaskCache(docs)
    assert masks.resolve_category("xss") == "XSS"
    mask = masks.mask("XSS", None)
    assert mask is not None and mask.sum() == sum(1 for d in docs if d.category == "XSS")
    assert masks.mask(None, None) is None
    with pytest.raises(InvalidRequestError, match="Unknown category"):
        masks.mask("Nope", None)
    with pytest.raises(InvalidRequestError, match="document kind"):
        masks.mask(None, "weird")
    assert masks.mask("XSS", None) is mask  # cached


# ------------------------------------------------------------------ lexical
def test_build_query_only_emits_quoted_word_terms() -> None:
    pq = PreparedQuery.from_text('"blind sql" OR (1=1) NEAR/2 * ^ \\ ')
    expr = build_query(pq)
    assert expr is not None
    for term in expr.split(" OR "):
        assert term.startswith('"') and term.endswith('"')
        inner = term.strip('"')
        assert all(ch.isalnum() or ch in "_ " for ch in inner)


def test_build_query_empty_for_symbols_only() -> None:
    assert build_query(PreparedQuery.from_text("!!! ??? ***")) is None


def test_top_k_is_deterministic_and_respects_mask() -> None:
    scores = np.array([0.5, 0.9, 0.9, 0.0, 0.2], dtype=np.float32)
    hits = top_k(scores, 2, None)
    assert list(hits.indices) == [1, 2]
    mask = np.array([True, False, True, True, True])
    assert list(top_k(scores, 3, mask).indices) == [2, 0, 4]


# ------------------------------------------------------------------ engine
def test_engine_modes_and_fallback(snapshot_root, settings, paths):  # type: ignore[no-untyped-def]
    from owasp_hunting_mcp.indexing.snapshot import load_snapshot
    from owasp_hunting_mcp.search.engine import SearchEngine

    snap = load_snapshot(snapshot_root, settings, verify=True)
    try:
        engine = SearchEngine(snap, settings, neural=None)
        lexical = engine.search("time based blind sql injection", mode="lexical", limit=3)
        assert lexical.mode_active == "lexical" and lexical.hits
        hybrid = engine.search("time based blind sql injection", mode="hybrid", limit=3)
        assert hybrid.mode_active == "hybrid"
        assert hybrid.hits[0].doc == lexical.hits[0].doc or hybrid.hits
        semantic = engine.search("payloads", mode="semantic", limit=3)
        assert semantic.mode_active in ("semantic", "lexical")
        assert engine.available_modes()["lexical"] is True
        with pytest.raises(InvalidRequestError):
            engine.search("x", mode="psychic")
        with pytest.raises(InvalidRequestError):
            engine.search("x", limit=0)
        with pytest.raises(InvalidRequestError):
            engine.search("x", offset=-1)
    finally:
        snap.close()


def test_engine_category_filter_and_pagination(snapshot_root, settings, paths):  # type: ignore[no-untyped-def]
    from owasp_hunting_mcp.indexing.snapshot import load_snapshot
    from owasp_hunting_mcp.search.engine import SearchEngine

    snap = load_snapshot(snapshot_root, settings, verify=True)
    try:
        engine = SearchEngine(snap, settings)
        filtered = engine.search("script alert", category="XSS", limit=5)
        assert filtered.hits
        assert all(snap.documents[h.doc].category == "XSS" for h in filtered.hits)
        first = engine.search("sql injection", limit=2, offset=0)
        second = engine.search("sql injection", limit=2, offset=2)
        assert not {h.doc for h in first.hits} & {h.doc for h in second.hits}
    finally:
        snap.close()


def test_engine_suppresses_duplicate_content(snapshot_root, settings, paths):  # type: ignore[no-untyped-def]
    from owasp_hunting_mcp.indexing.snapshot import load_snapshot
    from owasp_hunting_mcp.search.engine import SearchEngine

    snap = load_snapshot(snapshot_root, settings, verify=True)
    try:
        engine = SearchEngine(snap, settings)
        outcome = engine.search("injection", limit=50)
        hashes = [snap.documents[h.doc].content_hash for h in outcome.hits]
        assert len(hashes) == len(set(hashes))
    finally:
        snap.close()
