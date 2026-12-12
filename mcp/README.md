# OWASP Hunting MCP

> **Status: work in progress (draft).** Intelligent Security Retrieval for AI Agents: a
> read-only, offline-first [Model Context Protocol](https://modelcontextprotocol.io/) server
> over this repository. It is not usable as an MCP server yet. See *Progress* below.

`owasp-hunting-mcp` gives AI agents structured, source-attributed search over the OWASP
Hunting payload collection and documentation. It runs locally on CPU with no external
services, treats repository content as untrusted data, and never executes payloads, scans
networks or fetches remote URLs.

## Design summary

```mermaid
flowchart LR
    R[OWASP Hunting checkout] --> S[Scanner] --> P[Parser / chunker] --> B[Index builder]
    B --> I[(Versioned snapshot<br/>JSON + .npy, SHA-256 manifest)]
    I --> E[Retrieval engine]
    E --> BM25 & NG[Char n-grams] & EX[Exact] & LSA & NN[Neural, optional]
    BM25 & NG & EX & LSA & NN --> F[Reciprocal Rank Fusion] --> M[MCP stdio server]
```

* **Corpus:** every category `README.md` and `*.txt` payload file, plus the root project
  docs. Payload files are split at `# heading` comments, Markdown at headings (levels 1-3),
  with exact line ranges for provenance. Payload entries are counted with the same rule as
  `scripts/check_duplicates.py`.
* **Backends:** BM25 (BM25S), character n-gram inverted index, hash-based exact matching
  (payload lines, document IDs, paths, categories), and LSA (TF-IDF + truncated SVD). The
  optional neural backend uses BGE-small-en-v1.5 (INT8 ONNX) on ONNX Runtime, CPU only.
* **Safety:** repository-boundary checks (traversal, absolute paths, drive letters,
  symlinks, junctions, reparse points, reserved names), size limits, and no pickle: indexes
  are JSON and `.npy` loaded with `allow_pickle=False`, verified against a SHA-256 manifest.
* **Cross-platform:** `pathlib` only; platformdirs (XDG on Linux, AppData on Windows);
  atomic replace with retries for Windows sharing violations; lock files via `O_EXCL`.

## Progress

| Area | State |
|---|---|
| Package layout, `pyproject.toml`, `uv.lock` | Done |
| Configuration (TOML < env < CLI, validated) and platform paths | Done |
| Path security and query sanitization | Done |
| Ingestion: scanner, chunker, metadata, Git info, fingerprints | Done, checked on the real repo |
| BM25, character n-gram, exact and LSA backends with safe persistence | Done, smoke-tested |
| Model provisioning, ONNX embedder and cross-encoder | Written, **not yet tested** |
| Neural backend, RRF fusion, router, cache, engine | Not started |
| Index builder, manifest, validator, atomic activation | Not started |
| MCP server (tools, resources, prompts) and CLI | Not started |
| Tests, evaluation, benchmarks, docs, CI workflow | Not started |

Measured so far (Linux, Python 3.12, real repository at `cdabe7b`):

* Scan and chunk: 158 files, 2,727 chunks, 10,751 payload entries, about 43 ms.
* Building all four indexes: about 3.1 s.
* Single-backend query time for four sample queries: 0.01-0.26 ms.

These are early smoke-test numbers, not benchmark results.

## Development

```bash
cd mcp
uv sync            # Python 3.11+; installs the dev group
uv run ruff check src
```

Windows (PowerShell) uses the same commands after `Set-Location mcp`.

## License

MIT, the same as the OWASP Hunting repository.
