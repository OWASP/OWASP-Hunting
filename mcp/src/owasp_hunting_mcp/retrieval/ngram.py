"""Character n-gram retrieval over a precomputed inverted index (CSR postings).

Score = idf-weighted fraction of the query's n-grams present in the document. Very
common grams (df above ``max_df_ratio``) are skipped at query time to bound work;
if every query gram is that common they are used anyway.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from owasp_hunting_mcp.exceptions import IndexDataError
from owasp_hunting_mcp.indexing.storage import read_array, read_json, write_array, write_json
from owasp_hunting_mcp.retrieval.base import (
    BackendHits,
    BoolArray,
    IntArray,
    PreparedQuery,
    RetrievalBackend,
    normalize_text,
    top_k,
)

MAX_QUERY_GRAMS = 512


def char_ngrams(text: str, sizes: list[int]) -> set[str]:
    norm = " ".join(normalize_text(text).split())
    grams: set[str] = set()
    for n in sizes:
        if len(norm) < n:
            if norm:
                grams.add(norm)
            continue
        grams.update(norm[i : i + n] for i in range(len(norm) - n + 1))
    return grams


class NgramBackend(RetrievalBackend):
    name = "ngram"

    def __init__(  # noqa: PLR0917 - internal constructor mirrors persisted arrays
        self,
        vocab: list[str],
        indptr: IntArray,
        indices: IntArray,
        num_docs: int,
        sizes: list[int],
        max_df_ratio: float,
    ) -> None:
        if indptr.shape[0] != len(vocab) + 1:
            raise IndexDataError("N-gram index is inconsistent (vocabulary/postings).")
        if indices.size and (int(np.min(indices)) < 0 or int(np.max(indices)) >= num_docs):
            raise IndexDataError("N-gram postings reference unknown documents.")
        self._gram_ids = {g: i for i, g in enumerate(vocab)}
        self._indptr = indptr
        self._indices = indices
        self._num_docs = num_docs
        self._sizes = sizes
        self._max_df = max(1, int(max_df_ratio * num_docs))
        df = np.diff(indptr).astype(np.float64)
        self._idf = np.log1p(num_docs / np.maximum(df, 1.0)).astype(np.float32)

    @classmethod
    def build(cls, texts: list[str], sizes: list[int], max_df_ratio: float) -> NgramBackend:
        postings: dict[str, list[int]] = {}
        for doc, text in enumerate(texts):
            for gram in char_ngrams(text, sizes):
                postings.setdefault(gram, []).append(doc)
        vocab = sorted(postings)
        lengths = np.fromiter((len(postings[g]) for g in vocab), dtype=np.int64, count=len(vocab))
        indptr = np.zeros(len(vocab) + 1, dtype=np.int64)
        np.cumsum(lengths, out=indptr[1:])
        indices = np.empty(int(indptr[-1]), dtype=np.int32)
        for i, gram in enumerate(vocab):
            indices[indptr[i] : indptr[i + 1]] = postings[gram]
        return cls(vocab, indptr, indices.astype(np.int64), len(texts), sizes, max_df_ratio)

    @classmethod
    def load(cls, directory: Path, num_docs: int, max_df_ratio: float) -> NgramBackend:
        meta = read_json(directory / "ngram" / "meta.json")
        vocab = read_json(directory / "ngram" / "vocab.json")
        if not isinstance(vocab, list) or not all(isinstance(g, str) for g in vocab):
            raise IndexDataError("N-gram vocabulary has an unexpected format.")
        indptr = read_array(directory / "ngram" / "indptr.npy", np.int64, 1)
        indices = read_array(directory / "ngram" / "indices.npy", np.int32, 1).astype(np.int64)
        return cls(vocab, indptr, indices, num_docs, list(meta["sizes"]), max_df_ratio)

    def save(self, directory: Path) -> list[str]:
        vocab = sorted(self._gram_ids, key=self._gram_ids.__getitem__)
        write_json(directory / "ngram" / "vocab.json", vocab)
        write_json(directory / "ngram" / "meta.json", {"sizes": self._sizes})
        write_array(directory / "ngram" / "indptr.npy", self._indptr)
        write_array(directory / "ngram" / "indices.npy", self._indices.astype(np.int32))
        return ["ngram/indices.npy", "ngram/indptr.npy", "ngram/meta.json", "ngram/vocab.json"]

    def search(self, query: PreparedQuery, k: int, mask: BoolArray | None) -> BackendHits:
        ids = [
            self._gram_ids[g] for g in char_ngrams(query.text, self._sizes) if g in self._gram_ids
        ]
        if not ids:
            return BackendHits.empty()
        gid = np.asarray(sorted(ids)[:MAX_QUERY_GRAMS], dtype=np.int64)
        df = self._indptr[gid + 1] - self._indptr[gid]
        informative = gid[df <= self._max_df]
        if informative.size:
            gid = informative
        starts, ends = self._indptr[gid], self._indptr[gid + 1]
        weights = self._idf[gid]
        lengths = ends - starts
        docs = np.concatenate([self._indices[s:e] for s, e in zip(starts, ends, strict=True)])
        w = np.repeat(weights, lengths)
        scores = np.bincount(docs, weights=w, minlength=self._num_docs) / float(weights.sum())
        return top_k(scores.astype(np.float32), k, mask)

    def describe(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "ngram_sizes": self._sizes,
            "vocabulary_size": len(self._gram_ids),
        }
