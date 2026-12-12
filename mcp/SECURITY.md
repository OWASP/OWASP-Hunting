# Security policy

## Reporting a vulnerability

Report suspected vulnerabilities privately to the OWASP Hunting maintainers rather than in a public issue. If private vulnerability reporting is enabled on the OWASP/OWASP-Hunting repository, use it. Include the version, platform, steps to reproduce, and expected versus actual behaviour.

## Scope

In scope: the MCP server and CLI in `mcp/`, including path handling, index integrity checks, model provisioning, and the prompt boundary text.

Out of scope: the content of the OWASP Hunting payload corpus itself (report those through the repository's normal channels), and the behaviour of MCP clients.

## Security properties

See [docs/threat-model.md](docs/threat-model.md) for the controls, the tests that exercise them, and the known limits. In short: the server does not write to the repository, refuses path traversal and reparse points, verifies every index file by hash, sanitizes queries, excludes secret-looking files, and returns generic errors to clients.

## Supported versions

| Version | Supported |
|---|---|
| 1.0.x | Yes |
| < 1.0 | No |

Security fixes land on the default branch and ship in the next patch release.
