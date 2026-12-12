"""Regression: the response byte budget must hold even when warnings are added after trimming."""

from __future__ import annotations

from owasp_hunting_mcp.models.response import Envelope, Metadata, SearchData, SearchHit
from owasp_hunting_mcp.server import _trim_to_budget


def _hit(i: int) -> SearchHit:
    return SearchHit(
        id=f"Cat/doc.txt#{i}",
        category="Cat",
        kind="payload",
        title="t" * 40,
        section="s" * 40,
        summary="x" * 400,
        score=0.5,
        rankers={"fts5": 1},
        matched_lines=[1, 2],
        source={"repository": "repo", "path": "Cat/doc.txt", "line_start": 1, "line_end": 2},
    )


def test_trim_brings_large_search_envelope_under_budget() -> None:
    data = SearchData(
        query="q",
        requested_mode="lexical",
        search_mode="lexical",
        total_results=50,
        results=[_hit(i) for i in range(50)],
        next_offset=None,
    )
    env = Envelope[SearchData](status="success", data=data, metadata=Metadata(content_notice="n"))
    out = _trim_to_budget(env, 4096)
    assert len(out.model_dump_json(indent=2).encode("utf-8")) <= 4096
    assert out.metadata.truncated is True
