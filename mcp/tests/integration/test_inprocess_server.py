"""In-process MCP tests: the real server object over the SDK's in-memory transport.

These complement the STDIO subprocess tests and let coverage measure the server module.
"""

from __future__ import annotations

from typing import Any

import anyio
import pytest
from mcp import ClientSession
from mcp.client._memory import InMemoryTransport

from owasp_hunting_mcp.server import ServerContext, _trim_to_budget, build_server, run_guarded
from owasp_hunting_mcp.services import HuntingService


def _data(result: Any) -> dict[str, Any]:
    assert not result.is_error, result
    return result.structured_content


@pytest.fixture()
def ctx(settings, paths, built):  # type: ignore[no-untyped-def]
    context = ServerContext(settings, paths)
    assert context.service.open()
    yield context
    context.service.close()


def test_tools_search_and_errors_in_process(ctx: ServerContext) -> None:
    server = build_server(ctx)

    async def run() -> None:
        async with InMemoryTransport(server) as streams, ClientSession(*streams) as client:
            await client.initialize()
            tools = await client.list_tools()
            assert len(tools.tools) == 15
            search = _data(
                await client.call_tool(
                    "search_security_docs",
                    {"query": "xss payload", "mode": "lexical", "limit": 2},
                )
            )
            assert search["status"] == "success"
            assert search["metadata"]["search_time_ms"] is not None
            assert search["metadata"]["index_version"]
            fallback = _data(
                await client.call_tool(
                    "search_security_docs",
                    {"query": "cookie session", "mode": "semantic", "limit": 2},
                )
            )
            assert fallback["data"]["requested_mode"] == "semantic"
            nxt = _data(
                await client.call_tool(
                    "search_security_docs", {"query": "sql", "limit": 1, "offset": 1}
                )
            )
            assert nxt["status"] == "success"
            bad = _data(
                await client.call_tool("search_security_docs", {"query": "x", "limit": 9999})
            )
            assert bad["error"]["code"] == "invalid_request"
            doc = _data(await client.call_tool("get_document", {"document_id": "nope#nope"}))
            assert doc["error"]["code"] == "not_found"
            cat = _data(await client.call_tool("get_category", {"category": "Missing"}))
            assert cat["error"]["code"] == "not_found"
            refs = _data(await client.call_tool("get_references", {"category": "SQL-Injection"}))
            assert refs["data"]["total"] == 3
            owasp = _data(
                await client.call_tool("get_owasp_mapping", {"category": "SQL-Injection"})
            )
            assert owasp["data"]["items"]
            cwe = _data(await client.call_tool("get_cwe_mapping", {"category": "SQL-Injection"}))
            assert cwe["data"]["items"]
            rel = _data(
                await client.call_tool("get_related_categories", {"category": "XSS", "limit": 5})
            )
            assert rel["data"]["related"]
            guide = _data(
                await client.call_tool("get_remediation_guidance", {"category": "XSS", "limit": 99})
            )
            assert guide["status"] == "error"
            cl = _data(await client.call_tool("get_security_checklist", {"category": "XSS"}))
            assert cl["data"]["items"]
            stats = _data(await client.call_tool("get_statistics", {}))
            assert stats["data"]["documents"] > 0
            status = _data(await client.call_tool("get_index_status", {}))
            assert status["data"]["state"] == "ready"
            repo_info = _data(await client.call_tool("get_repository_info", {}))
            assert repo_info["data"]["version"] == "1.0.0"
            page = _data(await client.call_tool("list_categories", {"limit": 1, "offset": 1}))
            assert page["data"]["categories"][0]["name"]
            health = _data(await client.call_tool("health_check", {}))
            assert health["data"]["status"] == "ready"
            version = _data(await client.call_tool("get_server_version", {}))
            assert version["data"]["server"] == "owasp-hunting-mcp"

    anyio.run(run)


def test_resources_and_prompts_in_process(ctx: ServerContext) -> None:
    server = build_server(ctx)

    async def run() -> None:
        async with InMemoryTransport(server) as streams, ClientSession(*streams) as client:
            await client.initialize()
            cats = await client.read_resource("owasp-hunting://categories")
            assert "SQL-Injection" in cats.contents[0].text
            refs = await client.read_resource("owasp-hunting://references")
            assert "SQL-Injection" in refs.contents[0].text
            meta = await client.read_resource("owasp-hunting://metadata")
            assert "OWASP/OWASP-Hunting" in meta.contents[0].text
            stats = await client.read_resource("owasp-hunting://statistics")
            assert "documents" in stats.contents[0].text
            detail = await client.read_resource("owasp-hunting://category/SQL-Injection")
            assert "SQL-Injection" in detail.contents[0].text
            missing = await client.read_resource("owasp-hunting://category/Nope")
            assert "not_found" in missing.contents[0].text
            prompts = await client.list_prompts()
            assert len(prompts.prompts) == 8
            review = await client.get_prompt("security_code_review", {"component": "login"})
            assert "login" in review.messages[0].content.text

    anyio.run(run)


def test_timeout_and_internal_errors_are_envelopes(settings, paths, built) -> None:  # type: ignore[no-untyped-def]
    ctx = ServerContext(settings.model_copy(update={"request_timeout_s": 0.05}), paths)
    ctx.timeout = 0.05

    def slow() -> None:
        import time

        time.sleep(0.5)

    def broken() -> None:
        raise ValueError("secret internal detail")

    from owasp_hunting_mcp.models.response import Health

    timed = anyio.run(lambda: run_guarded(ctx, Health, slow))
    assert timed.status == "error" and timed.error is not None and timed.error.code == "timeout"
    crashed = anyio.run(lambda: run_guarded(ctx, Health, broken))
    assert crashed.error is not None and crashed.error.code == "internal_error"
    assert "secret internal detail" not in crashed.model_dump_json()


def test_trim_keeps_envelope_valid_and_marks_truncation(ctx: ServerContext) -> None:
    from owasp_hunting_mcp.models.response import CategoryPage, Envelope, Metadata

    page = ctx.service.list_categories(limit=60, offset=0)
    env = Envelope[CategoryPage](status="success", data=page, metadata=Metadata())
    trimmed = _trim_to_budget(env, 800)
    assert trimmed.metadata.truncated is True
    assert trimmed.data is not None
    assert len(trimmed.data.categories) < len(page.categories)
    assert trimmed.warnings


def test_service_is_reusable_after_close(settings, paths, built) -> None:  # type: ignore[no-untyped-def]
    svc = HuntingService(settings, paths)
    assert svc.open()
    svc.close()
    assert svc.open()
    assert svc.current_version() is not None
    svc.close()
