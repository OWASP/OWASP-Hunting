# Architecture

```
repository checkout
   |  scanner (size limits, unreadable files recorded, secret-looking files excluded)
   v
chunker + metadata (categories, VERSION, LICENSE, Git commit)
   |
   v
builder  --> staging dir --> validate by full reload --> rename --> activate CURRENT.json --> prune
   |                                                        (old versions kept: keep_index_versions)
   v
snapshot: manifest.json (SHA-256 and size of every file; no extra files allowed)
   backends: FTS5 lexical (SQLite, read-only), char n-gram, exact identifiers, LSA, optional neural
   |
   v
search engine: per-ranker candidates -> reciprocal rank fusion (k=60) -> title boost -> dedupe by content hash
   |                                   -> optional cross-encoder rerank under a latency budget
   v
services (validated inputs, LRU cache keyed by index version) --> MCP server (STDIO) / CLI
```

Key properties:

* The server only reads. Index build and provisioning are explicit commands.
* An index is immutable once activated. A query always sees one consistent version.
* A build that fails validation never becomes active; the previous version keeps serving.
* Incremental updates reuse chunks of unchanged files (matched by content hash and build parameters). Backends are rebuilt over the full corpus, because their statistics are corpus-wide.
* Tool calls run in worker threads under a concurrency limiter and a timeout. A timed-out call returns a `timeout` envelope at once; the worker finishes in the background.
