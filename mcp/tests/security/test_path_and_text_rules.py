"""Every rejection branch of path normalization, link checks, query cleaning and clamping."""

from __future__ import annotations

from pathlib import Path

import pytest

from owasp_hunting_mcp.exceptions import InvalidRequestError, PathSecurityError
from owasp_hunting_mcp.security.paths import (
    is_link_or_reparse,
    looks_like_secret_file,
    normalize_relative_path,
    resolve_inside,
)
from owasp_hunting_mcp.security.text import clamp_text, clean_query


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "   ",
        "x" * 5000,
        "a\x00b",
        "a\tb",
        "/etc/passwd",
        "//server/share",
        "C:/Windows/win.ini",
        "../secret",
        "a/../../b",
        "file.txt:stream",
        "CON.txt",
        "nul",
        "name.",
        "name /x",
        "./.",
    ],
)
def test_normalize_rejects_unsafe_paths(bad: str) -> None:
    with pytest.raises(PathSecurityError):
        normalize_relative_path(bad)


def test_normalize_accepts_and_canonicalizes() -> None:
    assert normalize_relative_path("SQL-Injection\\README.md") == "SQL-Injection/README.md"
    assert normalize_relative_path("./XSS//README.md") == "XSS/README.md"


def test_resolve_inside_refuses_escape_via_symlink(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    link = root / "link"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symlink creation requires privileges on this platform")
    assert is_link_or_reparse(link)
    with pytest.raises(PathSecurityError):
        resolve_inside(root, "link/anything.txt")


def test_resolve_inside_accepts_regular_nested_file(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    (root / "XSS").mkdir(parents=True)
    target = root / "XSS" / "README.md"
    target.write_text("x", encoding="utf-8")
    assert resolve_inside(root, "XSS/README.md") == target.resolve()
    assert not is_link_or_reparse(target)


def test_missing_path_is_not_a_link(tmp_path: Path) -> None:
    assert is_link_or_reparse(tmp_path / "absent") is False


@pytest.mark.parametrize(
    "name", [".env", ".env.production", "id_rsa", "id_ed25519", "server.key", "cert.pem"]
)
def test_secret_file_names_are_flagged(name: str) -> None:
    assert looks_like_secret_file(name)


def test_ordinary_names_are_not_flagged() -> None:
    assert not looks_like_secret_file("README.md")


def test_clean_query_rejects_non_strings_and_oversize() -> None:
    with pytest.raises(InvalidRequestError):
        clean_query(123, 10)  # type: ignore[arg-type]
    with pytest.raises(InvalidRequestError):
        clean_query("x" * 11, 10)


def test_clean_query_removes_control_and_private_chars() -> None:
    raw = "xss\x07\ue000 payload\u0000\ud800 here"
    assert clean_query(raw, 200) == "xss payload here"


def test_clean_query_rejects_empty_after_cleaning() -> None:
    with pytest.raises(InvalidRequestError):
        clean_query("\x07\x08", 50)


def test_clamp_text_reports_truncation() -> None:
    assert clamp_text("short", 10) == ("short", False)
    text, truncated = clamp_text("x" * 50, 10)
    assert truncated and len(text) <= 10
