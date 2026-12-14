# OWASP Hunting MCP

[![PyPI](https://img.shields.io/pypi/v/owasp-hunting.svg)](https://pypi.org/project/owasp-hunting/)
[![Python](https://img.shields.io/pypi/pyversions/owasp-hunting.svg)](https://pypi.org/project/owasp-hunting/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

`owasp-hunting-mcp` is a local [Model Context Protocol](https://modelcontextprotocol.io/)
server for the [OWASP Hunting](https://github.com/OWASP/OWASP-Hunting) collection. It gives AI
agents and developer tools structured, source-attributed search over the payloads and
documentation in that repository.

- **Offline.** The server does not execute payloads, scan networks, fetch URLs, or write to the repository.
- **Source-attributed.** Every result carries the repository path and line range it came from.
- **Local.** It runs on the CPU with no external services. An optional neural ranker needs an explicit, checksummed model download.
- **Safe by default.** Repository content is treated as untrusted data, and the index is verified before use.

## Quick start

1. Install the package from PyPI:

   ```bash
   pip install owasp-hunting
   ```

2. Get a checkout of the OWASP Hunting repository and build the local index:

   ```bash
   git clone https://github.com/OWASP/OWASP-Hunting.git
   owasp-hunting-mcp index build --repo ./OWASP-Hunting
   ```

3. Check the environment:

   ```bash
   owasp-hunting-mcp doctor --repo ./OWASP-Hunting
   ```

4. Connect a client. Ready-to-edit configuration files for Claude Code, Codex, OpenCode and VS Code are in [examples/](examples/README.md). For example, Codex:

   ```bash
   codex mcp add owasp-hunting -- owasp-hunting-mcp serve --repo /path/to/OWASP-Hunting
   ```

Installation details, including Windows paths and the `uv` alternative, are in [docs/installation.md](docs/installation.md).

## What it provides

| Kind | Count | Examples |
|---|---|---|
| Tools | 15 | `search_security_docs`, `get_category`, `get_document`, `get_remediation_guidance`, `get_owasp_mapping`, `get_cwe_mapping` |
| Resources | 7 | `owasp-hunting://categories`, `owasp-hunting://category/{name}`, `owasp-hunting://document/{id}` |
| Prompts | 8 | `security_code_review`, `threat_modeling`, `remediation_planning` |

Every tool returns a versioned envelope (`status`, `schema_version`, `data`, `error`, `metadata`, `warnings`). Failures are reported in the envelope, not as protocol faults. The full reference is in [docs/tools.md](docs/tools.md).

Remediation guidance is currently available for five categories only. See the tracking issues in the OWASP Hunting repository.

## How it works

- **Corpus.** Every category `README.md` and `*.txt` payload file, plus the root project documents. Payload files are split at their `# heading` comments; Markdown is split at headings. Each chunk keeps its exact line range.
- **Retrieval.** BM25 (SQLite FTS5), a character n-gram index, exact matching for identifiers and paths, and LSA (TF-IDF with truncated SVD). The optional neural backend uses BGE-small-en-v1.5 (ONNX, CPU). Results from the backends are fused with reciprocal rank fusion. A result must be supported by a precise signal, so character overlap alone never produces a hit.
- **Index.** Builds are immutable and versioned. A new build is written beside the old one and activated atomically. Every file is hashed in a manifest, and the server refuses an index whose hashes don't match. Unchanged documents are reused on incremental builds.
- **Storage.** Indexes are JSON and NumPy `.npy` files loaded without pickle.

## Security model

- Repository paths are confined to the checkout: traversal, absolute paths, drive letters, UNC paths, symlinks, junctions, reparse points, reserved Windows names and alternate data streams are refused.
- Query text is length-limited and sanitized. Responses are size-limited, and warnings say when results were trimmed.
- Unexpected failures return a generic `internal_error` to clients; the details go to the server log. Expected errors (for example an unknown category) return a specific code and message.
- Model downloads happen only through an explicit `owasp-hunting-mcp models provision --hub` command, pin their revisions, and check SHA-256 hashes. Setting `OWASP_HUNTING_OFFLINE=1` refuses that download.

The full threat model and the tests that exercise each control are in [docs/threat-model.md](docs/threat-model.md). To report a vulnerability, see [SECURITY.md](SECURITY.md).

## Configuration

Settings come from command-line flags, then `OWASP_HUNTING_*` environment variables, then an optional TOML file, then defaults. The complete list is in [docs/configuration.md](docs/configuration.md).

## Performance

Measured on Windows 11, AMD64, Python 3.12, default configuration, on the repository's own index (2,473 chunks):

| Measure | Result |
|---|---|
| Cold start | 234 ms |
| Warm start (median) | 181 ms |
| Uncached search, median: lexical / semantic / hybrid | 1.4 ms / 3.9 ms / 5.7 ms |
| Cached search, median | 0.07 ms |
| Throughput at concurrency 1 / 5 / 10 / 20 | 179 / 268 / 271 / 283 requests per second |

These numbers are from one machine. Other platforms are not yet measured. Details are in [docs/performance.md](docs/performance.md), and retrieval quality is in [docs/evaluation.md](docs/evaluation.md).

## Development

```bash
git clone https://github.com/OWASP/OWASP-Hunting.git
cd OWASP-Hunting/mcp
uv sync --locked
uv run pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the quality gates, test layout and pull request checklist.

## Documentation

| Document | Contents |
|---|---|
| [Installation](docs/installation.md) | PyPI, `uv`, local builds, client setup |
| [Connecting clients](docs/clients.md) | Claude Code, Codex, OpenCode, Claude Desktop, Cursor, VS Code, MCP Inspector |
| [Docker](docs/docker.md) | Build and run the container image; publishing to GHCR |
| [Configuration](docs/configuration.md) | Settings, environment variables, neural and offline options |
| [Tools](docs/tools.md) | Tool, resource and prompt reference |
| [Architecture](docs/architecture.md) | Components, index lifecycle, retrieval pipeline |
| [Threat model](docs/threat-model.md) | Controls and their tests |
| [Evaluation](docs/evaluation.md) | Retrieval quality on the author-labelled question set |
| [Performance](docs/performance.md) | Benchmark method and results |
| [Troubleshooting](docs/troubleshooting.md) | Common errors and fixes |
| [Changelog](CHANGELOG.md) | Release history |

## Project status

Version 1.0.5 adds a container image, new remediation content and local-check examples for the corpus, and the OWASP project homepage link. Linux and macOS have not yet been benchmarked.

## License

MIT. See [LICENSE](LICENSE). The OWASP Hunting payload content is governed by the repository's own license and [CONTRIBUTING.md](../CONTRIBUTING.md).
