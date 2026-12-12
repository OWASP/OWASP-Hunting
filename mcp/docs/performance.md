# Performance

Benchmark command (from `mcp/`):

```bash
owasp-hunting-mcp benchmark --iterations 30 --queries benchmarks/queries.json --output benchmarks/results-windows.json
```

Machine: Windows 11, AMD64, 16 logical CPUs, Python 3.12.10, mcp 2.3.0, numpy 2.5.5. Index: 2,473 documents, 9,857 payload entries, five backends including neural embeddings. Configuration: neural enabled, reranking **off** (the default).

| Measure | Result |
|---|---|
| Cold start | 234 ms |
| Warm start | median 181 ms |
| Cached search | median 0.07 ms, p99 0.11 ms |
| Uncached search, lexical / semantic / hybrid | median 1.4 / 3.9 / 5.7 ms (p95 2.2 / 4.6 / 6.7 ms) |
| Query embedding (neural) | median 3.2 ms |
| Throughput at concurrency 1 / 5 / 10 / 20 | 179 / 268 / 271 / 283 requests/s |
| Median latency at concurrency 1 / 5 / 10 / 20 | 5.5 / 17.4 / 35.9 / 67.7 ms |
| Memory (working set) | 230 MB current, 242 MB peak |

Reranking is a separate case. With `OWASP_HUNTING_MCP_RERANK_ENABLED=true` on this CPU, the cross-encoder takes about 88 ms for 20 passages against a default budget of 30 ms, so every hybrid or semantic query waits the full budget (about 48 ms) and then falls back to the fused order. These were measured during verification with the same benchmark script. The saved `results-windows.json` is the default configuration only.

The earlier figure of about 47 ms for uncached *lexical* search was a defect, not a property of the search: lexical queries were being reranked. Lexical answers no longer touch the reranker (`tests/unit/test_rerank_gate.py`).
