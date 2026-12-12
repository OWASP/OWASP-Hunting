# Connecting AI agents to OWASP Hunting

The MCP server gives an agent read-only search over the OWASP Hunting corpus. Every client below starts the same command over STDIO:

```text
owasp-hunting-mcp serve --repo <path-to-OWASP-Hunting-checkout>
```

## Before you configure any client

1. Install the package (see [installation.md](installation.md)):

   ```bash
   pip install owasp-hunting
   ```

2. Clone the corpus. The package does not contain the payloads, so point it at a checkout:

   ```bash
   git clone https://github.com/OWASP/OWASP-Hunting.git
   ```

3. Build the index once, and again after you update the checkout:

   ```bash
   owasp-hunting-mcp index build --repo /path/to/OWASP-Hunting
   ```

4. Check the setup:

   ```bash
   owasp-hunting-mcp doctor --repo /path/to/OWASP-Hunting
   ```

Use absolute paths in client configuration. Agents do not start in your shell's working directory.

On Windows, use the full path to the executable if the client cannot find it on `PATH`, for example `C:\Users\<you>\AppData\Local\Programs\Python\Python312\Scripts\owasp-hunting-mcp.exe`, and write Windows paths with forward slashes or escaped backslashes.

## Claude Code

Syntax checked against the Claude Code MCP documentation; not run in the release environment. The `--` separates Claude Code's options from the server command.

```bash
claude mcp add --transport stdio --scope user \
  --env OWASP_HUNTING_REPO_PATH=/path/to/OWASP-Hunting \
  owasp-hunting -- owasp-hunting-mcp serve
```

Use `--scope project` to write a `.mcp.json` file in the project instead of your user configuration.

Check it with `claude mcp list`, then ask Claude Code to use the `search_security_docs` tool.

## Codex (OpenAI Codex CLI)

Syntax from the Codex CLI MCP command; the Codex CLI is not installed in the release environment, so the exact command has been reviewed, not run.

```bash
codex mcp add owasp-hunting \
  --env OWASP_HUNTING_REPO_PATH=/path/to/OWASP-Hunting \
  -- owasp-hunting-mcp serve
```

Codex stores this in its configuration file. Run `codex mcp list` to confirm the server is registered.

## OpenCode

Documented configuration format from the OpenCode MCP reference (the `mcp.servers` block, type `local`, and `command` as an array). Reviewed, not run.

Command line:

```bash
opencode mcp add owasp-hunting --env OWASP_HUNTING_REPO_PATH=/path/to/OWASP-Hunting -- owasp-hunting-mcp serve
```

Or in `opencode.json` / `opencode.jsonc`:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "owasp-hunting": {
        "type": "local",
        "command": ["owasp-hunting-mcp", "serve"],
        "environment": {
          "OWASP_HUNTING_REPO_PATH": "/path/to/OWASP-Hunting"
        }
      }
    }
  }
}
```

## Claude Desktop

Reviewed, not run. Edit `claude_desktop_config.json` (macOS: `~/Library/Application Support/Claude/`, Windows: `%APPDATA%\Claude\`), then restart Claude Desktop.

```json
{
  "mcpServers": {
    "owasp-hunting": {
      "command": "owasp-hunting-mcp",
      "args": ["serve"],
      "env": {
        "OWASP_HUNTING_REPO_PATH": "/path/to/OWASP-Hunting"
      }
    }
  }
}
```

## Cursor

Reviewed, not run. Use `~/.cursor/mcp.json` (all projects) or `.cursor/mcp.json` (one project). The format is the same as Claude Desktop's `mcpServers` block above.

## VS Code (GitHub Copilot agent mode)

Reviewed, not run. Use `.vscode/mcp.json` in the workspace. VS Code uses a `servers` key with an explicit `type`:

```json
{
  "servers": {
    "owasp-hunting": {
      "type": "stdio",
      "command": "owasp-hunting-mcp",
      "args": ["serve"],
      "env": {
        "OWASP_HUNTING_REPO_PATH": "/path/to/OWASP-Hunting"
      }
    }
  }
}
```

## MCP Inspector (for testing)

Reviewed, not run. Use it to call each tool by hand before you connect an agent:

```bash
npx @modelcontextprotocol/inspector owasp-hunting-mcp serve
```

Set `OWASP_HUNTING_REPO_PATH` in the environment first, or pass `--repo` after `serve`.

## Any other MCP client

Any client that supports STDIO servers needs three things:

- command: `owasp-hunting-mcp`
- arguments: `serve`
- environment: `OWASP_HUNTING_REPO_PATH` set to the checkout

Set `OWASP_HUNTING_OFFLINE=1` to forbid model downloads. The server does not need network access for search.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Client says the command is not found | Use the full executable path, or run `which owasp-hunting-mcp` (Windows: `where owasp-hunting-mcp`) and copy the result. |
| `No active index` | Run `owasp-hunting-mcp index build --repo <checkout>`. |
| `Repository directory does not exist` | `OWASP_HUNTING_REPO_PATH` is wrong or relative. Use an absolute path. |
| Tools appear but return nothing | Rebuild the index after updating the checkout. |
| Server exits at once | Run `owasp-hunting-mcp serve` in a terminal to see the message, then fix the configuration. |

See [troubleshooting.md](troubleshooting.md) for more.
