"""CLI command paths: index lifecycle, categories, search, serve, and error reporting."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from owasp_hunting_mcp import cli
from owasp_hunting_mcp.cli import EXIT_INDEX, EXIT_OK, EXIT_USAGE, main
from owasp_hunting_mcp.config import Settings
from owasp_hunting_mcp.indexing import snapshot as snap


def _flags(settings: Settings, index_root: Path, cache: Path) -> list[str]:
    return [
        "--repo",
        str(settings.repository_dir),
        "--index-dir",
        str(index_root),
        "--cache-dir",
        str(cache),
    ]


@pytest.fixture()
def flags(settings, paths):  # type: ignore[no-untyped-def]
    return _flags(settings, paths.index_root, paths.cache)


def test_index_status_without_index_reports_no_index(settings, paths, flags, capsys) -> None:  # type: ignore[no-untyped-def]
    assert main(["index", "status", *flags, "--json"]) == EXIT_INDEX
    assert json.loads(capsys.readouterr().out)["state"] == "no_index"


def test_index_lifecycle_build_update_verify_status(settings, paths, flags, capsys) -> None:  # type: ignore[no-untyped-def]
    assert main(["index", "build", *flags]) == EXIT_OK
    assert "version" in capsys.readouterr().out
    assert main(["index", "update", *flags, "--json"]) == EXIT_OK
    report = json.loads(capsys.readouterr().out)
    assert report["action"] in {"up_to_date", "updated", "built"}
    assert main(["index", "verify", *flags]) == EXIT_OK
    assert "is valid" in capsys.readouterr().out
    assert main(["index", "status", *flags]) == EXIT_OK
    assert capsys.readouterr().out.strip()


def test_index_verify_detects_tampering(settings, paths, flags, capsys) -> None:  # type: ignore[no-untyped-def]
    assert main(["index", "build", *flags]) == EXIT_OK
    capsys.readouterr()
    pointer = snap.read_current(paths.index_root)
    target = snap.snapshot_dir(paths.index_root, pointer["version"]) / "categories.json"
    target.write_bytes(target.read_bytes() + b" ")
    code = main(["index", "verify", *flags])
    assert code != EXIT_OK


def test_categories_text_and_json(settings, paths, flags, built, capsys) -> None:  # type: ignore[no-untyped-def]
    assert main(["categories", *flags]) == EXIT_OK
    text = capsys.readouterr().out
    assert "SQL-Injection" in text and "categories" in text
    assert main(["categories", *flags, "--json", "--limit", "2"]) == EXIT_OK
    data = json.loads(capsys.readouterr().out)
    assert len(data["categories"]) == 2


def test_search_text_and_json_with_filters(settings, paths, flags, built, capsys) -> None:  # type: ignore[no-untyped-def]
    assert main(["search", "sql injection", *flags, "--limit", "3"]) == EXIT_OK
    out = capsys.readouterr().out
    assert "ranked candidates" in out and "SQL-Injection" in out
    assert main(["search", "injection", *flags, "--category", "SQL-Injection", "--json"]) == EXIT_OK
    payload = json.loads(capsys.readouterr().out)
    assert payload["data"]["results"]
    assert all(h["category"] == "SQL-Injection" for h in payload["data"]["results"])
    assert "index_version" in payload["metadata"]


def test_search_rejects_invalid_mode(settings, paths, flags, built) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(SystemExit) as exc:
        main(["search", "x", *flags, "--mode", "bogus"])
    assert exc.value.code == EXIT_USAGE


def test_serve_delegates_to_stdio_runner(settings, paths, flags, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import owasp_hunting_mcp.server as server

    seen: dict[str, object] = {}

    def fake(s, p):  # type: ignore[no-untyped-def]
        seen["repo"] = s.repository_dir
        return EXIT_OK

    monkeypatch.setattr(server, "run_stdio", fake)
    assert main(["serve", *flags]) == EXIT_OK
    assert seen["repo"] == settings.repository_dir


def test_unexpected_errors_are_reported_not_raised(
    settings, paths, flags, monkeypatch, capsys
) -> None:  # type: ignore[no-untyped-def]
    def boom(args):  # type: ignore[no-untyped-def]
        raise RuntimeError("internal detail that must not be a traceback by default")

    monkeypatch.setitem(cli._DISPATCH, "categories", boom)
    assert main(["categories", *flags]) == cli.EXIT_ERROR
    err = capsys.readouterr().err
    assert "unexpected RuntimeError" in err
    assert "Traceback" not in err


def test_doctor_reports_checks_in_json(settings, paths, flags, capsys) -> None:  # type: ignore[no-untyped-def]
    code = main(["doctor", *flags, "--json"])
    report = json.loads(capsys.readouterr().out)
    assert code in {EXIT_OK, cli.EXIT_DOCTOR}
    assert report["checks"]
    assert {c["check"] for c in report["checks"]}
