"""Reciprocal Rank Fusion (Cormack et al., 2009): score(d) = sum_r w_r / (k + rank_r(d))."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from owasp_hunting_mcp.retrieval.base import IntArray


def rrf_fuse(
    rankings: Iterable[tuple[str, float, Sequence[int] | IntArray]],
    k: int,
) -> list[tuple[int, float, dict[str, int]]]:
    """Fuse ranked document lists.

    ``rankings`` yields (source name, weight, ranked document indices best-first).
    Returns (document, fused score, {source: 1-based rank}) sorted by score descending, then
    document index ascending, so ties are deterministic.
    """
    scores: dict[int, float] = {}
    ranks: dict[int, dict[str, int]] = {}
    for name, weight, docs in rankings:
        for position, doc in enumerate(docs, start=1):
            doc_id = int(doc)
            scores[doc_id] = scores.get(doc_id, 0.0) + weight / (k + position)
            ranks.setdefault(doc_id, {})[name] = position
    ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return [(doc, score, ranks[doc]) for doc, score in ordered]
