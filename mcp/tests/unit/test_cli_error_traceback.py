"""Regression: --log-level DEBUG must print the traceback for unexpected errors."""

from __future__ import annotations

from owasp_hunting_mcp import cli


def test_unexpected_error_prints_traceback_when_debug_requested(monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    def boom(args):  # type: ignore[no-untyped-def]
        raise RuntimeError("synthetic")

    monkeypatch.setitem(cli._DISPATCH, "doctor", boom)
    code = cli.main(["doctor", "--log-level", "DEBUG"])
    err = capsys.readouterr().err
    assert code == cli.EXIT_ERROR
    assert "unexpected RuntimeError" in err
    assert "Traceback" in err and "synthetic" in err


def test_unexpected_error_hides_traceback_at_default_level(monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.delenv("OWASP_HUNTING_LOG_LEVEL", raising=False)

    def boom(args):  # type: ignore[no-untyped-def]
        raise RuntimeError("synthetic")

    monkeypatch.setitem(cli._DISPATCH, "doctor", boom)
    cli.main(["doctor"])
    assert "Traceback" not in capsys.readouterr().err
