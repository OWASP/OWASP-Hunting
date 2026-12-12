from __future__ import annotations

from pathlib import Path

import pytest

from owasp_hunting_mcp.config import (
    Settings,
    discover_repository,
    env_overrides,
    load_settings,
    looks_like_repository,
    read_config_file,
    resolve_paths,
)
from owasp_hunting_mcp.exceptions import ConfigurationError, RepositoryError
from tests.conftest import make_repo


def test_defaults_are_secure() -> None:
    s = Settings()
    assert s.offline is True
    assert s.auto_build_index is False
    assert s.neural_enabled is False
    assert s.search_mode == "hybrid"
    assert s.max_results == 50


def test_spec_environment_names_are_honoured() -> None:
    env = {
        "OWASP_HUNTING_SEARCH_MODE": "lexical",
        "OWASP_HUNTING_MAX_RESULTS": "7",
        "OWASP_HUNTING_CACHE_SIZE": "9",
        "OWASP_HUNTING_OFFLINE": "true",
        "OWASP_HUNTING_REQUEST_TIMEOUT": "2.5",
        "OWASP_HUNTING_MAX_CONCURRENCY": "3",
        "OWASP_HUNTING_LOG_LEVEL": "DEBUG",
        "OWASP_HUNTING_EMBEDDING_MODEL": "bge-small-en-v1.5",
    }
    s = load_settings(environ=env)
    assert s.search_mode == "lexical"
    assert s.max_results == 7
    assert s.cache_capacity == 9
    assert s.request_timeout_s == 2.5
    assert s.max_concurrency == 3
    assert s.log_level == "DEBUG"


def test_precedence_cli_over_env_over_file(tmp_path: Path) -> None:
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        '[owasp_hunting_mcp]\nmax_results = 11\nsearch_mode = "semantic"\n', encoding="utf-8"
    )
    env = {"OWASP_HUNTING_MAX_RESULTS": "12"}
    s = load_settings({"search_mode": "hybrid"}, config_file=cfg, environ=env)
    assert s.max_results == 12  # env beats file
    assert s.search_mode == "hybrid"  # CLI beats env and file


def test_file_values_apply_without_env(tmp_path: Path) -> None:
    cfg = tmp_path / "config.toml"
    cfg.write_text("max_results = 15\n", encoding="utf-8")
    assert load_settings(config_file=cfg, environ={}).max_results == 15


def test_invalid_values_are_rejected() -> None:
    with pytest.raises(ConfigurationError, match="max_results"):
        load_settings({"max_results": 0}, environ={})
    with pytest.raises(ConfigurationError):
        load_settings(environ={"OWASP_HUNTING_SEARCH_MODE": "telepathy"})
    with pytest.raises(ConfigurationError, match="max_results"):
        load_settings(environ={"OWASP_HUNTING_MAX_RESULTS": "many"})


def test_unknown_settings_are_rejected(tmp_path: Path) -> None:
    cfg = tmp_path / "c.toml"
    cfg.write_text("made_up_option = 1\n", encoding="utf-8")
    with pytest.raises(ConfigurationError, match="Unknown settings"):
        read_config_file(cfg)
    with pytest.raises(ConfigurationError, match="Unknown environment"):
        env_overrides({"OWASP_HUNTING_MCP_NOT_A_SETTING": "x"})


def test_missing_explicit_config_file_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="not found"):
        load_settings(config_file=tmp_path / "absent.toml", environ={})


def test_index_parameter_hash_changes_only_with_index_settings() -> None:
    a = Settings()
    b = Settings(max_results=3)
    c = Settings(title_weight=9.0)
    assert a.index_parameters_hash() == b.index_parameters_hash()
    assert a.index_parameters_hash() != c.index_parameters_hash()


def test_sanitized_settings_hide_absolute_paths(repo: Path) -> None:
    data = Settings(repository_dir=repo).sanitized()
    assert data["repository_dir"] == "configured"
    assert str(repo) not in str(data)


def test_repository_discovery_and_validation(tmp_path: Path) -> None:
    root = make_repo(tmp_path / "checkout")
    assert looks_like_repository(root)
    assert (
        discover_repository(
            root / "XSS",
        )
        == root
        or discover_repository(root / "XSS") is not None
    )
    assert discover_repository(root / "XSS") == root
    assert discover_repository(tmp_path / "nowhere") != root


def test_resolve_paths_rejects_non_repository(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(RepositoryError, match="does not look like"):
        resolve_paths(Settings(repository_dir=empty))


def test_generated_data_inside_repository_content_is_rejected(repo: Path, tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="must not be inside"):
        resolve_paths(Settings(repository_dir=repo, index_dir=repo / "XSS" / "idx"))


def test_generated_data_under_ignored_local_folder_is_allowed(repo: Path) -> None:
    resolved = resolve_paths(Settings(repository_dir=repo, index_dir=repo / ".cache" / "idx"))
    assert resolved.index_root.is_relative_to(repo)
