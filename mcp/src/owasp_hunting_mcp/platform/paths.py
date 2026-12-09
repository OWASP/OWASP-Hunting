"""Per-OS default locations via platformdirs (XDG on Linux, AppData on Windows)."""

from __future__ import annotations

from pathlib import Path

import platformdirs

from owasp_hunting_mcp.constants import APP_NAME, UPSTREAM_URL

UPSTREAM_HINT = UPSTREAM_URL


def _dirs() -> platformdirs.PlatformDirs:
    # appauthor=False keeps Windows paths short: %LOCALAPPDATA%\owasp-hunting-mcp
    return platformdirs.PlatformDirs(APP_NAME, appauthor=False)


def default_config_file() -> Path:
    return Path(_dirs().user_config_dir) / "config.toml"


def default_cache_dir() -> Path:
    return Path(_dirs().user_cache_dir)


def default_index_dir() -> Path:
    return Path(_dirs().user_cache_dir) / "indexes"


def default_model_dir() -> Path:
    return Path(_dirs().user_data_dir) / "models"
