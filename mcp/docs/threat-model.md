# Threat model

Scope: the MCP server and CLI reading a local OWASP Hunting checkout. The corpus is treated as untrusted text: it can contain payloads, prompt-injection strings and malformed files.

| Threat | Control | Evidence |
|---|---|---|
| Path traversal from client input | Relative-path validation, `..` and absolute paths refused, containment check after resolution | `tests/security/test_path_and_text_rules.py` |
| Windows device names, alternate data streams, drive letters | Refused in path validation | same |
| Symlinks and junctions escaping the checkout | Not followed; checked per path component | Symlink tests run only with privilege (skipped here) |
| Tampered or injected index files | SHA-256 and size of every file verified; unexpected files refused; schema checked | `tests/security/test_snapshot_integrity.py` |
| Malformed index pointer or manifest | Strict parsing, typed errors | same |
| Oversized or control-character queries | Length limits; control and private-use characters removed; NFKC normalization | `tests/security/test_path_and_text_rules.py` |
| Secrets in the repository | Secret-looking files (for example `.env`, `id_rsa`, `*.pem`) are excluded from the corpus | `tests/unit/test_ingestion.py` |
| Internal errors leaking to clients | Generic `internal_error` envelope; traceback only with `--log-level DEBUG` | `tests/integration/test_inprocess_server.py` |
| Runaway requests | Timeout per call, concurrency limiter, response byte budget | same |
| Network access at runtime | None required. Neural models are fetched only by the explicit `models provision` command | `models provision` is the only network code path |
| Model supply chain | Pinned model names, license allow-list, checksums, verification before load | `tests/integration/test_neural_models.py` |
| Prompt injection from repository text | Excerpts are labelled untrusted in every prompt and response | prompt tests |

Known limits:

* Symlink and reparse-point refusal is tested only where the platform allows creating links; on this Windows account those tests are skipped.
* The server does not authenticate clients. STDIO runs as the invoking user, so anyone who can launch it can read the checkout.
* The evaluation questions are author-labelled. They say nothing about how the retrieval performs on questions the author did not write.
