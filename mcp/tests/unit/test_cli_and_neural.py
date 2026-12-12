from __future__ import annotations

import json
from pathlib import Path

import pytest

from owasp_hunting_mcp.cli import (
    EXIT_CONFIG,
    EXIT_INDEX,
    EXIT_OK,
    EXIT_REJECTED,
    EXIT_REPO,
    EXIT_USAGE,
    main,
)
from owasp_hunting_mcp.config import Settings
from owasp_hunting_mcp.embeddings import models as mod
from owasp_hunting_mcp.embeddings.runtime import load_neural
from owasp_hunting_mcp.exceptions import BackendUnavailableError
from owasp_hunting_mcp.indexing.builder import build_index


def _flags(settings: Settings, paths_index: Path, cache: Path) -> list[str]:
    return [
        "--repo",
        str(settings.repository_dir),
        "--index-dir",
        str(paths_index),
        "--cache-dir",
        str(cache),
    ]


def test_help_and_version_exit_cleanly(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as help_exit:
        main(["--help"])
    assert help_exit.value.code == 0
    assert "serve" in capsys.readouterr().out
    with pytest.raises(SystemExit) as version_exit:
        main(["--version"])
    assert version_exit.value.code == 0


def test_usage_errors_use_exit_code_2(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["search"])  # missing query
    assert exc.value.code == EXIT_USAGE
    with pytest.raises(SystemExit) as exc2:
        main(["no-such-command"])
    assert exc2.value.code == EXIT_USAGE


def test_missing_repository_exit_code(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        [
            "categories",
            "--repo",
            str(tmp_path / "absent"),
            "--index-dir",
            str(tmp_path / "i"),
            "--cache-dir",
            str(tmp_path / "c"),
        ]
    )
    assert code == EXIT_REPO
    assert "error [repository_error]" in capsys.readouterr().err


def test_invalid_config_exit_code(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cfg = tmp_path / "bad.toml"
    cfg.write_text("max_results = 0\n", encoding="utf-8")
    code = main(["categories", "--config", str(cfg)])
    assert code == EXIT_CONFIG


def test_index_build_status_verify_and_search_json(settings, paths, tmp_path, capsys) -> None:  # type: ignore[no-untyped-def]
    flags = _flags(settings, paths.index_root, paths.cache)
    assert main(["index", "build", *flags]) == EXIT_OK
    capsys.readouterr()
    assert main(["index", "verify", *flags, "--json"]) == EXIT_OK
    verified = json.loads(capsys.readouterr().out)
    assert verified["status"] == "valid"
    assert main(["index", "status", *flags, "--json"]) == EXIT_OK
    status = json.loads(capsys.readouterr().out)
    assert status["state"] == "ready"
    assert main(["search", "time based sql", *flags, "--json", "--limit", "2"]) == EXIT_OK
    result = json.loads(capsys.readouterr().out)
    assert result["data"]["results"]
    assert result["data"]["search_mode"] in ("hybrid", "lexical")


def test_search_rejections_use_exit_code_9(settings, paths, built, capsys) -> None:  # type: ignore[no-untyped-def]
    flags = _flags(settings, paths.index_root, paths.cache)
    assert main(["search", "x", *flags, "--mode", "lexical", "--limit", "0"]) == EXIT_REJECTED
    capsys.readouterr()


def test_verify_without_index_reports_index_error(settings, paths, capsys) -> None:  # type: ignore[no-untyped-def]
    flags = _flags(settings, paths.index_root, paths.cache)
    assert main(["index", "verify", *flags]) == EXIT_INDEX
    assert "No index" in capsys.readouterr().err


def test_update_reports_up_to_date(settings, paths, built, capsys) -> None:  # type: ignore[no-untyped-def]
    flags = _flags(settings, paths.index_root, paths.cache)
    assert main(["index", "update", *flags, "--json"]) == EXIT_OK
    report = json.loads(capsys.readouterr().out)
    assert report["action"] == "up_to_date"


def test_doctor_does_not_fail_on_a_non_primary_platform(
    settings, paths, built, capsys, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("platform.system", lambda: "Darwin")
    code = main(["doctor", *_flags(settings, paths.index_root, paths.cache), "--json"])
    payload = json.loads(capsys.readouterr().out)
    row = next(c for c in payload["checks"] if c["check"] == "os-support")
    assert row["ok"] is False and row["required"] is False
    assert "not a primary supported platform" in row["detail"]
    assert code == EXIT_OK and payload["ok"] is True


def test_doctor_reports_checks_and_exit_status(settings, paths, built, capsys) -> None:  # type: ignore[no-untyped-def]
    flags = _flags(settings, paths.index_root, paths.cache)
    code = main(["doctor", *flags, "--json"])
    payload = json.loads(capsys.readouterr().out)
    names = {c["check"] for c in payload["checks"]}
    assert {"python>=3.11", "sqlite-fts5", "index", "cache-writable", "os-support"} <= names
    assert code == EXIT_OK and payload["ok"] is True


def test_categories_command_human_output(settings, paths, built, capsys) -> None:  # type: ignore[no-untyped-def]
    flags = _flags(settings, paths.index_root, paths.cache)
    assert main(["categories", *flags]) == EXIT_OK
    out = capsys.readouterr().out
    assert "SQL-Injection" in out and "categories" in out


def test_models_list_reports_unprovisioned(settings, paths, capsys, monkeypatch, tmp_path) -> None:  # type: ignore[no-untyped-def]
    # Point the model directory at an empty folder so the result does not depend on the machine.
    monkeypatch.setenv("OWASP_HUNTING_MCP_MODEL_DIR", str(tmp_path / "no-models"))
    flags = _flags(settings, paths.index_root, paths.cache)
    assert main(["models", "list", *flags, "--json"]) == EXIT_OK
    rows = json.loads(capsys.readouterr().out)
    assert {r["name"] for r in rows} >= {"bge-small-en-v1.5"}
    assert all(r["status"] != "verified" for r in rows)


# ------------------------------------------------------------- neural
def test_neural_disabled_by_default(settings, paths) -> None:  # type: ignore[no-untyped-def]
    runtime = load_neural(settings, paths, want_rerank=True)
    assert runtime.embedder is None and runtime.reranker is None
    assert "disabled" in (runtime.embedder_reason or "")


def test_model_verification_rejects_unprovisioned_and_tampered(tmp_path: Path) -> None:
    root = tmp_path / "models"
    with pytest.raises(BackendUnavailableError, match="not provisioned"):
        mod.verify_model(root, "bge-small-en-v1.5")

    source = tmp_path / "source"
    source.mkdir()
    (source / "model.onnx").write_bytes(b"fake-model-bytes")
    (source / "tokenizer.json").write_text("{}", encoding="utf-8")
    spec = mod.spec_for("bge-small-en-v1.5")
    # Provision from a local directory with the spec's expected file names.
    (source / "onnx").mkdir()
    (source / "onnx" / "model_quantized.onnx").write_bytes(b"fake-model-bytes")
    mod.provision_from_directory(root, spec.name, source, "mit")
    manifest = mod.verify_model(root, spec.name)
    assert manifest["license"] == "mit"

    (root / spec.name / "model.onnx").write_bytes(b"tampered")
    with pytest.raises(BackendUnavailableError, match="integrity"):
        mod.verify_model(root, spec.name)


def test_provisioning_refuses_unapproved_license(tmp_path: Path) -> None:
    from owasp_hunting_mcp.exceptions import ConfigurationError

    source = tmp_path / "src"
    (source / "onnx").mkdir(parents=True)
    (source / "onnx" / "model_quantized.onnx").write_bytes(b"x")
    (source / "tokenizer.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ConfigurationError, match="not in the allowed list"):
        mod.provision_from_directory(tmp_path / "m", "bge-small-en-v1.5", source, "gpl-3.0")


def test_unknown_model_name_is_rejected() -> None:
    from owasp_hunting_mcp.exceptions import ConfigurationError

    with pytest.raises(ConfigurationError):
        mod.spec_for("not-a-model")


def test_build_with_neural_enabled_but_missing_model_warns(settings, paths, repo) -> None:  # type: ignore[no-untyped-def]
    neural_settings = settings.model_copy(update={"neural_enabled": True})
    report = build_index(paths, neural_settings, incremental=False, force=True)
    assert "neural" not in report.backends
    assert any("neural embeddings skipped" in w for w in report.warnings)
