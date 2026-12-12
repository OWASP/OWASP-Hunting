from __future__ import annotations

from pathlib import Path

import pytest

from owasp_hunting_mcp.ingestion.fingerprint import corpus_fingerprint, sha256_text
from owasp_hunting_mcp.ingestion.parser import (
    chunk_file,
    count_payload_entries,
    file_title,
    is_payload_comment,
    is_payload_entry,
    slugify,
)
from owasp_hunting_mcp.ingestion.scanner import (
    SourceFile,
    classify,
    decode_text,
    scan_repository,
)
from owasp_hunting_mcp.security.paths import (
    looks_like_secret_file,
    normalize_relative_path,
    resolve_inside,
)
from tests.conftest import make_repo, write


def _source(path: str, text: str, kind: str = "payload") -> SourceFile:
    category = path.split("/", maxsplit=1)[0] if "/" in path else "project"
    return SourceFile(
        path=path,
        category=category,
        kind=kind,
        size=len(text),
        sha256=sha256_text(text),
        text=text,
        decode_errors=False,
    )


# ---------------------------------------------------------------- parser
def test_payload_chunks_keep_exact_line_ranges() -> None:
    src = _source("SQL-Injection/p.txt", "# Alpha\n' OR 1=1--\n\n# Beta\nx\ny\n")
    chunks = chunk_file(src)
    assert [c.section for c in chunks] == ["Alpha", "Beta"]
    assert (chunks[0].line_start, chunks[0].line_end) == (1, 2)
    assert (chunks[1].line_start, chunks[1].line_end) == (4, 6)
    assert chunks[0].entry_count == 1 and chunks[1].entry_count == 2


def test_hash_prefixed_payload_is_an_entry_not_a_heading() -> None:
    # Same rule as scripts/check_duplicates.py: '#foo' is a payload line.
    assert is_payload_entry("#foo")
    assert is_payload_comment("# heading")
    assert not is_payload_comment("#foo")
    assert count_payload_entries("# h\n#foo\n\n# g\nbar\n") == 2


def test_markdown_chunks_ignore_headings_inside_code_fences() -> None:
    text = "# Title\n\nintro\n\n## Real\n\n```\n# not a heading\n```\n\n## Next\nbody\n"
    chunks = chunk_file(_source("X/README.md", text, kind="readme"))
    sections = [c.section for c in chunks]
    assert "not a heading" not in sections
    assert "Real" in sections and "Next" in sections


def test_file_title_prefers_first_heading() -> None:
    assert file_title(_source("A/x.txt", "# Hello World\nentry\n")) == "Hello World"
    assert file_title(_source("A/readme.md", "# Heading\n", kind="readme")) == "Heading"


def test_crlf_is_normalized_and_hashes_are_stable(tmp_path: Path) -> None:
    text, errors = decode_text(b"# A\r\npayload\r\n")
    assert text == "# A\npayload\n" and errors is False
    assert sha256_text(text) == sha256_text("# A\npayload\n")


def test_oversized_sections_are_split_and_ids_stay_unique() -> None:
    body = "\n".join(f"entry{i}" for i in range(500))
    chunks = chunk_file(_source("A/big.txt", "# Big\n" + body + "\n"))
    assert len(chunks) > 1
    assert len({c.doc_id for c in chunks}) == len(chunks)
    assert sum(c.entry_count for c in chunks) == 500


def test_duplicate_headings_get_distinct_ids() -> None:
    chunks = chunk_file(_source("A/d.txt", "# Same\na\n# Same\nb\n"))
    assert len({c.doc_id for c in chunks}) == 2


def test_slugify_handles_unicode_and_empty() -> None:
    assert slugify("Cross-Site Scripting (XSS)") == "cross-site-scripting-xss"
    assert slugify("!!!") == "section"


# ---------------------------------------------------------------- classify
@pytest.mark.parametrize(
    ("rel", "expected"),
    [
        ("README.md", ("project", "project_doc")),
        ("CHANGELOG.md", ("project", "changelog")),
        ("RELEASE_NOTES_v1.md", ("project", "release_notes")),
        ("XSS/README.md", ("XSS", "readme")),
        ("XSS/payloads.txt", ("XSS", "payload")),
        ("XSS/notes.md", ("XSS", "category_doc")),
    ],
)
def test_classify(rel: str, expected: tuple[str, str]) -> None:
    assert classify(rel) == expected


# ---------------------------------------------------------------- scanner
def test_scanner_excludes_secrets_binaries_and_tooling(repo: Path) -> None:
    result = scan_repository(repo, max_file_bytes=1024 * 1024)
    paths = {f.path for f in result.files}
    assert "SQL-Injection/sql-payloads.txt" in paths
    assert "SQL-Injection/.env" not in paths
    assert "SQL-Injection/id_rsa" not in paths
    assert "SQL-Injection/binary.txt" not in paths
    assert not any(p.startswith(("scripts/", "mcp/")) for p in paths)
    assert result.skipped["binary"] >= 1


def test_scanner_enforces_size_limit(repo: Path) -> None:
    result = scan_repository(repo, max_file_bytes=20)
    assert result.skipped["too_large"] > 0


def test_scanner_reports_case_collisions(repo: Path) -> None:
    write(repo / "XSS" / "Dup.txt", "# a\n")
    write(repo / "XSS" / "dup.txt", "# b\n")
    if len(list((repo / "XSS").glob("[Dd]up.txt"))) < 2:
        pytest.skip("case-insensitive filesystem: two names cannot coexist here")
    result = scan_repository(repo, max_file_bytes=1024 * 1024)
    assert result.case_collisions


def test_scanner_reads_crlf_and_unicode_names(repo: Path) -> None:
    result = scan_repository(repo, max_file_bytes=1024 * 1024)
    by_path = {f.path: f for f in result.files}
    assert "XSS/xss-payloads.txt" in by_path
    assert "\r" not in by_path["XSS/xss-payloads.txt"].text
    assert "Café Injection/unicode-payloads.txt" in by_path


def test_secret_name_patterns() -> None:
    for name in (".env", ".env.local", "server.pem", "id_ed25519", "credentials.json"):
        assert looks_like_secret_file(name), name
    assert not looks_like_secret_file("sql-payloads.txt")


def test_corpus_fingerprint_is_order_independent() -> None:
    a = corpus_fingerprint([("a", "1"), ("b", "2")])
    b = corpus_fingerprint([("b", "2"), ("a", "1")])
    assert a == b
    assert a != corpus_fingerprint([("a", "1"), ("b", "3")])


# ---------------------------------------------------------------- path security
@pytest.mark.parametrize(
    "raw",
    [
        "",
        "/etc/passwd",
        "\\\\server\\share\\x",
        "C:/Windows/win.ini",
        "C:\\Windows\\win.ini",
        "../secret",
        "a/../../b",
        "file.txt:hidden",
        "CON.txt",
        "name.",
        "trailing /space ",
        "bad\x00name",
        "x" * 600,
    ],
)
def test_unsafe_relative_paths_are_rejected(raw: str) -> None:
    from owasp_hunting_mcp.exceptions import PathSecurityError

    with pytest.raises(PathSecurityError):
        normalize_relative_path(raw)


def test_relative_path_normalization_accepts_windows_separators() -> None:
    assert normalize_relative_path("XSS\\README.md") == "XSS/README.md"
    assert normalize_relative_path("./XSS/./README.md") == "XSS/README.md"


def test_symlinks_are_refused(repo: Path, tmp_path: Path) -> None:
    from owasp_hunting_mcp.exceptions import PathSecurityError

    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    link = repo / "XSS" / "link.txt"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation requires privileges on this platform")
    with pytest.raises(PathSecurityError):
        resolve_inside(repo, "XSS/link.txt")
    result = scan_repository(repo, max_file_bytes=1024 * 1024)
    assert "XSS/link.txt" not in {f.path for f in result.files}


def test_resolve_inside_accepts_real_files(repo: Path) -> None:
    assert resolve_inside(repo, "XSS/README.md") == (repo / "XSS" / "README.md").resolve()


def test_make_repo_is_a_fixture_sanity_check(repo: Path) -> None:
    assert (repo / "VERSION").read_text(encoding="utf-8").strip() == "1.0.0"
    again = make_repo(repo.parent / "second")
    assert (again / "XSS" / "README.md").is_file()


def test_level_three_headings_keep_their_parent_section() -> None:
    """Regression: '## Remediation' followed by numbered '### 1. ...' items lost the word
    'Remediation', so the remediation lookup could not find the section."""
    text = (
        "# Timing Attacks\n\n"
        "## Description\nAn overview.\n\n"
        "## Remediation\n\n"
        "### 1. **Constant-Time Operations**\nUse constant-time comparison.\n\n"
        "### 2. **Rate Limiting**\nLimit attempts.\n\n"
        "## References\nSee sources.\n"
    )
    chunks = chunk_file(_source("Timing-Attacks/README.md", text, kind="readme"))
    sections = [c.section for c in chunks]
    assert "Remediation > 1. **Constant-Time Operations**" in sections
    assert "Remediation > 2. **Rate Limiting**" in sections
    assert "References" in sections
    assert "Description" in sections
