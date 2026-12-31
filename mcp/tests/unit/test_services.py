from __future__ import annotations

import pytest

from owasp_hunting_mcp.constants import INDEX_SCHEMA_VERSION
from owasp_hunting_mcp.exceptions import InvalidRequestError, NotFoundError
from owasp_hunting_mcp.ingestion.parser import Chunk
from owasp_hunting_mcp.prompts import PROMPTS
from owasp_hunting_mcp.services import _BULLET, HuntingService, server_version


@pytest.fixture()
def service(settings, paths, built):  # type: ignore[no-untyped-def]
    svc = HuntingService(settings, paths)
    assert svc.open()
    yield svc
    svc.close()


def test_open_without_index_is_not_an_exception(settings, paths) -> None:  # type: ignore[no-untyped-def]
    svc = HuntingService(settings, paths)
    assert svc.open() is False
    health = svc.health()
    assert health.status == "degraded" and health.index_loaded is False
    status = svc.get_index_status()
    assert status.state == "no_index"


def test_list_categories_is_paginated(service: HuntingService) -> None:
    page = service.list_categories(limit=1, offset=0)
    assert page.total == 3
    assert len(page.categories) == 1
    assert page.next_offset == 1
    last = service.list_categories(limit=10, offset=2)
    assert last.next_offset is None


def test_list_categories_validates_bounds(service: HuntingService) -> None:
    with pytest.raises(InvalidRequestError):
        service.list_categories(limit=0)
    with pytest.raises(InvalidRequestError):
        service.list_categories(limit=500)


def test_get_category_returns_provenance(service: HuntingService) -> None:
    detail = service.get_category("SQL-Injection")
    assert detail.summary.name == "SQL-Injection"
    assert detail.attack_vectors == ["Boolean based blind injection", "Time based blind injection"]
    assert detail.source is not None
    assert detail.source.path == "SQL-Injection/README.md"
    assert detail.source.line_start and detail.source.line_end


def test_unknown_category_is_not_found(service: HuntingService) -> None:
    with pytest.raises(NotFoundError):
        service.get_category("Does-Not-Exist")


def test_search_returns_source_attributed_hits(service: HuntingService) -> None:
    data, hit, elapsed, _warnings, version = service.search(
        "time based blind sql injection",
        mode="hybrid",
        category=None,
        kind=None,
        limit=3,
        offset=0,
    )
    assert data.results
    top = data.results[0]
    assert top.category == "SQL-Injection"
    assert top.source.path.startswith("SQL-Injection/")
    assert top.source.line_start is not None
    assert hit is False and elapsed >= 0 and version


def test_search_cache_hit_on_repeat(service: HuntingService) -> None:
    args = {"mode": "lexical", "category": None, "kind": None, "limit": 3, "offset": 0}
    first = service.search("cross site scripting", **args)
    second = service.search("cross site scripting", **args)
    assert first[1] is False and second[1] is True
    assert first[0] == second[0]


def test_search_rejects_bad_input(service: HuntingService) -> None:
    with pytest.raises(InvalidRequestError):
        service.search("", mode=None, category=None, kind=None, limit=None, offset=0)
    with pytest.raises(InvalidRequestError):
        service.search("x", mode="bogus", category=None, kind=None, limit=None, offset=0)
    with pytest.raises(InvalidRequestError):
        service.search("x", mode=None, category="Nope", kind=None, limit=None, offset=0)


def test_get_document_round_trip_and_errors(service: HuntingService) -> None:
    data, *_ = service.search(
        "time based", mode="lexical", category="SQL-Injection", kind=None, limit=1, offset=0
    )
    doc_id = data.results[0].id
    doc = service.get_document(doc_id)
    assert doc.id == doc_id and doc.source.path.startswith("SQL-Injection/")
    with pytest.raises(NotFoundError):
        service.get_document("SQL-Injection/missing.txt#nope")
    with pytest.raises(InvalidRequestError):
        service.get_document("x" * 301)
    with pytest.raises(InvalidRequestError):
        service.get_document("bad\x01id")


def test_document_text_is_bounded(service: HuntingService, settings) -> None:  # type: ignore[no-untyped-def]
    data, *_ = service.search("sql", mode="lexical", category=None, kind=None, limit=1, offset=0)
    doc = service.get_document(data.results[0].id, max_chars=80)
    assert len(doc.text) <= 80


def test_references_and_missing_references(service: HuntingService) -> None:
    refs = service.get_references("SQL-Injection")
    assert refs.total == 3 and refs.references[0].url.startswith("https://cwe.mitre.org")
    assert refs.note is None


def test_remediation_guidance_found_and_absent(service: HuntingService) -> None:
    found = service.get_remediation_guidance("SQL-Injection", limit=5)
    assert found.found and found.items
    assert "Remediation" in found.items[0].section
    absent = service.get_remediation_guidance("XSS")
    assert absent.found is False and "checklist" in absent.note


def test_checklist_comes_from_testing_approach(service: HuntingService) -> None:
    checklist = service.get_security_checklist("SQL-Injection")
    assert checklist.items[0].startswith("Confirm every query")
    assert len(checklist.items) == 3
    assert checklist.source is not None


def test_checklist_is_empty_when_undocumented(service: HuntingService) -> None:
    checklist = service.get_security_checklist("Café Injection")
    assert checklist.items == [] and checklist.source is None


def test_related_categories_from_links_and_cwe(service: HuntingService) -> None:
    related = service.get_related_categories("XSS")
    names = {r.category for r in related.related}
    assert "SQL-Injection" in names
    reasons = " ".join(r.reason for r in related.related)
    assert "linked" in reasons


def test_owasp_mapping_only_returns_explicit_identifiers(service: HuntingService) -> None:
    mapping = service.get_owasp_mapping("SQL-Injection")
    identifiers = {item.identifier for item in mapping.items}
    assert any("A03:2021" in i for i in identifiers)
    assert "written explicitly" in mapping.note
    assert service.get_owasp_mapping("XSS").items == []


def test_cwe_mapping_is_explicit_only(service: HuntingService) -> None:
    mapping = service.get_cwe_mapping("SQL-Injection")
    ids = {item.identifier for item in mapping.items}
    assert ids == {"CWE-89"}
    labels = {item.label for item in mapping.items}
    assert any("Improper Neutralization" in label for label in labels)
    assert service.get_cwe_mapping("Café Injection").items == []


def test_repository_info_and_index_status(service: HuntingService) -> None:
    info = service.get_repository_info()
    assert info.repository == "OWASP/OWASP-Hunting"
    assert info.version == "1.0.0"
    assert info.license == "MIT License"
    status = service.get_index_status()
    assert status.state == "ready" and status.documents > 0
    assert "lexical" in status.backends


def test_statistics_and_health(service: HuntingService) -> None:
    stats = service.get_statistics()
    assert stats.categories == 3
    assert stats.documents_by_kind.get("payload", 0) > 0
    health = service.health()
    assert health.status == "ready" and health.index_loaded


def test_server_version_fields() -> None:
    info = server_version()
    assert info.server == "owasp-hunting-mcp"
    assert info.index_schema_version == INDEX_SCHEMA_VERSION
    assert info.sdk.startswith("2.")


@pytest.mark.parametrize("name", sorted(PROMPTS))
def test_prompts_state_boundaries_and_never_request_secrets(name: str) -> None:
    text = PROMPTS[name]("example")
    assert "Boundaries:" in text
    assert "Do not request, store or echo secrets" in text
    assert "authorized" in text.lower()
    assert "ignore" not in text.lower()


@pytest.mark.parametrize(
    ("line", "item"),
    [
        (
            "- Confirm every query uses bound parameters",
            "Confirm every query uses bound parameters",
        ),
        ("* Encode output by context", "Encode output by context"),
        ("+ Check the Vary header", "Check the Vary header"),
        (
            "1. Send requests with various `Origin` headers",
            "Send requests with various `Origin` headers",
        ),
        (
            "10. Verify if smuggled requests affect later ones",
            "Verify if smuggled requests affect later ones",
        ),
        ("  2) Test with `alg: none` in header", "Test with `alg: none` in header"),
    ],
)
def test_checklist_items_include_ordered_and_unordered_lists(line: str, item: str) -> None:
    match = _BULLET.match(line)
    assert match is not None and match.group(1) == item


@pytest.mark.parametrize(
    "line",
    [
        "Submit malicious SQL syntax in input fields.",
        "2026. A year",
        "-no-space",
        "1.5 is a number",
    ],
)
def test_checklist_ignores_prose_lines(line: str) -> None:
    assert _BULLET.match(line) is None


def _readme_chunk(text: str) -> Chunk:
    return Chunk(
        doc_id="Example/README.md#references",
        path="Example/README.md",
        category="Example",
        kind="readme",
        title="Example",
        section="References",
        line_start=40,
        line_end=40 + text.count("\n"),
        text=text,
        content_hash="",
        entry_count=0,
    )


@pytest.mark.parametrize(
    ("line", "identifiers"),
    [
        (
            "- [OWASP Top 10:2021 A03:2021 Injection](https://owasp.org/Top10/A03_2021-Injection/)",
            ["OWASP Top 10:2021 A03:2021 Injection", "A03:2021"],
        ),
        (
            "- [OWASP Testing Guide WSTG-INJT-06: Command Injection](https://owasp.org/x)",
            ["OWASP Testing Guide WSTG-INJT-06: Command Injection", "WSTG-INJT-06"],
        ),
        ("- [OWASP Testing Guide v4](https://owasp.org/x)", ["OWASP Testing Guide v4"]),
        ("See WSTG-INJT-05 for the test case.", ["WSTG-INJT-05"]),
        ("Mapped to A01:2021 and A01:2021 again.", ["A01:2021"]),
    ],
)
def test_owasp_items_return_exact_ids_on_their_own(line: str, identifiers: list[str]) -> None:
    items = HuntingService._owasp_items(_readme_chunk(line))
    assert [identifier for identifier, _, _ in items] == identifiers
    assert all(line_no == 40 for _, _, line_no in items)


def test_owasp_items_keep_line_numbers_per_line() -> None:
    text = "Intro line.\nSee WSTG-ATHN-04.\n\n- [OWASP Top 10 2021](https://owasp.org/Top10/)"
    items = HuntingService._owasp_items(_readme_chunk(text))
    assert [(identifier, line_no) for identifier, _, line_no in items] == [
        ("WSTG-ATHN-04", 41),
        ("OWASP Top 10 2021", 43),
    ]
