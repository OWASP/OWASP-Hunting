"""CLI: models (unprovisioned and invalid paths), benchmark output, and exit codes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from owasp_hunting_mcp.cli import EXIT_CONFIG, EXIT_MODEL, EXIT_OK, main


@pytest.fixture()
def empty_models(monkeypatch, tmp_path: Path) -> Path:  # type: ignore[no-untyped-def]
    models = tmp_path / "no-models"
    monkeypatch.setenv("OWASP_HUNTING_MCP_MODEL_DIR", str(models))
    return models


def _flags(settings, paths):  # type: ignore[no-untyped-def]
    return [
        "--repo",
        str(settings.repository_dir),
        "--index-dir",
        str(paths.index_root),
        "--cache-dir",
        str(paths.cache),
    ]


def test_models_verify_unprovisioned_exits_with_model_code(
    settings, paths, empty_models, capsys
) -> None:  # type: ignore[no-untyped-def]
    code = main(["models", "verify", "bge-small-en-v1.5", *_flags(settings, paths)])
    assert code == EXIT_MODEL
    assert "bge-small-en-v1.5" in capsys.readouterr().err


def test_models_provision_refuses_unknown_model(settings, paths, empty_models) -> None:  # type: ignore[no-untyped-def]
    code = main(["models", "provision", "not-a-model", "--hub", *_flags(settings, paths)])
    assert code not in (EXIT_OK,)


def test_models_provision_requires_a_source(settings, paths, empty_models) -> None:  # type: ignore[no-untyped-def]
    # Neither --hub nor --from-dir: explicit provisioning must name a source.
    assert (
        main(["models", "provision", "bge-small-en-v1.5", *_flags(settings, paths)]) == EXIT_CONFIG
    )


def test_models_list_json_lists_both_pinned_models(settings, paths, empty_models, capsys) -> None:  # type: ignore[no-untyped-def]
    assert main(["models", "list", *_flags(settings, paths), "--json"]) == EXIT_OK
    names = {row["name"] for row in json.loads(capsys.readouterr().out)}
    assert names == {"bge-small-en-v1.5", "ms-marco-MiniLM-L-6-v2"}


def test_benchmark_writes_json_report_for_built_index(
    settings, paths, built, tmp_path, capsys
) -> None:  # type: ignore[no-untyped-def]
    queries = tmp_path / "queries.json"
    queries.write_text(json.dumps(["sql injection", "xss"]), encoding="utf-8")
    out = tmp_path / "bench.json"
    code = main(
        [
            "benchmark",
            *_flags(settings, paths),
            "--iterations",
            "1",
            "--queries",
            str(queries),
            "--output",
            str(out),
        ]
    )
    assert code == EXIT_OK
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["environment"]["index_version"] == built.version
    assert "concurrency" in report
