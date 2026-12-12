"""End-to-end MCP protocol tests: the real server process, the official SDK client, STDIO."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import anyio
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from owasp_hunting_mcp.constants import INDEX_SCHEMA_VERSION

EXPECTED_TOOLS = {
    "list_categories",
    "get_category",
    "search_security_docs",
    "get_document",
    "get_references",
    "get_remediation_guidance",
    "get_security_checklist",
    "get_related_categories",
    "get_owasp_mapping",
    "get_cwe_mapping",
    "get_repository_info",
    "get_index_status",
    "get_statistics",
    "health_check",
    "get_server_version",
}
EXPECTED_PROMPTS = {
    "security_code_review",
    "secure_architecture_review",
    "remediation_planning",
    "security_regression_testing",
    "security_documentation_review",
    "authorized_assessment_planning",
    "vulnerability_report_review",
    "threat_modeling",
}
PKG_SRC = str(Path(__file__).resolve().parents[2] / "src")


def _params(
    repo: Path, index: Path, cache: Path, extra: list[str] | None = None
) -> StdioServerParameters:
    args = [
        "-m",
        "owasp_hunting_mcp",
        "serve",
        "--repo",
        str(repo),
        "--index-dir",
        str(index),
        "--cache-dir",
        str(cache),
    ]
    return StdioServerParameters(
        command=sys.executable,
        args=[*args, *(extra or [])],
        env={**os.environ, "PYTHONPATH": PKG_SRC, "PYTHONUTF8": "1"},
    )


def _ok(result: Any) -> dict[str, Any]:
    assert not result.is_error, result
    return result.structured_content


@pytest.fixture()
def indexed(settings, paths, built):  # type: ignore[no-untyped-def]
    return paths


def test_full_protocol_session(indexed, settings) -> None:  # type: ignore[no-untyped-def]
    params = _params(indexed.repository, indexed.index_root, indexed.cache)

    async def session() -> None:
        async with stdio_client(params) as (read, write), ClientSession(read, write) as client:
            init = await client.initialize()
            assert init.server_info.name == "owasp-hunting"
            assert init.capabilities.tools is not None
            assert init.capabilities.resources is not None
            assert init.capabilities.prompts is not None

            tools = await client.list_tools()
            assert {t.name for t in tools.tools} == EXPECTED_TOOLS
            for tool in tools.tools:
                assert tool.annotations is not None
                assert tool.annotations.read_only_hint is True
                assert tool.annotations.destructive_hint is False
                assert tool.output_schema is not None

            search = _ok(
                await client.call_tool(
                    "search_security_docs",
                    {"query": "time based blind sql injection", "limit": 3},
                )
            )
            assert search["status"] == "success"
            assert search["data"]["results"][0]["source"]["path"].startswith("SQL-Injection/")
            assert search["metadata"]["search_time_ms"] >= 0
            assert search["metadata"]["index_version"]

            again = _ok(
                await client.call_tool(
                    "search_security_docs",
                    {"query": "time based blind sql injection", "limit": 3},
                )
            )
            assert again["metadata"]["cache_hit"] is True

            category = _ok(await client.call_tool("get_category", {"category": "XSS"}))
            assert category["data"]["summary"]["name"] == "XSS"
            checklist = _ok(
                await client.call_tool("get_security_checklist", {"category": "SQL-Injection"})
            )
            assert checklist["data"]["items"]
            cwe = _ok(await client.call_tool("get_cwe_mapping", {"category": "SQL-Injection"}))
            assert {i["identifier"] for i in cwe["data"]["items"]} == {"CWE-89"}
            owasp = _ok(await client.call_tool("get_owasp_mapping", {"category": "SQL-Injection"}))
            assert owasp["data"]["items"]
            related = _ok(await client.call_tool("get_related_categories", {"category": "XSS"}))
            assert related["data"]["related"]
            refs = _ok(await client.call_tool("get_references", {"category": "SQL-Injection"}))
            assert refs["data"]["total"] == 3
            remediation = _ok(
                await client.call_tool("get_remediation_guidance", {"category": "SQL-Injection"})
            )
            assert remediation["data"]["found"] is True
            listing = _ok(await client.call_tool("list_categories", {"limit": 2}))
            assert listing["data"]["total"] == 3
            repo_info = _ok(await client.call_tool("get_repository_info", {}))
            assert repo_info["data"]["repository"] == "OWASP/OWASP-Hunting"
            status = _ok(await client.call_tool("get_index_status", {}))
            assert status["data"]["state"] == "ready"
            stats = _ok(await client.call_tool("get_statistics", {}))
            assert stats["data"]["categories"] == 3
            health = _ok(await client.call_tool("health_check", {}))
            assert health["data"]["status"] == "ready"
            version = _ok(await client.call_tool("get_server_version", {}))
            assert version["data"]["index_schema_version"] == INDEX_SCHEMA_VERSION

            # Errors are structured, not protocol faults.
            missing = _ok(
                await client.call_tool("get_document", {"document_id": "../../etc/passwd"})
            )
            assert missing["status"] == "error" and missing["error"]["code"] == "not_found"
            bad_mode = _ok(
                await client.call_tool("search_security_docs", {"query": "x", "mode": "oracle"})
            )
            assert bad_mode["error"]["code"] == "invalid_request"

            resources = await client.list_resources()
            uris = {str(r.uri) for r in resources.resources}
            assert {
                "owasp-hunting://categories",
                "owasp-hunting://metadata",
                "owasp-hunting://statistics",
                "owasp-hunting://version",
                "owasp-hunting://references",
            } <= uris
            templates = await client.list_resource_templates()
            assert {t.uri_template for t in templates.resource_templates} == {
                "owasp-hunting://category/{category}",
                "owasp-hunting://document/{document_id}",
            }
            version_resource = await client.read_resource("owasp-hunting://version")
            assert "owasp-hunting" in version_resource.contents[0].text
            category_resource = await client.read_resource("owasp-hunting://category/XSS")
            assert '"name":"XSS"' in category_resource.contents[0].text

            prompts = await client.list_prompts()
            assert {p.name for p in prompts.prompts} == EXPECTED_PROMPTS
            prompt = await client.get_prompt("threat_modeling", {"system": "payments API"})
            text = prompt.messages[0].content.text
            assert "payments API" in text and "Boundaries:" in text

    anyio.run(session)


def test_server_without_index_reports_degraded_health(settings, paths) -> None:  # type: ignore[no-untyped-def]
    params = _params(paths.repository, paths.index_root, paths.cache)

    async def session() -> None:
        async with stdio_client(params) as (read, write), ClientSession(read, write) as client:
            await client.initialize()
            health = _ok(await client.call_tool("health_check", {}))
            assert health["data"]["status"] == "degraded"
            search = _ok(await client.call_tool("search_security_docs", {"query": "sql"}))
            assert search["status"] == "error"
            assert search["error"]["code"] == "index_error"
            assert "owasp-hunting-mcp index build" in search["error"]["message"]

    anyio.run(session)


def test_unknown_tool_and_resource_are_protocol_errors(indexed) -> None:  # type: ignore[no-untyped-def]
    params = _params(indexed.repository, indexed.index_root, indexed.cache)

    async def session() -> None:
        async with stdio_client(params) as (read, write), ClientSession(read, write) as client:
            await client.initialize()
            result = await client.call_tool("shell_exec", {"cmd": "id"})
            assert result.is_error is True
            with pytest.raises(Exception):  # noqa: B017 - unknown resource is an error response
                await client.read_resource("file:///etc/passwd")

    anyio.run(session)


def test_document_resource_round_trip(indexed) -> None:  # type: ignore[no-untyped-def]
    params = _params(indexed.repository, indexed.index_root, indexed.cache)

    async def session() -> None:
        async with stdio_client(params) as (read, write), ClientSession(read, write) as client:
            await client.initialize()
            search = _ok(
                await client.call_tool(
                    "search_security_docs",
                    {"query": "time based blind", "category": "SQL-Injection", "limit": 1},
                )
            )
            doc_id = search["data"]["results"][0]["id"]
            from urllib.parse import quote

            resource = await client.read_resource(
                f"owasp-hunting://document/{quote(doc_id, safe='')}"
            )
            assert doc_id.split("#")[0] in resource.contents[0].text

    anyio.run(session)
