# OWASP Hunting v1.0.4

Released 2026-12-12. This release ships the **OWASP Hunting MCP server** as the PyPI package [`owasp-hunting` 1.0.4](https://pypi.org/project/owasp-hunting/1.0.4/). The payload collection is unchanged from [v1.0.3](https://github.com/OWASP/OWASP-Hunting/releases/tag/v1.0.3).

For the short, versioned list of changes see [CHANGELOG.md](CHANGELOG.md); package-level details are in [mcp/CHANGELOG.md](mcp/CHANGELOG.md).

## Highlights

- **An MCP server for AI agents.** `pip install owasp-hunting` installs `owasp-hunting-mcp`, a local Model Context Protocol server that lets AI agents and developer tools search this collection. Every result carries its source: the file and the exact line range.
- **A corrected PyPI listing.** The 1.0.3 page on PyPI still described the project as a draft. 1.0.4 replaces it with an accurate description, and the package is classified Beta.
- **The same version on GitHub and PyPI.** The package is released from this repository by a gated workflow, so the GitHub release and the PyPI version match.
- **CI on three operating systems.** The MCP package is tested on Ubuntu, Windows and macOS with Python 3.11, 3.12 and 3.13.

## MCP server

- 15 tools, 7 resources and 8 prompts over STDIO, built on the official Python MCP SDK. All tools are annotated read-only.
- Hybrid retrieval: SQLite FTS5 BM25, character n-grams, exact identifier and path matching, and LSA, fused with reciprocal rank fusion. An optional local neural embedder and reranker is available through `models provision`.
- A result must be supported by a precise signal, so character overlap alone never produces a hit.
- Versioned, checksummed index snapshots with atomic activation, incremental updates and recovery from stale lock files.
- Runs locally. It does not execute payloads, scan networks or write to the repository, and it needs no network access for search.
- Command line: `serve`, `index build|update|verify|status`, `categories`, `search`, `doctor`, `benchmark`, `models list|verify|provision`.

```bash
pip install owasp-hunting
owasp-hunting-mcp index build --repo /path/to/OWASP-Hunting
owasp-hunting-mcp serve --repo /path/to/OWASP-Hunting
```

Setup for Claude Code, Codex, OpenCode, Claude Desktop, Cursor, VS Code and MCP Inspector is in [mcp/docs/clients.md](mcp/docs/clients.md).

## Fixes

- Index lock files left by a crashed process are recovered when the owning process is gone.
- Tracked repository files that are missing from the working tree are reported by name instead of being skipped silently.
- `--log-level DEBUG` shows tracebacks, `benchmark` exits non-zero when there is no index, `--json` errors are JSON, and `OWASP_HUNTING_OFFLINE` is enforced for model provisioning.
- `max_response_bytes` is measured on the JSON that the client actually receives.
- `doctor` no longer fails on platforms other than Windows and Linux.
- Type checking passes on every supported platform and Python version.

## Security

- `orjson` (four advisories, no fixed release) was replaced with the standard library. A dependency audit of the 41 locked runtime dependencies reports no known vulnerabilities.
- Git references containing `..` are rejected. Repository paths are confined to the checkout.
- Retrieved documentation is returned as untrusted data.

## Packaging and automation

- `owasp-hunting` 1.0.4 on PyPI: wheel SHA-256 `62658d628872baeb486d9427880c78be02be0f5c6b32fddb5a1d482238dbb91a`, sdist SHA-256 `653840973ed633741fd9d689262be2f527182ef999dbed2d21dd8f35dcfd3959`.
- `mcp-ci.yml` runs lint, format, type checks, tests with a 90% coverage gate and a build. `mcp-release.yml` builds and validates the package and uploads to PyPI only after a maintainer approves the `pypi` environment. It uses PyPI Trusted Publishing, so no token is stored. See [mcp/docs/releasing.md](mcp/docs/releasing.md).

## Known limitations

- Linux and macOS performance has not been benchmarked; the published figures are from Windows 11.
- Retrieval does not correct typos, and some queries (for example IDOR and XSRF phrasing) miss relevant documents.
- Remediation guidance exists for only some categories; remaining categories are tracked in the remediation issues.
- The CLI and index format may change between minor releases while the package is Beta.
- Container images are planned as a separate distribution and are not part of this release.

## Pull requests

| Change | Pull request |
|---|---|
| Start the OWASP Hunting MCP server | #180 |
| Improve Python package reliability and release readiness | #277 |
| Add MCP CI and a gated PyPI release workflow | #279 |
| Make type checking pass on every platform and Python version | #280 |
| Treat the doctor OS check as advisory outside Windows and Linux | #281 |

## Contributors

- **@0x5t4l1n**: the MCP server, packaging, CI, release workflow and documentation.
- **@Rishini-Dharan**: review of the MCP server pull request (#180).

**Full changelog:** [v1.0.3...v1.0.4](https://github.com/OWASP/OWASP-Hunting/compare/v1.0.3...v1.0.4)
