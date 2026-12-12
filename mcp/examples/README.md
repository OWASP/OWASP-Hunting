# Client examples

Each example starts the server over STDIO with the installed command:

```
owasp-hunting-mcp serve --repo /path/to/OWASP-Hunting --index-dir /path/to/index
```

Build the index first (`owasp-hunting-mcp index build --repo ...`). Replace the placeholder paths.

Formats were checked against each client's current documentation (via Context7) on the date of writing:

| Client | File | Verified against |
|---|---|---|
| Claude Code | `claude-code/.mcp.json` | Claude Code MCP docs: `mcpServers`, `type: stdio`, `command`, `args`, `env` |
| OpenAI Codex CLI | `codex/config.toml` | Codex source config types: `[mcp_servers.<name>]`, `command`, `args`, `env` |
| OpenCode | `opencode/opencode.jsonc` | OpenCode MCP docs: `mcp.servers`, `type: local`, `command` array, `environment` |
| VS Code | `vscode/.vscode/mcp.json` | VS Code MCP reference: `servers`, `type: stdio`, `command`, `args`, `env` |

Not provided: Claude Desktop. Its configuration file format did not come back from the documentation lookup, so I did not write an example for it rather than guess.

None of these were run inside the client applications here. They were checked against the documentation only, and the STDIO command they launch was tested with the SDK client.
