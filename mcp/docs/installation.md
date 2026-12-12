# Installation

Requirements: Python 3.11 or later. The test suite and benchmarks were run on Python 3.12.

## Install from PyPI

```bash
pip install owasp-hunting
owasp-hunting-mcp --version
```

The distribution is named `owasp-hunting`. The console command is `owasp-hunting-mcp`.

To run it without installing it into your environment, use `uv`:

```bash
uvx --from owasp-hunting owasp-hunting-mcp --version
```

## Install from source

```bash
git clone https://github.com/OWASP/OWASP-Hunting.git
cd OWASP-Hunting/mcp
uv sync --locked                    # core and dev tools
uv sync --locked --extra neural     # optional: ONNX Runtime and tokenizers
```

## Build a wheel locally

```bash
cd OWASP-Hunting/mcp
uv build
pip install dist/owasp_hunting-1.0.4-py3-none-any.whl
```

## Build the index

The server reads a checkout of the OWASP Hunting repository. Build the index once, check it, then run the server:

```bash
owasp-hunting-mcp index build --repo /path/to/OWASP-Hunting
owasp-hunting-mcp index verify --repo /path/to/OWASP-Hunting
owasp-hunting-mcp serve --repo /path/to/OWASP-Hunting
```

Indexes and caches are stored in platform directories by default. Override them with `--index-dir` and `--cache-dir`.

To update an existing index after the repository changes, run `index update`. Unchanged documents are reused.

## Connect a client

Ready-to-edit configuration files are in [examples/](../examples/README.md) for Claude Code, Codex, OpenCode and VS Code.

For Codex, you can add the server from the command line:

```bash
codex mcp add owasp-hunting -- owasp-hunting-mcp serve --repo /path/to/OWASP-Hunting --index-dir /path/to/index
```

Restart the client after editing its configuration. Then ask it to call `health_check`.

## Optional neural models

Neural retrieval is off by default. Enabling it needs the `neural` extra and an explicit model download:

```bash
uv sync --locked --extra neural
owasp-hunting-mcp models provision bge-small-en-v1.5 --hub
owasp-hunting-mcp models provision ms-marco-MiniLM-L-6-v2 --hub
owasp-hunting-mcp models verify bge-small-en-v1.5
```

Provisioning downloads only from the Hugging Face Hub, reads the license from the upstream model (the ONNX mirror often declares none), refuses licenses outside the allow-list, and records SHA-256 checksums. Nothing downloads when the server starts.

To provision from files you have already downloaded, use `--from-dir DIR` instead of `--hub`. Set `OWASP_HUNTING_OFFLINE=1` to make `--hub` refuse to download.

## Troubleshooting

See [troubleshooting.md](troubleshooting.md) for common errors, such as a missing index, a locked build, or Windows Defender quarantining payload files.
