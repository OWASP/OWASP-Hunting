"""Shared fixtures: a small synthetic OWASP-Hunting-shaped repository and built indexes.

Tests never depend on the upstream content unless they carry the ``repo`` marker.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from owasp_hunting_mcp.config import ResolvedPaths, Settings, discover_repository, resolve_paths

LICENSE_TEXT = "MIT License\n\nCopyright (c) 2026 Example\n"

SQLI_README = """# SQL Injection

## Description

SQL injection occurs when untrusted input changes the structure of a query. Parameterized
queries prevent it.

## Common Attack Vectors

- Boolean based blind injection
- Time based blind injection

## Testing Approach

- Confirm every query uses bound parameters
- Check error messages do not reveal database structure
- Verify least-privilege database accounts

## Remediation

Use prepared statements and allow-list identifiers. See CWE-89 and OWASP A03:2021.

## References

- [CWE-89: Improper Neutralization of Special Elements](https://cwe.mitre.org/data/definitions/89.html)
- [OWASP Top 10 A03:2021 Injection](https://owasp.org/Top10/A03_2021-Injection/)
- [Testing guide](https://owasp.org/www-project-web-security-testing-guide/)
"""

SQLI_PAYLOADS = """# Time-based blind SQL injection
' OR SLEEP(5)--
' AND pg_sleep(5)--

# Boolean-based blind SQL injection
' AND 1=1--
' AND 1=2--
"""

XSS_README = """# Cross-Site Scripting

## Description

Reflected and stored script injection through unsafe output. See the
[SQL injection](../SQL-Injection/README.md) guide for related classes.

## Testing Approach

* Encode output by context
* Enforce a restrictive Content-Security-Policy

## References

- [CWE-79: Improper Neutralization of Input During Web Page Generation](https://cwe.mitre.org/data/definitions/79.html)
"""

XSS_PAYLOADS = "# Basic reflected\n<script>alert(1)</script>\n<img src=x onerror=alert(1)>\n"

UNICODE_README = (
    "# Café Injection\n\n## Description\n\nUnicode-named category for compatibility tests.\n"
)
UNICODE_PAYLOADS = "# Unicode probe\nprobe-é-ü\n"

ROOT_README = "# OWASP Hunting\n\nA collection of payloads and guides.\n"
CONTRIBUTING = "# Contributing\n\n## AI-Assisted Contributions\n\nDisclose tool use.\n"
CHANGELOG = "# Changelog\n\n## [1.0.0] - 2026-01-01\n\n- Initial release.\n"


def write(path: Path, text: str, newline: str | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if newline is None:
        path.write_text(text, encoding="utf-8")
    else:
        path.write_bytes(text.replace("\n", newline).encode("utf-8"))


def make_repo(root: Path) -> Path:
    write(root / "VERSION", "1.0.0\n")
    write(root / "README.md", ROOT_README)
    write(root / "CONTRIBUTING.md", CONTRIBUTING)
    write(root / "CHANGELOG.md", CHANGELOG)
    write(root / "LICENSE", LICENSE_TEXT)
    write(root / "SQL-Injection" / "README.md", SQLI_README)
    write(root / "SQL-Injection" / "sql-payloads.txt", SQLI_PAYLOADS)
    write(root / "XSS" / "README.md", XSS_README)
    write(root / "XSS" / "xss-payloads.txt", XSS_PAYLOADS, newline="\r\n")
    write(root / "Café Injection" / "README.md", UNICODE_README)
    write(root / "Café Injection" / "unicode-payloads.txt", UNICODE_PAYLOADS)
    # Material that must never be indexed.
    write(root / "SQL-Injection" / ".env", "SECRET=do-not-index\n")
    write(root / "SQL-Injection" / "id_rsa", "-----BEGIN KEY-----\n")
    (root / "SQL-Injection" / "binary.txt").write_bytes(b"\x00\x01binary\x02")
    write(root / "scripts" / "helper.txt", "# not a category\nnot-indexed\n")
    write(root / "mcp" / "ignored.md", "# ignored\n")
    return root


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    return make_repo(tmp_path / "OWASP-Hunting")


@pytest.fixture()
def settings(tmp_path: Path, repo: Path) -> Settings:
    return Settings(
        repository_dir=repo,
        index_dir=tmp_path / "index",
        cache_dir=tmp_path / "cache",
        model_dir=tmp_path / "models",
        neural_enabled=False,
        candidate_pool=100,
    )


@pytest.fixture()
def paths(settings: Settings) -> ResolvedPaths:
    return resolve_paths(settings)


@pytest.fixture()
def built(settings: Settings, paths: ResolvedPaths):  # type: ignore[no-untyped-def]
    from owasp_hunting_mcp.indexing.builder import build_index

    return build_index(paths, settings, incremental=False, force=True)


@pytest.fixture()
def snapshot_root(paths: ResolvedPaths, built) -> Path:  # type: ignore[no-untyped-def]
    from owasp_hunting_mcp.indexing import snapshot as snap

    return snap.snapshot_dir(paths.index_root, built.version)


def real_repo() -> Path | None:
    """The OWASP Hunting checkout that contains this mcp/ folder, if any."""
    env = os.environ.get("OWASP_HUNTING_REPO_PATH")
    if env and discover_repository(Path(env)):
        return Path(env)
    here = Path(__file__).resolve().parents[2]
    return here if discover_repository(here) == here else None


@pytest.fixture()
def real_settings(tmp_path: Path) -> Settings:
    repo_path = real_repo()
    if repo_path is None:
        pytest.skip("OWASP Hunting checkout not available")
    return Settings(
        repository_dir=repo_path,
        index_dir=tmp_path / "index",
        cache_dir=tmp_path / "cache",
        model_dir=tmp_path / "models",
    )
