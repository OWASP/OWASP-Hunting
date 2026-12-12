# Configuration

Precedence (highest first): command-line flags, environment variables, TOML file, built-in defaults.

## Command-line flags

`--repo`, `--index-dir`, `--cache-dir`, `--config`, `--search-mode`, `--log-level`, `--json`. Every command accepts them.

## Environment variables

Spec names (short aliases):

| Variable | Setting |
|---|---|
| `OWASP_HUNTING_REPO_PATH` | repository checkout |
| `OWASP_HUNTING_CACHE_DIR` | cache directory |
| `OWASP_HUNTING_SEARCH_MODE` | `lexical`, `semantic` or `hybrid` |
| `OWASP_HUNTING_EMBEDDING_MODEL` | embedding model name |
| `OWASP_HUNTING_LOG_LEVEL` | log level |
| `OWASP_HUNTING_MAX_RESULTS` | maximum results per query |
| `OWASP_HUNTING_CACHE_SIZE` | response cache capacity |
| `OWASP_HUNTING_OFFLINE` | when set to `1`/`true`, `models provision --hub` refuses to download; use `--from-dir` instead. Search and serve never use the network. |
| `OWASP_HUNTING_REQUEST_TIMEOUT` | per-request timeout, seconds |
| `OWASP_HUNTING_MAX_CONCURRENCY` | concurrent tool calls |

Every other setting uses the `OWASP_HUNTING_MCP_` prefix followed by the field name, for example `OWASP_HUNTING_MCP_INDEX_DIR`, `OWASP_HUNTING_MCP_MODEL_DIR`, `OWASP_HUNTING_MCP_NEURAL_ENABLED=true`, `OWASP_HUNTING_MCP_RERANK_ENABLED=true`. An unknown `OWASP_HUNTING_MCP_*` name is rejected with a configuration error rather than ignored.

## Defaults worth knowing

| Setting | Default |
|---|---|
| `search_mode` | `hybrid` |
| `neural_enabled` | `false` |
| `rerank_enabled` | `false` |
| `max_results` | 50 |
| `default_limit` | 10 |
| `max_response_bytes` | 65536 (measured on the pretty-printed JSON the client receives) |
| `request_timeout_s` | 10 |
| `max_concurrency` | 4 |
| `keep_index_versions` | 2 |
| `auto_build_index` | `false` (the server never builds an index silently) |

`semantic` answers from the LSA ranker and/or the neural ranker, whichever is built. It falls back to lexical, with a warning, only when neither is available. `hybrid` fuses all available rankers: lexical, n-gram, exact, title, LSA and neural.

## Neural inference threading

The optional ONNX embedder (`neural_enabled = true`) runs one session per process. Inference calls are serialised by a per-instance lock, because a single ONNX session is not used concurrently. `OWASP_HUNTING_MCP_INFERENCE_THREADS` (setting `inference_threads`, default 1) sets the intra-op thread count of that session; the server does not run multiple sessions in parallel. Expect higher latency under concurrent neural queries; the lexical and LSA modes do not take this lock.
