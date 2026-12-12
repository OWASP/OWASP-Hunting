"""Latent Semantic Analysis: TF-IDF + Truncated SVD, cosine similarity.

LSA captures term co-occurrence (e.g. "cookie" near "session"), which helps paraphrased
queries. It does not provide the contextual understanding of neural embeddings.

Persistence stores plain arrays (vocabulary, idf, SVD components, document vectors), and
query transformation is reimplemented with NumPy, so no scikit-learn object is pickled.
"""

from __future__ import annotations

import math
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from owasp_hunting_mcp.exceptions import IndexDataError
from owasp_hunting_mcp.indexing.storage import read_array, read_json, write_array, write_json
from owasp_hunting_mcp.retrieval.base import (
    BackendHits,
    BoolArray,
    PreparedQuery,
    RetrievalBackend,
    top_k,
)

F32 = npt.NDArray[np.float32]


class LSABackend(RetrievalBackend):
    name = "lsa"

    def __init__(self, vocab: list[str], idf: F32, components: F32, doc_vectors: F32) -> None:
        dims = components.shape[0]
        if components.shape != (dims, len(vocab)) or idf.shape != (len(vocab),):
            raise IndexDataError("LSA index is inconsistent (vocabulary/components).")
        if doc_vectors.ndim != 2 or doc_vectors.shape[1] != dims:
            raise IndexDataError("LSA document vectors do not match the SVD dimensions.")
        self._term_ids = {t: i for i, t in enumerate(vocab)}
        self._idf = idf
        self._components = components
        self._doc_vectors = doc_vectors

    @property
    def dimensions(self) -> int:
        return int(self._components.shape[0])

    @classmethod
    def build(cls, corpus_tokens: list[list[str]], dimensions: int, seed: int) -> LSABackend | None:
        """Return None when the corpus is too small for a meaningful decomposition."""
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer

        if len(corpus_tokens) < 3 or not any(corpus_tokens):
            return None
        vectorizer = TfidfVectorizer(
            analyzer=lambda toks: toks,  # documents are pre-tokenized
            sublinear_tf=True,
            norm="l2",
            smooth_idf=True,
            min_df=1,
            max_df=0.95,
            dtype=np.float32,
        )
        try:
            matrix = vectorizer.fit_transform(corpus_tokens)
        except ValueError:  # empty vocabulary after max_df pruning
            return None
        rank_limit = min(matrix.shape) - 1
        dims = min(dimensions, rank_limit)
        if dims < 2:
            return None
        svd = TruncatedSVD(n_components=dims, algorithm="randomized", n_iter=7, random_state=seed)
        doc_vectors = svd.fit_transform(matrix).astype(np.float32)
        doc_vectors = _l2_rows(doc_vectors)
        vocab = [""] * len(vectorizer.vocabulary_)
        for term, idx in vectorizer.vocabulary_.items():
            vocab[idx] = term
        return cls(
            vocab,
            vectorizer.idf_.astype(np.float32),
            svd.components_.astype(np.float32),
            doc_vectors,
        )

    @classmethod
    def load(cls, directory: Path, num_docs: int) -> LSABackend:
        vocab = read_json(directory / "lsa" / "vocab.json")
        if not isinstance(vocab, list):
            raise IndexDataError("LSA vocabulary has an unexpected format.")
        backend = cls(
            vocab,
            read_array(directory / "lsa" / "idf.npy", np.float32, 1),
            read_array(directory / "lsa" / "components.npy", np.float32, 2),
            read_array(directory / "lsa" / "doc_vectors.npy", np.float32, 2),
        )
        if backend._doc_vectors.shape[0] != num_docs:
            raise IndexDataError("LSA document vectors do not match the document store.")
        return backend

    def save(self, directory: Path) -> list[str]:
        vocab = sorted(self._term_ids, key=self._term_ids.__getitem__)
        write_json(directory / "lsa" / "vocab.json", vocab)
        write_array(directory / "lsa" / "idf.npy", self._idf)
        write_array(directory / "lsa" / "components.npy", self._components)
        write_array(directory / "lsa" / "doc_vectors.npy", self._doc_vectors)
        return ["lsa/components.npy", "lsa/doc_vectors.npy", "lsa/idf.npy", "lsa/vocab.json"]

    def embed_query(self, tokens: tuple[str, ...] | list[str]) -> F32 | None:
        """Same transform as TfidfVectorizer(sublinear_tf, l2) followed by the SVD projection."""
        counts = Counter(t for t in tokens if t in self._term_ids)
        if not counts:
            return None
        ids = np.fromiter((self._term_ids[t] for t in counts), dtype=np.int64, count=len(counts))
        tf = np.fromiter((1.0 + math.log(c) for c in counts.values()), dtype=np.float32)
        weights = tf * self._idf[ids]
        weights /= np.linalg.norm(weights) or 1.0
        vector = self._components[:, ids] @ weights
        norm = float(np.linalg.norm(vector))
        return None if norm == 0.0 else (vector / norm).astype(np.float32)

    def search(self, query: PreparedQuery, k: int, mask: BoolArray | None) -> BackendHits:
        vector = self.embed_query(query.tokens)
        if vector is None:
            return BackendHits.empty()
        scores = self._doc_vectors @ vector
        return top_k(scores, k, mask)

    def describe(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "dimensions": self.dimensions,
            "vocabulary_size": len(self._term_ids),
        }


def _l2_rows(matrix: F32) -> F32:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    normalised: F32 = (matrix / norms).astype(np.float32)
    return normalised
