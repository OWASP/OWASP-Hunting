"""Regression: trigram overlap alone must never produce results; stopword-only queries say so."""

from __future__ import annotations

import pytest

from owasp_hunting_mcp.services import HuntingService


@pytest.fixture()
def svc(settings, paths, built):  # type: ignore[no-untyped-def]
    service = HuntingService(settings, paths)
    assert service.open()
    yield service
    service.close()


def _search(svc, query: str, mode: str):  # type: ignore[no-untyped-def]
    return svc.search(query, mode=mode, category=None, kind=None, limit=5, offset=0)


@pytest.mark.parametrize("mode", ["lexical", "hybrid"])
@pytest.mark.parametrize("query", ["zzzqqq nonsense", "qwzxvbnm"])
def test_gibberish_returns_no_results(svc, mode: str, query: str) -> None:  # type: ignore[no-untyped-def]
    data, *_ = _search(svc, query, mode)
    assert data.total_results == 0
    assert data.results == []


@pytest.mark.parametrize("mode", ["lexical", "hybrid"])
def test_stopword_only_query_is_explained(svc, mode: str) -> None:  # type: ignore[no-untyped-def]
    data, _, _, warnings, _ = _search(svc, "the and of", mode)
    assert data.total_results == 0
    assert any("no searchable terms" in w for w in warnings)


def test_real_terms_still_match_precisely(svc) -> None:  # type: ignore[no-untyped-def]
    data, *_ = _search(svc, "cross site scripting", "lexical")
    assert data.results
    assert data.results[0].category == "XSS"
