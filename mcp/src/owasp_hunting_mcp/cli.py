"""Command-line interface: serve, index maintenance, queries, diagnostics and benchmarks.

Exit codes (stable, documented in docs/troubleshooting.md)::

    0  success
    1  unexpected error
    2  usage error (bad arguments)
    3  invalid configuration
    4  repository not found or invalid
    5  index missing, stale or corrupted
    6  index is locked by another build
    7  doctor found a failing check
    8  model not provisioned or failed verification
    9  request rejected (invalid query or identifier)
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import platform
import sqlite3
import sys
import time
import traceback
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from owasp_hunting_mcp import __version__
from owasp_hunting_mcp.config import ResolvedPaths, Settings, load_settings, resolve_paths
from owasp_hunting_mcp.constants import APP_NAME, INDEX_SCHEMA_VERSION
from owasp_hunting_mcp.exceptions import (
    BackendUnavailableError,
    ConfigurationError,
    HuntingMCPError,
    IndexDataError,
    IndexLockedError,
    InvalidRequestError,
    NotFoundError,
    PathSecurityError,
    RepositoryError,
)

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2
EXIT_CONFIG = 3
EXIT_REPO = 4
EXIT_INDEX = 5
EXIT_LOCKED = 6
EXIT_DOCTOR = 7
EXIT_MODEL = 8
EXIT_REJECTED = 9

_EXIT_FOR: dict[type[Exception], int] = {
    ConfigurationError: EXIT_CONFIG,
    RepositoryError: EXIT_REPO,
    IndexDataError: EXIT_INDEX,
    IndexLockedError: EXIT_LOCKED,
    BackendUnavailableError: EXIT_MODEL,
    InvalidRequestError: EXIT_REJECTED,
    NotFoundError: EXIT_REJECTED,
    PathSecurityError: EXIT_REJECTED,
}


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        self.print_usage(sys.stderr)
        self.exit(EXIT_USAGE, f"{self.prog}: error: {message}\n")


def _common(parser: argparse.ArgumentParser) -> None:
    group = parser.add_argument_group("settings (precedence: flags > env > config file > defaults)")
    group.add_argument("--repo", metavar="PATH", help="OWASP Hunting checkout to index")
    group.add_argument("--index-dir", metavar="PATH", help="where index snapshots are stored")
    group.add_argument("--cache-dir", metavar="PATH", help="cache directory")
    group.add_argument("--config", metavar="FILE", help="TOML configuration file")
    group.add_argument(
        "--search-mode", choices=["lexical", "semantic", "hybrid"], help="default search mode"
    )
    group.add_argument(
        "--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR"], help="log level (stderr)"
    )
    group.add_argument("--json", action="store_true", help="machine-readable JSON output")


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog=APP_NAME,
        description="Read-only, offline MCP server over the OWASP Hunting repository.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(
        dest="command", metavar="COMMAND", required=True, parser_class=_Parser
    )

    serve = sub.add_parser("serve", help="run the MCP server over STDIO")
    _common(serve)

    index = sub.add_parser("index", help="build and verify the local index")
    index_sub = index.add_subparsers(
        dest="index_command", metavar="ACTION", required=True, parser_class=_Parser
    )
    for name, help_text in (
        ("build", "build a new index from scratch (full rebuild)"),
        ("update", "incrementally update the index for changed files"),
        ("verify", "check checksums and consistency of the active index"),
        ("status", "show the active index and staleness"),
    ):
        p = index_sub.add_parser(name, help=help_text)
        _common(p)

    categories = sub.add_parser("categories", help="list categories")
    _common(categories)
    categories.add_argument("--limit", type=int, default=200)

    search = sub.add_parser("search", help="search the documentation")
    _common(search)
    search.add_argument("query", help="search text (max length from settings)")
    search.add_argument("--mode", choices=["lexical", "semantic", "hybrid"])
    search.add_argument("--category")
    search.add_argument("--kind")
    search.add_argument("--limit", type=int)
    search.add_argument("--offset", type=int, default=0)

    doctor = sub.add_parser("doctor", help="check the environment and configuration")
    _common(doctor)

    bench = sub.add_parser("benchmark", help="measure local latency on the active index")
    _common(bench)
    bench.add_argument("--iterations", type=int, default=30)
    bench.add_argument("--queries", type=Path, help="JSON file with a list of query strings")
    bench.add_argument("--output", type=Path, help="write the JSON report to this file")

    models = sub.add_parser("models", help="optional neural models (explicit provisioning)")
    models_sub = models.add_subparsers(
        dest="models_command", metavar="ACTION", required=True, parser_class=_Parser
    )
    m_list = models_sub.add_parser("list", help="list known models and their status")
    _common(m_list)
    m_verify = models_sub.add_parser("verify", help="verify a provisioned model's checksums")
    _common(m_verify)
    m_verify.add_argument("name")
    m_prov = models_sub.add_parser(
        "provision", help="provision a model from a local directory or the Hub"
    )
    _common(m_prov)
    m_prov.add_argument("name")
    m_prov.add_argument("--from-dir", type=Path, help="copy files from this directory (offline)")
    m_prov.add_argument(
        "--license", dest="license_id", default="mit", help="license of the model files"
    )
    m_prov.add_argument(
        "--hub", action="store_true", help="download from the Hugging Face Hub (network)"
    )
    return parser


def _overrides(args: argparse.Namespace) -> dict[str, Any]:
    mapping = {
        "repo": "repository_dir",
        "index_dir": "index_dir",
        "cache_dir": "cache_dir",
        "search_mode": "search_mode",
        "log_level": "log_level",
    }
    out: dict[str, Any] = {}
    for arg, field in mapping.items():
        value = getattr(args, arg, None)
        if value is not None:
            out[field] = value
    return out


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level, logging.INFO),
        stream=sys.stderr,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        force=True,
    )


def _emit(payload: Any, as_json: bool, text: str | None = None) -> None:
    if as_json:
        sys.stdout.write(json.dumps(payload, indent=2, ensure_ascii=False, default=str) + "\n")
    else:
        sys.stdout.write(
            (text if text is not None else json.dumps(payload, indent=2, default=str)) + "\n"
        )


def _load(args: argparse.Namespace) -> tuple[Settings, ResolvedPaths]:
    config_file = Path(args.config) if getattr(args, "config", None) else None
    settings = load_settings(_overrides(args), config_file=config_file)
    _configure_logging(settings.log_level)
    paths = resolve_paths(settings)
    return settings, paths


def cmd_serve(args: argparse.Namespace) -> int:
    from owasp_hunting_mcp.server import run_stdio

    settings, paths = _load(args)
    return run_stdio(settings, paths)


def cmd_index(args: argparse.Namespace) -> int:
    from owasp_hunting_mcp.indexing import snapshot as snap
    from owasp_hunting_mcp.indexing.builder import build_index, verify_index

    settings, paths = _load(args)
    if args.index_command in ("build", "update"):
        # build: full rebuild ignoring previous chunks; update: reuse unchanged documents.
        report = build_index(
            paths,
            settings,
            incremental=args.index_command == "update",
            force=args.index_command == "build",
        )
        text = (
            f"{report.action}: version {report.version} ({report.chunks} chunks, "
            f"{report.files_scanned} files; reused {report.chunks_reused}, rebuilt "
            f"{report.chunks_rebuilt}; added {report.files_added}, changed {report.files_changed}, "
            f"removed {report.files_removed}) in {report.duration_ms} ms"
        )
        if report.warnings:
            text += "\n" + "\n".join(f"warning: {w}" for w in report.warnings)
        _emit(report.as_dict(), args.json, text)
        return EXIT_OK
    if args.index_command == "verify":
        result = verify_index(paths, settings)
        _emit(
            result,
            args.json,
            f"index {result['version']} is valid ({result['documents']} documents)",
        )
        return EXIT_OK
    pointer = snap.read_current(paths.index_root)
    if pointer is None:
        _emit(
            {"state": "no_index"},
            args.json,
            "No index is active. Run: owasp-hunting-mcp index build",
        )
        return EXIT_INDEX
    loaded = snap.load_current(paths.index_root, settings, verify=True)
    assert loaded is not None
    try:
        from owasp_hunting_mcp.ingestion.fingerprint import read_git_info

        head = read_git_info(paths.repository).commit
        index_commit = loaded.manifest.get("repository", {}).get("commit")
        stale = head is not None and index_commit is not None and head != index_commit
        info = {
            "state": "ready",
            "version": loaded.version,
            "created_at": loaded.manifest.get("created_at"),
            "index_commit": index_commit,
            "repository_commit": head,
            "stale": stale,
            "documents": loaded.num_docs,
            "backends": loaded.manifest.get("backends", []),
        }
        text = (
            f"index {loaded.version}: {loaded.num_docs} documents, backends "
            f"{', '.join(info['backends'])}; built from {index_commit or 'unknown commit'}"
            + (
                "\nSTALE: the repository HEAD differs. Run: owasp-hunting-mcp index update"
                if stale
                else ""
            )
        )
        _emit(info, args.json, text)
    finally:
        loaded.close()
    return EXIT_OK


def cmd_categories(args: argparse.Namespace) -> int:
    from owasp_hunting_mcp.services import HuntingService

    settings, paths = _load(args)
    service = HuntingService(settings, paths)
    try:
        page = service.list_categories(args.limit, 0)
    finally:
        service.close()
    if args.json:
        _emit(page.model_dump(mode="json"), True)
    else:
        lines = [
            f"{c.name:<32} {c.payload_entries:>6} entries  {c.description or ''}"[:160]
            for c in page.categories
        ]
        _emit({}, False, "\n".join(lines) + f"\n{page.total} categories")
    return EXIT_OK


def cmd_search(args: argparse.Namespace) -> int:
    from owasp_hunting_mcp.services import HuntingService

    settings, paths = _load(args)
    service = HuntingService(settings, paths)
    try:
        data, hit, elapsed, warnings, version = service.search(
            args.query,
            mode=args.mode,
            category=args.category,
            kind=args.kind,
            limit=args.limit,
            offset=args.offset,
        )
    finally:
        service.close()
    payload = {
        "data": data.model_dump(mode="json"),
        "metadata": {"search_time_ms": elapsed, "cache_hit": hit, "index_version": version},
        "warnings": warnings,
    }
    if args.json:
        _emit(payload, True)
        return EXIT_OK
    lines = [
        f"mode: {data.search_mode} (requested {data.requested_mode}); "
        f"{data.total_results} ranked candidates; {elapsed} ms"
    ]
    for w in warnings:
        lines.append(f"warning: {w}")
    for i, hit_ in enumerate(data.results, start=1):
        src = hit_.source
        lines.append(f"{i:>2}. [{hit_.category}] {hit_.title} ({hit_.section})")
        lines.append(f"    {src.path}:{src.line_start}-{src.line_end}  score={hit_.score}")
    _emit({}, False, "\n".join(lines))
    return EXIT_OK


def _check(name: str, ok: bool, detail: str, required: bool = True) -> dict[str, Any]:
    return {"check": name, "ok": ok, "required": required, "detail": detail}


def cmd_doctor(args: argparse.Namespace) -> int:
    from owasp_hunting_mcp.indexing import snapshot as snap
    from owasp_hunting_mcp.retrieval.lexical import fts5_available

    checks: list[dict[str, Any]] = []
    py_ok = sys.version_info >= (3, 11)
    checks.append(
        _check(
            "python>=3.11",
            py_ok,
            f"{platform.python_version()} on {platform.system()} {platform.machine()}",
        )
    )
    checks.append(_check("sqlite-fts5", fts5_available(), f"sqlite {sqlite3.sqlite_version}"))
    try:
        from importlib.metadata import version as pkg_version

        import mcp  # noqa: F401

        checks.append(_check("mcp-sdk", True, f"mcp {pkg_version('mcp')}"))
    except Exception as exc:  # pragma: no cover - import failure is reported, not raised
        checks.append(_check("mcp-sdk", False, type(exc).__name__))
    settings: Settings | None = None
    paths: ResolvedPaths | None = None
    try:
        settings, paths = _load(args)
        checks.append(_check("configuration", True, "valid"))
        checks.append(_check("repository", True, "OWASP Hunting checkout found"))
    except ConfigurationError as exc:
        checks.append(_check("configuration", False, str(exc)))
    except RepositoryError as exc:
        checks.append(_check("repository", False, str(exc)))
    if settings is not None and paths is not None:
        cache_ok, cache_detail = _writable(paths.cache)
        checks.append(_check("cache-writable", cache_ok, cache_detail))
        index_ok, index_detail = _writable(paths.index_root)
        checks.append(_check("index-dir-writable", index_ok, index_detail))
        pointer = snap.read_current(paths.index_root)
        if pointer is None:
            checks.append(
                _check("index", False, "no active index; run: owasp-hunting-mcp index build")
            )
        else:
            try:
                loaded = snap.load_current(paths.index_root, settings, verify=True)
                assert loaded is not None
                checks.append(
                    _check(
                        "index",
                        True,
                        f"version {loaded.version} verified ({loaded.num_docs} documents)",
                    )
                )
                loaded.close()
            except IndexDataError as exc:
                checks.append(_check("index", False, str(exc)))
        checks.append(_model_check(settings, paths))
        system = platform.system()
        primary = system in ("Windows", "Linux")
        # Windows and Linux are the primary platforms; other systems are advisory, not a failure.
        detail = f"{system} {platform.machine()}"
        if not primary:
            detail += " (not a primary supported platform; Windows and Linux are)"
        checks.append(_check("os-support", primary, detail, required=False))
        checks.append(
            _check("network-in-search", True, "none: search is offline by design", required=False)
        )
    failed = [c for c in checks if c["required"] and not c["ok"]]
    payload = {"ok": not failed, "checks": checks, "schema_version": INDEX_SCHEMA_VERSION}
    lines = [
        f"[{'ok' if c['ok'] else 'FAIL' if c['required'] else 'info'}] {c['check']}: {c['detail']}"
        for c in checks
    ]
    _emit(
        payload,
        args.json,
        "\n".join(lines)
        + (
            "\nAll required checks passed."
            if not failed
            else f"\n{len(failed)} required check(s) failed."
        ),
    )
    return EXIT_DOCTOR if failed else EXIT_OK


def _writable(path: Path) -> tuple[bool, str]:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / f".doctor-{time.time_ns()}.tmp"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True, str(path)
    except OSError as exc:
        return False, f"{path}: {exc.strerror or type(exc).__name__}"


def _model_check(settings: Settings, paths: ResolvedPaths) -> dict[str, Any]:
    if not settings.neural_enabled:
        return _check("neural-model", True, "disabled (lexical and LSA only)", required=False)
    from owasp_hunting_mcp.embeddings.models import verify_model

    try:
        verify_model(paths.models, settings.neural_model_name)
        return _check(
            "neural-model", True, f"{settings.neural_model_name} verified", required=False
        )
    except BackendUnavailableError as exc:
        return _check("neural-model", False, str(exc), required=False)


def cmd_benchmark(args: argparse.Namespace) -> int:
    from owasp_hunting_mcp.benchmarking import run_benchmark

    settings, paths = _load(args)
    report = run_benchmark(settings, paths, iterations=args.iterations, queries_file=args.queries)
    if args.output:
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    _emit(report, args.json, json.dumps(report, indent=2))
    if report.get("error"):
        # A benchmark that measured nothing must not look like success to a script.
        sys.stderr.write(f"error: {report['error']}\n")
        return EXIT_INDEX
    return EXIT_OK


def _offline_requested() -> bool:
    """True when OWASP_HUNTING_OFFLINE is set to a true value. Read straight from the
    environment: the setting defaults to true, so only an explicit value can refuse a download."""
    return os.environ.get("OWASP_HUNTING_OFFLINE", "").strip().lower() in {"1", "true", "yes", "on"}


def cmd_models(args: argparse.Namespace) -> int:
    from owasp_hunting_mcp.embeddings import models as mod

    _settings, paths = _load(args)
    if args.models_command == "list":
        rows = []
        for name in sorted(mod.KNOWN_MODELS):
            try:
                mod.verify_model(paths.models, name)
                status = "verified"
            except BackendUnavailableError as exc:
                status = str(exc)
            rows.append({"name": name, "status": status, "role": mod.KNOWN_MODELS[name].role})
        _emit(rows, args.json, "\n".join(f"{r['name']}: {r['status']}" for r in rows))
        return EXIT_OK
    if args.models_command == "verify":
        manifest = mod.verify_model(paths.models, args.name)
        _emit(
            {"name": args.name, "license": manifest.get("license")},
            args.json,
            f"{args.name} verified",
        )
        return EXIT_OK
    mod.spec_for(args.name)  # unknown names fail first, with the list of known models
    if args.hub:
        if _offline_requested():
            raise ConfigurationError(
                "OWASP_HUNTING_OFFLINE is set: refusing the network download. "
                "Use --from-dir with files you have already downloaded."
            )
        mod.provision_from_hub(paths.models, args.name)
    else:
        if args.from_dir is None:
            raise ConfigurationError("Provide --from-dir DIR or --hub.")
        mod.provision_from_directory(paths.models, args.name, args.from_dir, args.license_id)
    _emit({"name": args.name}, args.json, f"{args.name} provisioned and verified")
    return EXIT_OK


_DISPATCH = {
    "serve": cmd_serve,
    "index": cmd_index,
    "categories": cmd_categories,
    "search": cmd_search,
    "doctor": cmd_doctor,
    "benchmark": cmd_benchmark,
    "models": cmd_models,
}


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return _DISPATCH[args.command](args)
    except HuntingMCPError as exc:
        code = next((v for k, v in _EXIT_FOR.items() if isinstance(exc, k)), EXIT_ERROR)
        if getattr(args, "json", False):
            # Scripts parse stdout with --json, so the error goes there as JSON too.
            payload = {"status": "error", "error": {"code": exc.code, "message": str(exc)}}
            sys.stdout.write(json.dumps(payload, indent=2) + "\n")
        sys.stderr.write(f"error [{exc.code}]: {exc}\n")
        return code
    except KeyboardInterrupt:  # pragma: no cover
        return EXIT_ERROR
    except Exception as exc:
        sys.stderr.write(f"error: unexpected {type(exc).__name__}; re-run with --log-level DEBUG\n")
        # Decide from the requested level, not the root logger: logging is configured only after
        # settings load, so a failure during startup would otherwise hide the traceback.
        requested = (
            getattr(args, "log_level", None) or os.environ.get("OWASP_HUNTING_LOG_LEVEL", "")
        ).upper()
        if requested == "DEBUG" or logging.getLogger().isEnabledFor(logging.DEBUG):
            traceback.print_exc()
        return EXIT_ERROR
