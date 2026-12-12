# Contributing to the OWASP Hunting MCP server

Thank you for helping improve the server. This guide covers the code in `mcp/`. For the rules that apply to the payload collection and documentation (legal scope, credentials, attribution, the website branch), read the [project contribution guide](../CONTRIBUTING.md) first.

## Ground rules

- **No execution, no network, no writes.** The server must never execute payloads, open network connections for search, or write to the repository.
- **Untrusted input.** Repository content, query text and client arguments are untrusted. Validate them at the boundary.
- **No pickle.** Indexes are JSON and `.npy` loaded with `allow_pickle=False`.
- **No secrets.** Do not commit credentials, tokens or private paths. Use placeholders in tests and examples.
- **Stable contracts.** Tool names, envelope fields and error codes are public API. Changing them needs a changelog entry and, if the index layout changes, a bump of `INDEX_SCHEMA_VERSION` in `src/owasp_hunting_mcp/constants.py`.

## Setting up

Requirements: Python 3.11 or newer and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/OWASP/OWASP-Hunting.git
cd OWASP-Hunting/mcp
uv sync --locked          # installs the dev group
uv run owasp-hunting-mcp doctor --repo ..
```

The neural extra was tested on Python 3.12, so use that version for it:

```bash
uv sync --locked --extra neural --python 3.12
```

## Layout

| Path | Contents |
|---|---|
| `src/owasp_hunting_mcp/` | Package: configuration, ingestion, indexing, retrieval, search, server, CLI |
| `tests/unit/` | Fast tests of single modules |
| `tests/integration/` | In-process and STDIO protocol tests, neural model tests (need provisioned models) |
| `tests/security/` | Path, text and snapshot-integrity rules |
| `tests/compatibility/` | Platform-specific behaviour |
| `docs/` | User and operator documentation |
| `evaluation/` | Retrieval question set and runner |
| `benchmarks/` | Latency and throughput benchmark |

## Quality gates

Every pull request must pass these locally before review:

```bash
uv run ruff format --check src tests
uv run ruff check src tests
uv run mypy src
uv run pytest --cov --cov-fail-under=90
uv build
```

- **Coverage** must stay at or above 90%. `embeddings/onnx.py` is excluded from the gate because it needs the neural extra and provisioned model files; the neural integration tests cover it locally when `OWASP_HUNTING_MCP_MODEL_DIR` is set.
- **Tests that need the real repository or models** skip when the environment variables are absent. To run them, set `OWASP_HUNTING_REPO_PATH` to a checkout and `OWASP_HUNTING_MCP_MODEL_DIR` to a provisioned model folder.
- **Type checking** is strict on `src/`.

## Writing tests

- Put the test next to its kind: unit tests for a module, integration tests for the server boundary, security tests for any rule that protects a trust boundary.
- A bug fix needs a regression test that fails without the fix. Name the test after the behaviour, not the ticket.
- Use the `settings`, `paths` and `built` fixtures in `tests/conftest.py` to build a small synthetic index. Do not rely on the real repository unless the test is marked and skipped without it.
- Do not use real secrets or live URLs in fixtures.

## Adding a tool, resource or prompt

1. Add the handler to the service layer (`services.py`) so it can be tested without MCP.
2. Register it in `server.py` with a description and the `readOnlyHint` annotation. Return an envelope.
3. Add an in-process test and, if the wire format matters, a STDIO test.
4. Document it in `docs/tools.md`, and update the counts in `README.md` and `docs/tools.md`.
5. Add a changelog entry.

## Changing the index

Anything that changes what is stored, or how it is chunked or scored, must change the index version. Update `INDEX_SCHEMA_VERSION` when the stored layout changes, and add a test that an old index is rejected or rebuilt.

## Documentation

- Write for an operator who has not read the code. State what the tool does, what it refuses, and what it does not do.
- Measured numbers must cite the file they came from (for example `benchmarks/results-windows.json`) and the machine.
- Do not describe unmeasured behaviour as measured. Mark platform or service results that have not been run as not yet run.

## Commits and pull requests

- Keep changes focused. Separate refactors from behaviour changes.
- Sign your commits if the maintainers require it. Do not bypass signing.
- Describe what changed, why, and how you verified it. Include the commands you ran.
- Update `CHANGELOG.md` under the next version for any user-visible change.
- Do not add generated artifacts (`dist/`, indexes, caches, model files) to a commit.

## Reporting security issues

Do not open a public issue for a vulnerability. Follow [SECURITY.md](SECURITY.md).
