"""Reranking runs only for semantic-stage modes, never for lexical answers."""

from __future__ import annotations

import numpy as np

from owasp_hunting_mcp.config import Settings
from owasp_hunting_mcp.embeddings.runtime import NeuralRuntime
from owasp_hunting_mcp.indexing import snapshot as snap
from owasp_hunting_mcp.search.engine import SearchEngine


class _CountingReranker:
    name = "fake-reranker"

    def __init__(self) -> None:
        self.calls = 0

    def score(self, query, passages, budget_s):  # type: ignore[no-untyped-def]
        self.calls += 1
        return np.zeros(len(passages), dtype=np.float32)


def _engine(paths, built, settings: Settings):  # type: ignore[no-untyped-def]
    loaded = snap.load_current(paths.index_root, settings, verify=False)
    assert loaded is not None
    reranker = _CountingReranker()
    runtime = NeuralRuntime(None, "no embedder in this test", reranker, None)
    return SearchEngine(loaded, settings, runtime), reranker


def test_lexical_mode_never_invokes_reranker(paths, built, settings) -> None:  # type: ignore[no-untyped-def]
    s = settings.model_copy(update={"rerank_enabled": True})
    engine, reranker = _engine(paths, built, s)
    engine.search("cross site scripting", mode="lexical", limit=5)
    assert reranker.calls == 0


def test_hybrid_mode_invokes_reranker_when_enabled(paths, built, settings) -> None:  # type: ignore[no-untyped-def]
    s = settings.model_copy(update={"rerank_enabled": True})
    engine, reranker = _engine(paths, built, s)
    engine.search("cross site scripting", mode="hybrid", limit=5)
    assert reranker.calls == 1
