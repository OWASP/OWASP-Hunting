"""Retrieval-quality evaluation: P@5, R@10, MRR, nDCG@10, duplicate and no-result rates.

Relevance is judged at category level: a returned document is relevant when its category is in
the question's ``relevant_categories`` list. The question file records who labelled each
question (``labelled_by``); the bundled set is author-labelled and has not been independently
reviewed. Metrics are computed from real engine output on the active index. Nothing is
estimated or copied.
"""

from __future__ import annotations

import json
import math
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from owasp_hunting_mcp.config import ResolvedPaths, Settings
from owasp_hunting_mcp.embeddings.runtime import load_neural
from owasp_hunting_mcp.exceptions import IndexDataError, InvalidRequestError
from owasp_hunting_mcp.indexing import snapshot as snap
from owasp_hunting_mcp.search.engine import SearchEngine

MODES = ("lexical", "semantic", "hybrid")
K_PRECISION = 5
K_RECALL = 10
MAX_QUESTIONS = 1000


@dataclass(frozen=True)
class Question:
    id: str
    text: str
    kind: str
    relevant_categories: frozenset[str]


def load_questions(path: Path) -> list[Question]:
    questions: list[Question] = []
    seen: set[str] = set()
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not raw.strip():
            continue
        try:
            row = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise InvalidRequestError(
                f"{path.name} line {line_no}: invalid JSON ({exc.msg})"
            ) from None
        for key in ("id", "question", "type", "relevant_categories", "labelled_by"):
            if key not in row:
                raise InvalidRequestError(f"{path.name} line {line_no}: missing '{key}'")
        if row["id"] in seen:
            raise InvalidRequestError(f"duplicate question id {row['id']}")
        seen.add(row["id"])
        questions.append(
            Question(row["id"], row["question"], row["type"], frozenset(row["relevant_categories"]))
        )
        if len(questions) > MAX_QUESTIONS:
            raise InvalidRequestError("too many questions in the evaluation file")
    if not questions:
        raise InvalidRequestError("the evaluation file contains no questions")
    return questions


def _dcg(gains: list[int]) -> float:
    return sum(g / math.log2(i + 2) for i, g in enumerate(gains))


def score_question(
    relevant_docs_in_corpus: int,
    ranked_categories: list[str],
    ranked_hashes: list[str],
    relevant: frozenset[str],
) -> dict[str, float]:
    top5 = ranked_categories[:K_PRECISION]
    top10 = ranked_categories[:K_RECALL]
    rel_top5 = sum(1 for c in top5 if c in relevant)
    rel_top10 = sum(1 for c in top10 if c in relevant)
    first = next((i + 1 for i, c in enumerate(top10) if c in relevant), None)
    gains = [1 if c in relevant else 0 for c in top10]
    ideal = [1] * min(K_RECALL, relevant_docs_in_corpus) + [0] * max(
        0, K_RECALL - relevant_docs_in_corpus
    )
    idcg = _dcg(ideal[:K_RECALL])
    dup = len(ranked_hashes) - len(set(ranked_hashes[:K_RECALL]))
    return {
        "precision_at_5": rel_top5 / K_PRECISION,
        "recall_at_10": (
            len({c for c in top10 if c in relevant}) / len(relevant) if relevant else 0.0
        ),
        "rr": 1.0 / first if first else 0.0,
        "ndcg_at_10": (_dcg(gains) / idcg) if idcg else 0.0,
        "duplicates": float(dup),
        "returned": float(len(top10)),
        "no_result": 1.0 if not ranked_categories else 0.0,
        "rel_top10": float(rel_top10),
    }


def _aggregate(rows: list[dict[str, float]]) -> dict[str, float]:
    n = len(rows)
    if n == 0:
        return {}
    returned = sum(r["returned"] for r in rows)
    return {
        "questions": n,
        "precision_at_5": round(sum(r["precision_at_5"] for r in rows) / n, 4),
        "recall_at_10": round(sum(r["recall_at_10"] for r in rows) / n, 4),
        "mrr": round(sum(r["rr"] for r in rows) / n, 4),
        "ndcg_at_10": round(sum(r["ndcg_at_10"] for r in rows) / n, 4),
        "duplicate_rate": round(sum(r["duplicates"] for r in rows) / returned, 4)
        if returned
        else 0.0,
        "no_result_rate": round(sum(r["no_result"] for r in rows) / n, 4),
    }


def run_evaluation(
    settings: Settings,
    paths: ResolvedPaths,
    questions: list[Question],
    modes: tuple[str, ...] = MODES,
) -> dict[str, Any]:
    if not questions:
        raise InvalidRequestError("No questions to evaluate.")
    pointer = snap.read_current(paths.index_root)
    if pointer is None:
        raise IndexDataError("No index is active. Run: owasp-hunting-mcp index build")
    loaded = snap.load_current(paths.index_root, settings, verify=True)
    assert loaded is not None
    try:
        neural = load_neural(settings, paths, want_rerank=False)
        engine = SearchEngine(loaded, settings, neural)
        corpus_counts = Counter(d.category for d in loaded.documents)
        results: dict[str, Any] = {}
        per_type: dict[str, dict[str, list[dict[str, float]]]] = {}
        for mode in modes:
            rows: list[dict[str, float]] = []
            modes_used: Counter[str] = Counter()
            latencies: list[float] = []
            for q in questions:
                started = time.perf_counter()
                outcome = engine.search(q.text, mode=mode, limit=K_RECALL)
                latencies.append((time.perf_counter() - started) * 1000)
                modes_used[outcome.mode_active] += 1
                cats = [loaded.documents[h.doc].category for h in outcome.hits]
                hashes = [loaded.documents[h.doc].content_hash for h in outcome.hits]
                relevant_docs = sum(corpus_counts[c] for c in q.relevant_categories)
                row = score_question(relevant_docs, cats, hashes, q.relevant_categories)
                rows.append(row)
                per_type.setdefault(q.kind, {}).setdefault(mode, []).append(row)
            results[mode] = {
                **_aggregate(rows),
                "active_modes": dict(modes_used),
                "latency_ms_median": round(sorted(latencies)[len(latencies) // 2], 3),
            }
        results["by_type"] = {
            kind: {mode: _aggregate(rows) for mode, rows in modes_map.items()}
            for kind, modes_map in per_type.items()
        }
        results["index_version"] = loaded.version
        results["neural_available"] = neural.embedder is not None
        return results
    finally:
        loaded.close()
