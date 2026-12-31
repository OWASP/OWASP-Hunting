# Changelog

## Unreleased

### Fixed
- `get_security_checklist` now reads numbered steps (`1.`, `1)`) and `+` list items in a category's Testing Approach section. Before, it returned an empty checklist for CORS-Misconfiguration, Cache-Poisoning, HTTP-Request-Smuggling, JWT-Vulnerabilities and SSTI, whose testing steps are numbered.
- `get_owasp_mapping` now returns exact identifiers (`A03:2021`, `WSTG-INJT-06`) on their own when they are written inside a longer reference such as "OWASP Top 10:2021 A03:2021 Injection". Before, the identifier was only part of the longer label, on 25 lines across the category READMEs.

## 1.0.5

Adds a container image, new remediation content and local-check examples for the corpus the server searches, and updated project links. The retrieval code is unchanged from 1.0.4.

### Added
- Container image (`mcp/Dockerfile`) with a gated publish workflow for `ghcr.io/owasp/owasp-hunting`, and a Docker guide (`docs/docker.md`).
- Remediation sections in 54 category READMEs. `get_remediation_guidance` reads these sections, so it now returns guidance for more categories after you rebuild the index.
- Local-check examples in 11 category READMEs, so readers can verify a control on their own machine.
- A PyPI version badge in the repository README.
- An `mcp` pull request label that applies to changes under `mcp/` and the MCP workflows.

### Changed
- The PyPI project link now points to the OWASP project page, https://owasp.org/projects/hunting.
- Rebuild the index after upgrading (`owasp-hunting-mcp index build`) so the new corpus content is searchable.

### Contributors
Thank you to everyone who contributed to this release (GitHub handles, by merged pull requests):
- @rahulsjha (33)
- @WadekarPrashant (30)
- @0x5t4l1n (3)
- @rajverrr (1)
- @rksharma-owg (1)

## 1.0.4

Corrects the PyPI listing and documentation for 1.0.3. The retrieval code is unchanged from 1.0.3 except where listed below.

### Changed
- Package description no longer calls the project a draft or work in progress; the PyPI page now describes the implemented MCP server.
- Development status moved from Alpha to Beta. Rationale: the 15-tool, 7-resource, 8-prompt surface has been exercised end to end over STDIO, with 90% coverage gate; the CLI and index format may still change between minor releases.
- Documentation (installation, tools, configuration, troubleshooting, examples) updated to match the implemented command forms and behaviour.

### Documentation
- README and CONTRIBUTING rewritten for public release; security model and known limitations stated explicitly.

## 1.0.3

First PyPI release, as `owasp-hunting` (console command `owasp-hunting-mcp`). Version aligned with the repository release v1.0.3. Introduces the OWASP Hunting MCP server, first proposed in PR #180.

### Added
- MCP server over STDIO: 15 tools (annotated `readOnlyHint`), 7 resources, 8 prompts, using the official Python SDK (`mcp` 2.x).
- Command-line interface: `serve`, `index build|update|verify|status`, `categories`, `search`, `doctor`, `benchmark`, `models list|verify|provision`.
- Retrieval: SQLite FTS5 (BM25) lexical search, character n-gram, exact identifier lookup, LSA, and optional ONNX neural embeddings and cross-encoder reranking; reciprocal rank fusion.
- Versioned immutable index snapshots with a SHA-256 manifest, atomic activation, incremental updates, and pruning.
- Evaluation harness (precision@5, recall@10, MRR, nDCG@10, duplicate and no-result rates) and a 60-question set that is author-labelled.
- Benchmark command with cold and warm start, per-mode latency, cached latency, concurrency 1/5/10/20, and memory.

### Fixed
- Response byte budget was exceeded on the wire: it was measured on compact JSON, but the SDK sends pretty-printed JSON (about a third larger). It is now measured on the sent form, and warnings added after trimming re-check the budget.
- `get_category` now accepts a single case-insensitive match (for example `xss` for `XSS`).
- Unknown document ids now suggest real ids that share the requested path (document ids always carry a `#fragment`).
- A file given as `--repo` is reported as a file, not as a missing directory.
- `--log-level DEBUG` now prints the traceback for unexpected errors even when the failure happens during startup.
- The Windows memory probe passed no declared handle type to the Windows API and always returned `None`.
- Tool timeouts waited for the worker thread instead of returning promptly.
- `.gitignore` rule `models/` matched the source package `owasp_hunting_mcp/models/`, which dropped it from the wheel and from git.
- The benchmark copied a pydantic model with `dataclasses.replace`.
- Gibberish queries returned results (trigram overlap alone was admitted). Results now need a precise signal; stopword-only queries say so.
- A crashed build's lock blocked every later build for 15 minutes. A lock whose owner process has exited is now taken over immediately.
- A tracked file missing from disk (for example, quarantined by antivirus) was dropped from the index without any warning. The build now reports it.
- Level-3 headings lost their parent section, so '## Remediation' sections with numbered items were not found (SSJI, Timing-Attacks, Symbolic-Link-Attacks). Index schema bumped to 2; existing indexes must be rebuilt.
- Lexical searches were being reranked when reranking was enabled, which added the full rerank budget (about 47 ms per query) to answers that do not need it.

- `benchmark` exits non-zero (index error) when no index is active, instead of reporting success.
- `--json` errors are written to stdout as a JSON error object, so scripts can parse them.
- `models provision` validates the model name first, so an unknown name gets the list of known models.
- `OWASP_HUNTING_OFFLINE=1` refuses `models provision --hub` (search and serve never use the network).
- An empty or truncated index array file is reported as corrupt data (it raised `EOFError`).
- Evaluation with no questions is an invalid request (it raised `IndexError`).
- The git HEAD reader refuses a ref that points outside the git directory.
- The default-install coverage gate (90%) now passes: the optional ONNX wrapper is excluded from the gate and covered by local neural tests.

### Known limitations
- Neural retrieval is opt-in and needs `uv sync --extra neural` plus explicit provisioning. Python 3.15 has no `onnxruntime` wheel, so use Python 3.12 or 3.13 for that extra.
- Semantic search returns weak hits on some paraphrased queries.
- Symlink and reparse-point tests are skipped where the platform cannot create links without privilege.
- With reranking enabled on this CPU, the cross-encoder exceeds its 30 ms budget, so hybrid and semantic queries always wait the full budget. Reranking gave no net quality gain on the author-labelled set and stays off by default.
