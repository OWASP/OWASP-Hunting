"""BM25 lexical retrieval backed by BM25S (precomputed sparse score matrix)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import bm25s
import numpy as np

from owasp_hunting_mcp.exceptions import IndexDataError
from owasp_hunting_mcp.retrieval.base import (
    BackendHits,
    BoolArray,
    PreparedQuery,
    RetrievalBackend,
    top_k,
)

SUBDIR = "bm25"
_log = logging.getLogger(__name__)


class BM25Backend(RetrievalBackend):
    name = "bm25"

    def __init__(self, retriever: Any, num_docs: int) -> None:
        self._retriever = retriever
        self._num_docs = num_docs
        self._vocab: dict[str, int] = retriever.vocab_dict

    @classmethod
    def build(cls, corpus_tokens: list[list[str]], k1: float, b: float, method: str) -> BM25Backend:
        retriever = bm25s.BM25(k1=k1, b=b, method=method)
        # bm25s requires at least one token per document; use a sentinel for empty ones.
        tokens = [toks if toks else ["\x00empty"] for toks in corpus_tokens]
        retriever.index(tokens, show_progress=False)
        return cls(retriever, len(tokens))

    @classmethod
    def load(cls, directory: Path, num_docs: int) -> BM25Backend:
        try:
            retriever = bm25s.BM25.load(
                str(directory / SUBDIR), load_corpus=False, mmap=False, allow_pickle=False
            )
        except (OSError, ValueError, KeyError) as exc:
            raise IndexDataError(f"BM25 index could not be loaded: {type(exc).__name__}") from None
        loaded_docs = int(retriever.scores["num_docs"])
        if loaded_docs != num_docs:
            raise IndexDataError("BM25 index does not match the document store.")
        return cls(retriever, num_docs)

    def save(self, directory: Path) -> list[str]:
        target = directory / SUBDIR
        self._retriever.save(str(target), allow_pickle=False)
        return sorted(p.relative_to(directory).as_posix() for p in target.rglob("*") if p.is_file())

    def search(self, query: PreparedQuery, k: int, mask: BoolArray | None) -> BackendHits:
        ids = [self._vocab[t] for t in query.tokens if t in self._vocab]
        if not ids:
            return BackendHits.empty()
        scores = self._retriever.get_scores_from_ids(ids)
        return top_k(np.asarray(scores, dtype=np.float32), k, mask)

    def describe(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "vocabulary_size": len(self._vocab),
            "k1": float(self._retriever.k1),
            "b": float(self._retriever.b),
            "method": str(self._retriever.method),
        }
