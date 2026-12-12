"""Hybrid retrieval engine: lexical, semantic and hybrid modes with explicit fallback.

Rankers
* lexical: FTS5 BM25 (title and section weighted), character n-grams, exact line/identifier
  lookup, and title coverage (share of query tokens found in the document title).
* semantic: LSA (TF-IDF + truncated SVD) and, only when the neural extra is installed, model
  embeddings plus cosine similarity. LSA is distributional, not a neural model.
* hybrid: every ranker above fused with Reciprocal Rank Fusion.

If a requested mode has no usable ranker, the engine answers in the nearest available mode
(semantic falls back to lexical) and reports the mode that was actually used.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from owasp_hunting_mcp.config import Settings
from owasp_hunting_mcp.embeddings.runtime import NeuralRuntime
from owasp_hunting_mcp.exceptions import InvalidRequestError
from owasp_hunting_mcp.indexing.snapshot import Snapshot
from owasp_hunting_mcp.retrieval.base import (
    BackendHits,
    BoolArray,
    PreparedQuery,
    tokenize,
    top_k,
)
from owasp_hunting_mcp.search.filters import MaskCache
from owasp_hunting_mcp.search.fusion import rrf_fuse
from owasp_hunting_mcp.security.text import clean_query

MODES = ("lexical", "semantic", "hybrid")
LEXICAL_RANKERS = ("fts5", "ngram", "exact", "title")
SEMANTIC_RANKERS = ("lsa", "neural")
PRECISE_SIGNALS = ("fts5", "exact", "title", "lsa", "neural")
RANKER_WEIGHTS = {"fts5": 1.0, "ngram": 0.6, "exact": 1.5, "title": 1.0, "lsa": 1.0, "neural": 1.2}
MAX_OFFSET = 1000


@dataclass
class Hit:
    doc: int
    score: float
    rankers: dict[str, int]
    matched_lines: list[int] = field(default_factory=list)


@dataclass
class SearchOutcome:
    query: str
    mode_requested: str
    mode_active: str
    hits: list[Hit]
    total: int
    warnings: list[str]
    rankers_used: list[str]
    timings_ms: dict[str, float]


def _title_tokens(snapshot: Snapshot) -> list[frozenset[str]]:
    return [frozenset(tokenize(d.title)) for d in snapshot.documents]


class SearchEngine:
    def __init__(
        self,
        snapshot: Snapshot,
        settings: Settings,
        neural: NeuralRuntime | None = None,
    ) -> None:
        self.snapshot = snapshot
        self.settings = settings
        self.neural = neural
        self.masks = MaskCache(snapshot.documents)
        self._title_tokens = _title_tokens(snapshot)
        self._neural_ready = bool(
            neural and neural.embedder is not None and snapshot.doc_embeddings is not None
        )
        self._neural_reason = (
            None
            if self._neural_ready
            else (
                neural.embedder_reason
                if neural and neural.embedder_reason
                else "no neural embeddings in index"
            )
        )

    def available_modes(self) -> dict[str, bool]:
        semantic = self.snapshot.lsa is not None or self._neural_ready
        return {"lexical": True, "semantic": semantic, "hybrid": True}

    def _admit(
        self,
        fused: list[tuple[int, float, dict[str, int]]],
    ) -> list[tuple[int, float, dict[str, int]]]:
        """Keep only candidates that a precise signal found.

        Character-trigram overlap is not evidence of relevance: gibberish shares trigrams with
        many documents, and trigram scores do not separate typos from noise on this corpus. So
        n-gram candidates are never admitted on their own; they can still add weight to
        candidates that a precise signal already found.
        """
        return [
            (doc, score, contribs)
            for doc, score, contribs in fused
            if any(k in contribs for k in PRECISE_SIGNALS)
        ]

    def _ranker_rankings(
        self,
        pq: PreparedQuery,
        mask: BoolArray | None,
        pool: int,
        names: tuple[str, ...],
        warnings: list[str],
    ) -> tuple[list[tuple[str, float, Any]], dict[str, BackendHits]]:
        snap = self.snapshot
        outputs: dict[str, BackendHits] = {}
        if "fts5" in names:
            outputs["fts5"] = snap.lexical.search(pq, pool, mask)
        if "ngram" in names:
            outputs["ngram"] = snap.ngram.search(pq, pool, mask)
        if "exact" in names:
            outputs["exact"] = snap.exact.search(pq, pool, mask)
        if "title" in names:
            outputs["title"] = self._title(pq, pool, mask)
        if "lsa" in names and snap.lsa is not None:
            outputs["lsa"] = snap.lsa.search(pq, pool, mask)
        if (
            "neural" in names
            and self._neural_ready
            and self.neural
            and self.neural.embedder is not None
        ):
            outputs["neural"] = self._neural(pq.text, pool, mask)
        elif "neural" in names and self.settings.neural_enabled:
            warnings.append(f"neural ranker unavailable: {self._neural_reason}")
        rankings = [
            (name, RANKER_WEIGHTS[name], hits.indices)
            for name, hits in outputs.items()
            if len(hits)
        ]
        return rankings, outputs

    def _title(self, pq: PreparedQuery, pool: int, mask: BoolArray | None) -> BackendHits:
        query_tokens = set(pq.tokens)
        if not query_tokens:
            return BackendHits.empty()
        scores = np.zeros(len(self._title_tokens), dtype=np.float32)
        for idx, tokens in enumerate(self._title_tokens):
            overlap = len(query_tokens & tokens)
            if overlap:
                scores[idx] = overlap / len(query_tokens) + 1e-3 * min(len(tokens), 20) / 20
        return top_k(scores, pool, mask)

    def _neural(self, text: str, pool: int, mask: BoolArray | None) -> BackendHits:
        assert self.neural is not None and self.neural.embedder is not None
        assert self.snapshot.doc_embeddings is not None
        vector = self.neural.embedder.encode_query(text)
        scores = self.snapshot.doc_embeddings @ vector
        return top_k(scores.astype(np.float32), pool, mask)

    def search(
        self,
        raw_query: str,
        *,
        mode: str | None = None,
        category: str | None = None,
        kind: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> SearchOutcome:
        s = self.settings
        mode = mode or s.search_mode
        if mode not in MODES:
            raise InvalidRequestError(f"mode must be one of: {', '.join(MODES)}")
        limit = s.default_limit if limit is None else limit
        if not 1 <= limit <= s.max_results:
            raise InvalidRequestError(f"limit must be between 1 and {s.max_results}.")
        if not 0 <= offset <= MAX_OFFSET:
            raise InvalidRequestError(f"offset must be between 0 and {MAX_OFFSET}.")
        text = clean_query(raw_query, s.max_query_length)
        mask = self.masks.mask(category, kind)
        pq = PreparedQuery.from_text(text)
        warnings: list[str] = []
        timings: dict[str, float] = {}
        if not pq.tokens:
            # Stopwords or punctuation only: nothing to match, so say so rather than rank noise.
            return SearchOutcome(
                query=text,
                mode_requested=mode,
                mode_active=mode,
                hits=[],
                total=0,
                warnings=["no searchable terms in the query (stopwords or punctuation only)"],
                rankers_used=[],
                timings_ms=timings,
            )
        pool = s.candidate_pool
        active = mode
        names: tuple[str, ...]
        if mode == "lexical":
            names = LEXICAL_RANKERS
        elif mode == "semantic":
            names = SEMANTIC_RANKERS
            if not self.available_modes()["semantic"]:
                warnings.append(
                    f"semantic search unavailable ({self._neural_reason}); "
                    "answered with lexical search"
                )
                active = "lexical"
                names = LEXICAL_RANKERS
        else:
            names = (*LEXICAL_RANKERS, *SEMANTIC_RANKERS)
            if not self.available_modes()["semantic"]:
                warnings.append(
                    f"semantic signals unavailable ({self._neural_reason}); "
                    "hybrid used lexical rankers"
                )
        started = time.perf_counter()
        rankings, outputs = self._ranker_rankings(pq, mask, pool, names, warnings)
        timings["rankers_ms"] = round((time.perf_counter() - started) * 1000, 3)
        if mode == "semantic" and not rankings and active == "semantic":
            warnings.append("semantic rankers returned no matches for this query")
        fused_start = time.perf_counter()
        fused = rrf_fuse(rankings, s.rrf_k)
        fused = self._admit(fused)
        fused = self._dedupe(fused)
        timings["fusion_ms"] = round((time.perf_counter() - fused_start) * 1000, 3)
        # Reranking is a semantic-stage refinement. Lexical answers never pay its latency.
        if (
            mode != "lexical"
            and s.rerank_enabled
            and self.neural
            and self.neural.reranker is not None
            and fused
        ):
            fused = self._rerank(text, fused, warnings, timings)
        total = len(fused)
        page = fused[offset : offset + limit]
        exact_lines = outputs.get("exact")
        hits = []
        for doc, score, ranks in page:
            lines: list[int] = []
            if exact_lines is not None and "matched_lines" in exact_lines.extra:
                lines = list(exact_lines.extra["matched_lines"].get(doc, []))
            hits.append(Hit(doc=doc, score=float(score), rankers=ranks, matched_lines=lines))
        return SearchOutcome(
            query=text,
            mode_requested=mode,
            mode_active=active,
            hits=hits,
            total=total,
            warnings=warnings,
            rankers_used=sorted({r for _, _, rk in fused[:limit] for r in rk}),
            timings_ms=timings,
        )

    def _dedupe(
        self, fused: list[tuple[int, float, dict[str, int]]]
    ) -> list[tuple[int, float, dict[str, int]]]:
        """Suppress repeated content: keep the best-ranked document per content hash."""
        seen: set[str] = set()
        out = []
        for doc, score, ranks in fused:
            key = self.snapshot.documents[doc].content_hash
            if key in seen:
                continue
            seen.add(key)
            out.append((doc, score, ranks))
        return out

    def _rerank(
        self,
        text: str,
        fused: list[tuple[int, float, dict[str, int]]],
        warnings: list[str],
        timings: dict[str, float],
    ) -> list[tuple[int, float, dict[str, int]]]:
        assert self.neural is not None and self.neural.reranker is not None
        head = fused[: self.settings.rerank_candidates]
        passages = [self.snapshot.documents[d].text[:2000] for d, _, _ in head]
        started = time.perf_counter()
        scores = self.neural.reranker.score(text, passages, self.settings.rerank_budget_ms / 1000)
        timings["rerank_ms"] = round((time.perf_counter() - started) * 1000, 3)
        if scores is None:
            warnings.append("reranker exceeded its latency budget; keeping fused order")
            return fused
        order = sorted(range(len(head)), key=lambda i: (-float(scores[i]), head[i][0]))
        reordered = [(head[i][0], float(scores[i]), head[i][2]) for i in order]
        return reordered + fused[len(head) :]

    def describe(self) -> dict[str, Any]:
        return {"modes": self.available_modes(), "neural_reason": self._neural_reason}
