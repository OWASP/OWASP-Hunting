"""Regression: scripted use. --json errors are JSON on stdout; a benchmark with no index fails."""

from __future__ import annotations

import json

from owasp_hunting_mcp import cli


def test_json_error_is_valid_json_on_stdout(monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    from owasp_hunting_mcp.exceptions import IndexDataError

    def fail(args):  # type: ignore[no-untyped-def]
        raise IndexDataError("no index here")

    monkeypatch.setitem(cli._DISPATCH, "search", fail)
    code = cli.main(["search", "xss", "--json"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert code == cli.EXIT_INDEX
    assert payload["status"] == "error"
    assert payload["error"]["code"] == "index_error"
    assert "no index here" in captured.err


def test_benchmark_without_index_exits_nonzero(monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    import owasp_hunting_mcp.benchmarking as bench

    monkeypatch.setattr(
        bench,
        "run_benchmark",
        lambda *a, **k: {"error": "no active index; run: owasp-hunting-mcp index build"},
    )
    code = cli.main(["benchmark", "--json"])
    assert code == cli.EXIT_INDEX
    assert "no active index" in capsys.readouterr().err
