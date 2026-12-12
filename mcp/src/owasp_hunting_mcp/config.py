"""Configuration: defaults < config file (TOML) < environment < command line."""

from __future__ import annotations

import hashlib
import json
import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from owasp_hunting_mcp.constants import ENV_PREFIX
from owasp_hunting_mcp.exceptions import ConfigurationError
from owasp_hunting_mcp.platform import paths as platform_paths

Mode = Literal["fast", "balanced", "deep"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

CONFIG_FILE_ENV = f"{ENV_PREFIX}CONFIG"
MAX_CONFIG_FILE_BYTES = 256 * 1024


class Settings(BaseModel):
    """All user-configurable settings. Every field can be set in TOML, env or CLI."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True, frozen=False)

    repository_dir: Path | None = Field(
        default=None, description="OWASP Hunting checkout to index."
    )
    index_dir: Path | None = Field(default=None, description="Where index snapshots are stored.")
    cache_dir: Path | None = Field(default=None, description="Scratch/cache directory.")
    model_dir: Path | None = Field(default=None, description="Provisioned neural models.")

    default_mode: Mode = "balanced"
    max_query_length: int = Field(default=512, ge=8, le=4096)
    max_results: int = Field(default=50, ge=1, le=200)
    default_limit: int = Field(default=10, ge=1, le=200)
    max_response_bytes: int = Field(default=65536, ge=4096, le=1_048_576)
    max_excerpt_chars: int = Field(default=600, ge=80, le=20000)
    cache_capacity: int = Field(default=512, ge=0, le=100_000)
    retrieval_deadline_ms: float = Field(default=40.0, gt=0, le=10_000)
    max_concurrency: int = Field(default=4, ge=1, le=64)
    candidate_pool: int = Field(default=100, ge=10, le=2000)

    bm25_k1: float = Field(default=1.5, gt=0, le=5)
    bm25_b: float = Field(default=0.75, ge=0, le=1)
    bm25_method: Literal["lucene", "robertson", "atire", "bm25l", "bm25+"] = "lucene"
    ngram_sizes: list[int] = Field(default_factory=lambda: [3])
    ngram_max_df_ratio: float = Field(default=0.6, gt=0, le=1)
    lsa_dimensions: int = Field(default=128, ge=2, le=1024)
    lsa_seed: int = 42
    rrf_k: int = Field(default=60, ge=1, le=10_000)
    exact_case_sensitive: bool = False

    neural_enabled: bool = False
    neural_model_name: str = "bge-small-en-v1.5"
    inference_threads: int = Field(default=1, ge=1, le=64)
    neural_max_concurrency: int = Field(default=1, ge=1, le=16)
    rerank_enabled: bool = False
    rerank_model_name: str = "ms-marco-MiniLM-L-6-v2"
    rerank_candidates: int = Field(default=20, ge=2, le=200)
    rerank_budget_ms: float = Field(default=30.0, gt=0, le=10_000)

    max_file_bytes: int = Field(default=2 * 1024 * 1024, ge=1024, le=64 * 1024 * 1024)
    auto_build_index: bool = True
    keep_index_versions: int = Field(default=2, ge=1, le=20)
    offline: bool = True
    log_level: LogLevel = "INFO"

    @field_validator("ngram_sizes")
    @classmethod
    def _check_ngrams(cls, value: list[int]) -> list[int]:
        if not value or len(value) > 3:
            raise ValueError("ngram_sizes must list 1 to 3 sizes")
        if any(n < 2 or n > 6 for n in value):
            raise ValueError("each n-gram size must be between 2 and 6")
        return sorted(set(value))

    @field_validator("repository_dir", "index_dir", "cache_dir", "model_dir")
    @classmethod
    def _expand(cls, value: Path | None) -> Path | None:
        return None if value is None else Path(os.path.expandvars(str(value))).expanduser()

    def index_parameters(self) -> dict[str, Any]:
        """Settings that change index contents; part of the index version."""
        return {
            "bm25_k1": self.bm25_k1,
            "bm25_b": self.bm25_b,
            "bm25_method": self.bm25_method,
            "ngram_sizes": list(self.ngram_sizes),
            "ngram_max_df_ratio": self.ngram_max_df_ratio,
            "lsa_dimensions": self.lsa_dimensions,
            "lsa_seed": self.lsa_seed,
            "max_file_bytes": self.max_file_bytes,
        }

    def index_parameters_hash(self) -> str:
        raw = json.dumps(self.index_parameters(), sort_keys=True).encode()
        return hashlib.sha256(raw).hexdigest()

    def sanitized(self) -> dict[str, Any]:
        """Configuration safe to expose over MCP: no absolute paths."""
        data = self.model_dump(mode="json")
        for key in ("repository_dir", "index_dir", "cache_dir", "model_dir"):
            data[key] = "configured" if data[key] else "default"
        return data


FIELD_NAMES = frozenset(Settings.model_fields)


def _parse_env_value(name: str, raw: str) -> Any:
    if name == "ngram_sizes":
        return [int(part) for part in raw.replace(";", ",").split(",") if part.strip()]
    return raw


def env_overrides(environ: Mapping[str, str] | None = None) -> dict[str, Any]:
    environ = os.environ if environ is None else environ
    found: dict[str, Any] = {}
    for key, raw in environ.items():
        if not key.startswith(ENV_PREFIX) or key == CONFIG_FILE_ENV:
            continue
        name = key[len(ENV_PREFIX) :].lower()
        if name not in FIELD_NAMES:
            raise ConfigurationError(f"Unknown environment setting {key}")
        try:
            found[name] = _parse_env_value(name, raw)
        except ValueError as exc:
            raise ConfigurationError(f"Invalid value for {key}: {exc}") from None
    return found


def read_config_file(path: Path) -> dict[str, Any]:
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise ConfigurationError(f"Cannot read config file {path}: {exc.strerror}") from None
    if size > MAX_CONFIG_FILE_BYTES:
        raise ConfigurationError(f"Config file {path} is larger than {MAX_CONFIG_FILE_BYTES} bytes")
    try:
        with path.open("rb") as fh:
            data = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigurationError(f"Invalid TOML in {path}: {exc}") from None
    section = data.get("owasp_hunting_mcp", data)
    if not isinstance(section, dict):
        raise ConfigurationError("[owasp_hunting_mcp] must be a table")
    unknown = sorted(set(section) - FIELD_NAMES)
    if unknown:
        raise ConfigurationError(f"Unknown settings in {path}: {', '.join(unknown)}")
    return dict(section)


def load_settings(
    cli_overrides: Mapping[str, Any] | None = None,
    config_file: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> Settings:
    """Merge settings with precedence CLI > environment > config file > defaults."""
    environ = os.environ if environ is None else environ
    merged: dict[str, Any] = {}
    explicit = config_file is not None or bool(environ.get(CONFIG_FILE_ENV))
    path = config_file or (Path(environ[CONFIG_FILE_ENV]) if environ.get(CONFIG_FILE_ENV) else None)
    if path is None:
        candidate = platform_paths.default_config_file()
        path = candidate if candidate.is_file() else None
    if path is not None:
        if not path.is_file():
            if explicit:
                raise ConfigurationError(f"Config file not found: {path}")
        else:
            merged.update(read_config_file(path))
    merged.update(env_overrides(environ))
    merged.update({k: v for k, v in (cli_overrides or {}).items() if v is not None})
    try:
        return Settings(**merged)
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in exc.errors()
        )
        raise ConfigurationError(f"Invalid configuration: {problems}") from None


@dataclass(frozen=True)
class ResolvedPaths:
    repository: Path
    index_root: Path
    cache: Path
    models: Path


def looks_like_repository(path: Path) -> bool:
    return all((path / name).is_file() for name in ("VERSION", "README.md", "CONTRIBUTING.md"))


def discover_repository(start: Path | None = None) -> Path | None:
    """Find the OWASP Hunting checkout: the parent of mcp/ for a source install, then cwd upward."""
    here = Path(__file__).resolve()
    candidates: list[Path] = []
    if len(here.parents) > 3:
        candidates.append(here.parents[3])
    base = (start or Path.cwd()).resolve()
    candidates.extend([base, *base.parents])
    for candidate in candidates:
        if looks_like_repository(candidate):
            return candidate
    return None


def resolve_paths(settings: Settings) -> ResolvedPaths:
    repo = settings.repository_dir or discover_repository()
    if repo is None:
        raise ConfigurationError(
            "OWASP Hunting repository not found. Pass --repo PATH or set "
            f"{ENV_PREFIX}REPOSITORY_DIR to a checkout of {platform_paths.UPSTREAM_HINT}."
        )
    repo = repo.resolve()
    if not repo.is_dir():
        raise ConfigurationError(f"Repository directory does not exist: {repo}")
    if not looks_like_repository(repo):
        raise ConfigurationError(
            f"{repo} does not look like an OWASP Hunting checkout (VERSION, README.md and "
            "CONTRIBUTING.md are required)."
        )
    index_root = (settings.index_dir or platform_paths.default_index_dir()).resolve()
    cache = (settings.cache_dir or platform_paths.default_cache_dir()).resolve()
    models = (settings.model_dir or platform_paths.default_model_dir()).resolve()
    for generated in (index_root, cache, models):
        if generated == repo or (repo in generated.parents and _is_tracked_area(repo, generated)):
            raise ConfigurationError(
                f"Generated data directory {generated} must not be inside the repository content."
            )
    return ResolvedPaths(repository=repo, index_root=index_root, cache=cache, models=models)


def _is_tracked_area(repo: Path, generated: Path) -> bool:
    """Generated dirs inside the repo are allowed only under ignored local folders."""
    rel = generated.relative_to(repo)
    allowed_roots = {".cache", ".owasp-hunting-mcp"}
    return rel.parts[0] not in allowed_roots
