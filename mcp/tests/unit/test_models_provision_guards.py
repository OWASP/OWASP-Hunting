"""Regression: unknown model names fail first; offline mode refuses the network download."""

from __future__ import annotations

import pytest

from owasp_hunting_mcp import cli


def test_unknown_model_name_is_reported_as_unknown(monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.delenv("OWASP_HUNTING_OFFLINE", raising=False)
    code = cli.main(["models", "provision", "nope-model", "--hub"])
    err = capsys.readouterr().err
    assert code == cli.EXIT_CONFIG
    assert "Unknown model" in err


def test_offline_setting_refuses_hub_download(monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("OWASP_HUNTING_OFFLINE", "1")
    called = []
    import owasp_hunting_mcp.embeddings.models as mod

    monkeypatch.setattr(mod, "provision_from_hub", lambda *a, **k: called.append(a))
    code = cli.main(["models", "provision", "bge-small-en-v1.5", "--hub"])
    assert code == cli.EXIT_CONFIG
    assert called == []
    assert "refusing the network download" in capsys.readouterr().err


@pytest.mark.parametrize("value,expected", [("1", True), ("true", True), ("0", False), ("", False)])
def test_offline_flag_parsing(monkeypatch, value: str, expected: bool) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("OWASP_HUNTING_OFFLINE", value)
    assert cli._offline_requested() is expected
