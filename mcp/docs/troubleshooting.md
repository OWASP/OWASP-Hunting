# Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `No index is active` | Run `owasp-hunting-mcp index build`. The server never builds silently. |
| `Index was built with different settings` | Settings that change retrieval were edited after the build. Rebuild with `index build`. |
| `Snapshot schema version differs` | The index came from another server version. Rebuild. |
| `Unknown environment setting OWASP_HUNTING_MCP_...` | Misspelled variable. The error names it; see [configuration.md](configuration.md). |
| `neural embeddings skipped: neural extra is not installed` | Run `uv sync --extra neural`, then provision and rebuild. |
| Neural model reported as `not provisioned` | Run `models provision <name> --hub`. Provisioning refuses a model whose upstream license is not on the allow-list. |
| `unexpected ModuleNotFoundError` from an installed wheel | Rebuild the wheel; a packaging bug that omitted subpackages was fixed in this branch (`.gitignore` rule `models/` matched the source package). |
| Some payload files missing or reported as unreadable (`Errno 22`, `Operation did not complete successfully ... contains a virus or potentially unwanted software`) | Windows Defender flags several attack-payload files as malware and quarantines them, which removes them from disk. Confirm with `Get-MpThreatDetection`. The repository is fine; the index built on that machine is missing those categories. Fix by excluding the checkout from real-time scanning, which is a security decision for the machine owner. |
| A search returns `timeout` | Increase `OWASP_HUNTING_REQUEST_TIMEOUT`, or check the machine is not overloaded. |
| Exit code 6 | Another build holds `.build.lock`. A lock whose owning process has exited is taken over at once; a lock from a live process is respected until it completes. |
| Build warns that tracked files are missing | Git tracks files that are not on disk. They are NOT in the index. Restore them from git, or check antivirus quarantine. |
| Search returns nothing for a misspelled word | Expected: misspellings are not corrected. Try the correct word, or a semantic query. |
