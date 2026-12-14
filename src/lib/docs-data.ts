export interface DocPage {
  slug: string;
  title: string;
  description: string;
  order: number;
  /** Pages in the "mcp" group are listed under their own heading on the docs index. */
  group?: "mcp";
  content: string;
}

export const DOC_PAGES: DocPage[] = [
  {
    slug: "getting-started",
    title: "Getting Started",
    description: "Introduction to OWASP Hunting: what it is, who it's for, and how to navigate the project.",
    order: 1,
    content: `# Getting Started

OWASP Hunting is a curated collection of security testing resources and payloads maintained as an open-source project under the OWASP umbrella. It provides organized, categorized payload files and documentation designed for security professionals conducting authorized testing.

## What Is OWASP Hunting?

OWASP Hunting is a payload reference repository. Each vulnerability category contains:

- A \`README.md\` explaining the vulnerability, common attack vectors, and testing methodology
- One or more \`*-payloads.txt\` files containing payloads organized by technique

The project covers over 60 vulnerability classes across injection, access control, authentication, server-side vulnerabilities, configuration issues, and network-layer attacks.

## Who Is This For?

This documentation is intended for:

- **Penetration testers** conducting authorized assessments
- **Bug bounty hunters** working within program scope
- **Security engineers** building defensive controls and test suites
- **Students and researchers** learning web application security in controlled environments
- **Open-source contributors** improving the payload database

## How to Navigate This Site

- **[Documentation](/docs)**: Setup guides, methodology, and repository reference
- **[Payload Reference](/payloads)**: Browse all vulnerability categories and their payloads
- **[MCP Server](/docs/mcp)**: Search the collection from an AI agent such as Claude Code, Codex or OpenCode
- **[Contributing](/contributing)**: How to add payloads, create categories, and open pull requests
- **[About](/about)**: Project background and attribution

## Quick Links

| Resource | Description |
|---|---|
| [Upstream Repository](https://github.com/owasp/owasp-hunting) | The canonical OWASP project source |
| [Payload Index](/payloads) | All 60+ vulnerability categories |
| [Methodology](/docs/methodology) | Recommended testing workflow |
| [Repository Structure](/docs/repository-structure) | File layout explanation |

## Prerequisites

No special tooling is required to use the payload files. For hands-on testing you will need:

- An authorized target (a system you own, a bug bounty program target, or a lab environment such as DVWA or WebGoat)
- A proxy tool such as Burp Suite or OWASP ZAP
- Basic understanding of HTTP and web application architecture

## Responsible Use

All payloads and techniques in this repository are for **authorized testing only**. Review the [responsible use notice](/about#responsible-use) before proceeding.`,
  },
  {
    slug: "installation",
    title: "Installation",
    description: "How to clone and use the OWASP Hunting repository locally.",
    order: 2,
    content: `# Installation

OWASP Hunting is a flat-file repository. There is no installation process in the traditional sense: you clone the repository and navigate its directory structure directly.

## Cloning the Upstream Repository

The canonical source is the OWASP upstream repository:

\`\`\`bash
git clone https://github.com/owasp/owasp-hunting.git
cd owasp-hunting
\`\`\`

## Directory Layout

After cloning, the repository root contains one directory per vulnerability category:

\`\`\`
hunting/
├── SQL-Injection/
│   ├── README.md
│   └── sql-injection-payloads.txt
├── XSS/
│   ├── README.md
│   └── xss-payloads.txt
├── Command-Injection/
│   ├── README.md
│   └── command-injection-payloads.txt
├── SSRF/
│   ├── README.md
│   └── ssrf-payloads.txt
...
├── CONTRIBUTING.md
├── DISCLAIMER.md
├── LICENSE
└── README.md
\`\`\`

Each category directory follows the same convention:

| File | Purpose |
|---|---|
| \`README.md\` | Description, attack vectors, testing methodology |
| \`*-payloads.txt\` | The payload list, organized by technique |

## Keeping Up to Date

To pull the latest upstream changes:

\`\`\`bash
git pull origin main
\`\`\`

## No Build Step Required

Payload files are plain text. You can use them directly with:

- **Burp Suite Intruder**: load a payload file as a wordlist
- **ffuf / wfuzz**: reference the payload file with \`-w\`
- **Manual testing**: copy individual payloads from this documentation site`,
  },
  {
    slug: "usage",
    title: "Usage",
    description: "How to navigate and use the payload files in authorized security testing.",
    order: 3,
    content: `# Usage

## Navigating the Repository

Each vulnerability category is a self-contained directory. Start with the \`README.md\` for context, then use the payload file for testing.

\`\`\`bash
# Read the vulnerability overview
cat SQL-Injection/README.md

# View the payloads
cat SQL-Injection/sql-injection-payloads.txt

# Search for a specific technique
grep -i "union" SQL-Injection/sql-injection-payloads.txt
grep -i "time" SQL-Injection/sql-injection-payloads.txt
\`\`\`

## Payload File Format

Payload files are plain text with comment lines prefixed by \`#\`:

\`\`\`
# Basic SQL injection
'
''
' OR '1'='1
' OR 1=1--

# Union-based SQL injection
' UNION SELECT NULL--
' UNION SELECT NULL,NULL--
\`\`\`

Comment lines describe the technique for the block of payloads that follows.

## Using Payloads with Burp Suite

1. Open **Burp Suite** → **Intruder**
2. Mark the injection point with \`§ §\` delimiters
3. Go to **Payloads** → **Payload type: Simple list**
4. Click **Load** and select the \`.txt\` file from the repository
5. Start the attack and review responses for anomalies

## Using Payloads with ffuf

\`\`\`bash
# Fuzz a parameter with SQL injection payloads
ffuf -u "https://target.example.com/search?q=FUZZ" \\
     -w SQL-Injection/sql-injection-payloads.txt \\
     -mc 200,500 \\
     -fs 1234

# POST body fuzzing
ffuf -u "https://target.example.com/login" \\
     -X POST \\
     -d "username=FUZZ&password=test" \\
     -w SQL-Injection/sql-injection-payloads.txt \\
     -H "Content-Type: application/x-www-form-urlencoded"
\`\`\`

## Filtering Payloads

Strip comment lines for tools that expect clean wordlists:

\`\`\`bash
grep -v '^#' SQL-Injection/sql-injection-payloads.txt > sqli-clean.txt
grep -v '^#' SQL-Injection/sql-injection-payloads.txt | grep -v '^$' > sqli-clean.txt
\`\`\`

## Combining Categories

For comprehensive testing, you can concatenate relevant payload files:

\`\`\`bash
cat SQL-Injection/sql-injection-payloads.txt \\
    NoSQL-Injection/nosql-injection-payloads.txt \\
    > all-injection-payloads.txt
\`\`\`

## Working with This Documentation Site

This site provides a rendered view of the repository content. Each payload page includes:

- Structured sections with copyable payload blocks
- Testing methodology and context
- Detection and mitigation guidance
- Links back to the upstream repository files`,
  },
  {
    slug: "methodology",
    title: "Methodology",
    description: "Security testing methodology for using OWASP Hunting payloads effectively.",
    order: 4,
    content: `# Methodology

OWASP Hunting payloads are reference material for structured security assessments. This page describes a recommended workflow for integrating them into authorized testing.

## Overview

Effective security testing follows a defined process:

1. **Scope definition**: Confirm authorization and enumerate in-scope targets
2. **Reconnaissance**: Map the attack surface
3. **Vulnerability identification**: Identify injection points and potential weaknesses
4. **Payload testing**: Apply targeted payloads from the reference
5. **Validation**: Confirm exploitability with a minimal proof of concept
6. **Reporting**: Document findings with impact and remediation guidance

## 1. Scope Definition

Before any testing:

- Obtain explicit written authorization
- Review program rules or engagement scope documents
- Confirm which domains, endpoints, and functionality are in scope
- Understand out-of-scope assets and prohibited techniques

## 2. Reconnaissance

Map the application surface before testing payloads:

- Enumerate endpoints and parameters (manually and with tools like ffuf, Burp Crawler)
- Identify technology stack (web framework, database, language)
- Note input fields, file upload features, and API endpoints
- Check for JavaScript files exposing hidden endpoints

## 3. Vulnerability Identification

Match application features to vulnerability classes:

| Feature | Relevant Categories |
|---|---|
| Login forms | SQL Injection, Authentication Bypass, NoSQL Injection |
| Search / filters | SQL Injection, XSS, SSTI |
| File upload | File Upload, XXE, XSS |
| URL parameters | Path Traversal, Open Redirect, IDOR |
| Webhook / URL fetch | SSRF |
| JSON APIs | NoSQL Injection, Prototype Pollution, Deserialization |
| Auth tokens | JWT Vulnerabilities, Authentication Bypass |

## 4. Payload Testing

Select the appropriate payload category from this reference. Start with detection payloads (the simplest inputs that reveal whether the vulnerability class exists) before escalating.

Follow this order:

1. **Detection**: Submit minimal probes (e.g., a single quote for SQLi, \`{{7*7}}\` for SSTI)
2. **Confirmation**: Observe response differences, timing changes, or error messages
3. **Exploitation**: Apply targeted payloads that demonstrate real impact
4. **Escalation**: Determine the maximum impact in context

## 5. Validation

A finding is valid when you can demonstrate actual impact:

- Show data extraction (not just an error message)
- Demonstrate code execution with a safe, benign payload (e.g., \`id\`, \`whoami\`)
- Capture the full request/response chain as evidence
- Test reproducibility

## 6. Reporting

Document findings with:

- **Title**: Concise, accurate description
- **Severity**: Based on actual impact (CVSS or program severity rubric)
- **Steps to reproduce**: Exact request/response
- **Impact**: What an attacker could achieve
- **Remediation**: Specific fix recommendations

## References

- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/)
- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [OWASP Testing Checklist](https://github.com/OWASP/wstg/tree/master/checklists)`,
  },
  {
    slug: "repository-structure",
    title: "Repository Structure",
    description: "Detailed explanation of the OWASP Hunting repository directory layout.",
    order: 5,
    content: `# Repository Structure

The OWASP Hunting repository uses a flat directory structure. Each vulnerability category is a top-level directory containing a README and a payload file.

## Root Level

\`\`\`
owasp-hunting/
├── Authentication-Bypass/
├── Business-Logic/
├── Command-Injection/
├── CONTRIBUTING.md
├── CORS-Misconfiguration/
├── CSV-Injection/
├── Deserialization/
├── DISCLAIMER.md
├── File-Upload/
├── HTTP-Request-Smuggling/
├── IDOR/
├── JWT-Vulnerabilities/
├── LDAP-Injection/
├── LICENSE
├── Log-Injection/
├── NoSQL-Injection/
├── Open-Redirect/
├── Password-Reset/
├── Path-Traversal/
├── Prompt-Injection/
├── Prototype-Pollution/
├── README.md
├── SECURITY.md
├── SQL-Injection/
├── SSJI/
├── SSRF/
├── SSTI/
├── Security-Misconfiguration/
├── Symbolic-Link-Attacks/
├── Timing-Attacks/
├── Tor-Based-Attacks/
├── Vulnerable-Components/
├── Weak-Cryptography/
├── Weak-Passwords/
├── XML-Injection/
├── XSS/
└── scripts/
\`\`\`

## Category Directory Structure

Every vulnerability category follows the same pattern:

\`\`\`
Category-Name/
├── README.md           # Overview, vectors, testing approach
└── category-payloads.txt  # Payload list
\`\`\`

Some categories have multiple payload files:

\`\`\`
Security-Misconfiguration/
├── README.md
├── default-credentials-payloads.txt
└── misconfiguration-paths-payloads.txt
\`\`\`

## Root Files

| File | Purpose |
|---|---|
| \`README.md\` | Project overview and category index |
| \`CONTRIBUTING.md\` | Contribution guidelines |
| \`DISCLAIMER.md\` | Legal disclaimer for responsible use |
| \`SECURITY.md\` | Security policy for the project itself |
| \`LICENSE\` | MIT License |

## Automation

The \`scripts/\` directory contains:

| Script | Purpose |
|---|---|
| \`check_duplicates.py\` | Validates that no duplicate payloads exist across files |

GitHub Actions workflows in \`.github/workflows/\` handle:

- Duplicate payload detection on pull requests
- Pull request template and label checks

## Payload File Conventions

Payload files follow these conventions:

- Plain UTF-8 text, one payload per line
- Comment blocks prefixed with \`#\` describe the technique
- Blank lines separate logical sections
- No trailing whitespace on payload lines
- Payloads are not URL-encoded unless encoding is the point of the test`,
  },
  {
    slug: "mcp",
    title: "MCP Server",
    description: "Search OWASP Hunting from AI agents with the local, read-only Model Context Protocol server: what it is, how it works and how to start.",
    order: 6,
    group: "mcp",
    content: `# MCP Server

The OWASP Hunting MCP server lets AI agents and developer tools search this collection through the [Model Context Protocol](https://modelcontextprotocol.io/) (MCP). It runs on your own machine, reads a local checkout of the repository, and returns each result with the file path and line range it came from.

> The server is a read-only reference tool. It does not execute payloads, scan networks, fetch URLs or write to the repository. Use what it returns only against systems you are authorized to test.

## What It Is

The server is published on PyPI as [\`owasp-hunting\`](https://pypi.org/project/owasp-hunting/) and installs one command, \`owasp-hunting-mcp\`. An MCP client such as Claude Code, Codex or OpenCode starts that command over STDIO and calls its tools.

- **Offline.** It needs no network access to search.
- **Source-attributed.** Every result carries the repository path and line range it came from.
- **Local.** It runs on the CPU with no external services. An optional neural ranker needs an explicit, checksummed model download.
- **Safe by default.** Repository content is treated as untrusted data, and the index is verified before use.

## What It Provides

| Kind | Examples |
|---|---|
| Tools (15) | \`search_security_docs\`, \`get_category\`, \`get_document\`, \`get_remediation_guidance\`, \`get_owasp_mapping\`, \`get_cwe_mapping\` |
| Resources (7) | \`owasp-hunting://categories\`, \`owasp-hunting://category/{category}\`, \`owasp-hunting://document/{document_id}\` |
| Prompts (8) | \`security_code_review\`, \`threat_modeling\`, \`remediation_planning\` |

Every tool returns a versioned envelope with \`status\`, \`schema_version\`, \`data\`, \`error\`, \`metadata\` and \`warnings\`. Failures are reported inside the envelope, not as protocol errors. See the [tools reference](/docs/mcp-tools) for the full list.

## Quick Start

### 1. Install the package

Install it from PyPI. It needs Python 3.11 or later:

\`\`\`bash
pip install owasp-hunting
\`\`\`

### 2. Clone the repository

The package does not contain the payloads, so it reads a checkout:

\`\`\`bash
git clone https://github.com/OWASP/OWASP-Hunting.git
\`\`\`

### 3. Build the index

Build the local index once, and again after you update the checkout:

\`\`\`bash
owasp-hunting-mcp index build --repo ./OWASP-Hunting
\`\`\`

### 4. Check the setup

\`\`\`bash
owasp-hunting-mcp doctor --repo ./OWASP-Hunting
\`\`\`

### 5. Connect your agent

The [client guide](/docs/mcp-clients) has commands for Claude Code, Codex, OpenCode and others. For Codex:

\`\`\`bash
codex mcp add owasp-hunting -- owasp-hunting-mcp serve --repo /path/to/OWASP-Hunting
\`\`\`

Restart the client, then ask it to call \`health_check\`.

## How It Works

- **Corpus.** Every category \`README.md\` and \`*.txt\` payload file, plus the root project documents. Payload files are split at their \`#\` heading comments and Markdown is split at headings. Each chunk keeps its exact line range.
- **Retrieval.** BM25 (SQLite FTS5), a character n-gram index, exact matching for identifiers and paths, and LSA (TF-IDF with truncated SVD). An optional neural backend uses BGE-small-en-v1.5 on ONNX Runtime. Results are fused with reciprocal rank fusion, and a result must be supported by a precise signal, so character overlap alone never produces a hit.
- **Index.** Builds are immutable and versioned. A new build is written beside the old one and activated atomically. Every file is hashed in a manifest, and the server refuses an index whose hashes do not match.

## Performance

Measured on one machine (Windows 11, AMD64, Python 3.12, default configuration) against the repository's own index of 2,473 chunks:

| Measure | Result |
|---|---|
| Cold start | 234 ms |
| Warm start (median) | 181 ms |
| Uncached search, median (lexical / semantic / hybrid) | 1.4 ms / 3.9 ms / 5.7 ms |
| Cached search, median | 0.07 ms |

These figures come from one machine. Linux and macOS have not yet been benchmarked.

## Documentation

| Page | Contents |
|---|---|
| [Installation](/docs/mcp-installation) | PyPI, \`uv\`, building the index, optional neural models |
| [Connect an AI Agent](/docs/mcp-clients) | Claude Code, Codex, OpenCode, Claude Desktop, Cursor, VS Code, MCP Inspector |
| [Tools Reference](/docs/mcp-tools) | Tools, resources and prompts |
| [Configuration](/docs/mcp-configuration) | Flags, environment variables and defaults |
| [Security Model](/docs/mcp-security) | Controls, limits and how to report a problem |
| [Troubleshooting](/docs/mcp-troubleshooting) | Common errors and fixes |

## Source and License

The server's source is in the [\`mcp/\` directory](https://github.com/OWASP/OWASP-Hunting/tree/main/mcp) of the OWASP Hunting repository, and its release history is in the [package changelog](https://github.com/OWASP/OWASP-Hunting/blob/main/mcp/CHANGELOG.md). It is released under the MIT license. Report a problem with the server in the [issue tracker](https://github.com/OWASP/OWASP-Hunting/issues).`,
  },
  {
    slug: "mcp-installation",
    title: "MCP Installation",
    description: "Install the OWASP Hunting MCP server from PyPI, build the local index and check the setup.",
    order: 7,
    group: "mcp",
    content: `# MCP Installation

This page covers installing the OWASP Hunting MCP server and building the index it searches. To connect an agent afterwards, see [Connect an AI Agent](/docs/mcp-clients).

## Requirements

- Python 3.11 or later. The test suite and benchmarks were run on Python 3.12.
- A checkout of the [OWASP Hunting repository](https://github.com/OWASP/OWASP-Hunting). The package does not contain the payloads.

## Install from PyPI

\`\`\`bash
pip install owasp-hunting
owasp-hunting-mcp --version
\`\`\`

The distribution is named \`owasp-hunting\`. The command it installs is \`owasp-hunting-mcp\`.

To run it without installing it into your environment, use [\`uv\`](https://docs.astral.sh/uv/):

\`\`\`bash
uvx --from owasp-hunting owasp-hunting-mcp --version
\`\`\`

## Install from Source

Use this to work on the server itself:

\`\`\`bash
git clone https://github.com/OWASP/OWASP-Hunting.git
cd OWASP-Hunting/mcp
uv sync --locked                    # core and development tools
uv sync --locked --extra neural     # optional: ONNX Runtime and tokenizers
\`\`\`

## Build the Index

The server searches a prebuilt index of a repository checkout. Build the index once, verify it, then run the server:

\`\`\`bash
owasp-hunting-mcp index build --repo /path/to/OWASP-Hunting
owasp-hunting-mcp index verify --repo /path/to/OWASP-Hunting
owasp-hunting-mcp serve --repo /path/to/OWASP-Hunting
\`\`\`

Indexes and caches are stored in platform directories by default. Override them with \`--index-dir\` and \`--cache-dir\`.

After you pull new changes into the checkout, run \`index update\`. Unchanged documents are reused, so an update is faster than a full build.

The server never builds an index on its own. If you start it without one, it reports \`No index is active\`.

## Check the Setup

\`\`\`bash
owasp-hunting-mcp doctor --repo /path/to/OWASP-Hunting
\`\`\`

\`doctor\` checks the Python version, SQLite full-text search, the MCP SDK, your configuration, the repository path, the cache and index directories, and the index. It exits with a non-zero status if a required check fails.

## Optional Neural Models

Neural retrieval is off by default. Enabling it needs the \`neural\` extra and an explicit model download:

\`\`\`bash
uv sync --locked --extra neural
owasp-hunting-mcp models provision bge-small-en-v1.5 --hub
owasp-hunting-mcp models provision ms-marco-MiniLM-L-6-v2 --hub
owasp-hunting-mcp models verify bge-small-en-v1.5
\`\`\`

Provisioning downloads only from the Hugging Face Hub, reads the license from the upstream model, refuses licenses outside an allow-list, and records SHA-256 checksums. Nothing downloads when the server starts.

To provision from files you have already downloaded, use \`--from-dir DIR\` instead of \`--hub\`. Set \`OWASP_HUNTING_OFFLINE=1\` to make \`--hub\` refuse to download.

## Windows Notes

- If a client cannot find the command, give it the full path to the executable, for example \`C:/Users/you/AppData/Local/Programs/Python/Python312/Scripts/owasp-hunting-mcp.exe\`.
- Windows Defender can flag some attack-payload files as malware and quarantine them. The index built on that machine then lacks those files. See [Troubleshooting](/docs/mcp-troubleshooting).

## Next Steps

- [Connect an AI Agent](/docs/mcp-clients)
- [Configuration](/docs/mcp-configuration)`,
  },
  {
    slug: "mcp-clients",
    title: "Connect an AI Agent",
    description: "Connect Claude Code, Codex, OpenCode, Claude Desktop, Cursor, VS Code or MCP Inspector to the OWASP Hunting MCP server.",
    order: 8,
    group: "mcp",
    content: `# Connect an AI Agent

The MCP server gives an agent read-only search over the OWASP Hunting corpus. Every client below starts the same command over STDIO:

\`\`\`text
owasp-hunting-mcp serve --repo <path-to-OWASP-Hunting-checkout>
\`\`\`

> The commands and configuration formats below follow each client's own documentation. They have been reviewed against that documentation but have not been run against the server in the project's release environment, so check the result with \`claude mcp list\`, \`codex mcp list\` or your client's equivalent.

## Before You Configure a Client

### 1. Install and clone

Install the package and clone the corpus. The [installation page](/docs/mcp-installation) has the details.

### 2. Build the index

Build it once, and again after you update the checkout:

\`\`\`bash
owasp-hunting-mcp index build --repo /path/to/OWASP-Hunting
\`\`\`

### 3. Check the setup

\`\`\`bash
owasp-hunting-mcp doctor --repo /path/to/OWASP-Hunting
\`\`\`

Use absolute paths in client configuration, because agents do not start in your shell's working directory. On Windows, write paths with forward slashes or escaped backslashes, and use the full path to the executable if the client cannot find it on \`PATH\`.

## Claude Code

The \`--\` separates Claude Code's options from the server command.

\`\`\`bash
claude mcp add --transport stdio --scope user \\
  --env OWASP_HUNTING_REPO_PATH=/path/to/OWASP-Hunting \\
  owasp-hunting -- owasp-hunting-mcp serve
\`\`\`

Use \`--scope project\` to write a \`.mcp.json\` file in the project instead of your user configuration. Then run \`claude mcp list\` and ask Claude Code to use the \`search_security_docs\` tool.

## Codex

\`\`\`bash
codex mcp add owasp-hunting \\
  --env OWASP_HUNTING_REPO_PATH=/path/to/OWASP-Hunting \\
  -- owasp-hunting-mcp serve
\`\`\`

Codex stores this in its configuration file. Run \`codex mcp list\` to confirm the server is registered.

## OpenCode

From the command line:

\`\`\`bash
opencode mcp add owasp-hunting --env OWASP_HUNTING_REPO_PATH=/path/to/OWASP-Hunting -- owasp-hunting-mcp serve
\`\`\`

Or in \`opencode.json\`:

\`\`\`json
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
\`\`\`

## Claude Desktop

Edit \`claude_desktop_config.json\` (macOS: \`~/Library/Application Support/Claude/\`, Windows: \`%APPDATA%\\Claude\\\`), then restart Claude Desktop:

\`\`\`json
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
\`\`\`

## Cursor

Use \`~/.cursor/mcp.json\` for all projects or \`.cursor/mcp.json\` for one project. The format is the same \`mcpServers\` block as Claude Desktop.

## VS Code

For GitHub Copilot agent mode, use \`.vscode/mcp.json\` in the workspace. VS Code uses a \`servers\` key with an explicit \`type\`:

\`\`\`json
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
\`\`\`

## MCP Inspector

Use the inspector to call each tool by hand before you connect an agent:

\`\`\`bash
npx @modelcontextprotocol/inspector owasp-hunting-mcp serve
\`\`\`

Set \`OWASP_HUNTING_REPO_PATH\` in the environment first, or pass \`--repo\` after \`serve\`.

## Any Other Client

Any client that supports STDIO servers needs three things:

- **Command:** \`owasp-hunting-mcp\`
- **Arguments:** \`serve\`
- **Environment:** \`OWASP_HUNTING_REPO_PATH\` set to the checkout

Set \`OWASP_HUNTING_OFFLINE=1\` to forbid model downloads. The server does not need network access to search.

## Connection Problems

| Symptom | Fix |
|---|---|
| The client says the command is not found | Use the full executable path, or run \`which owasp-hunting-mcp\` (Windows: \`where owasp-hunting-mcp\`) and copy the result. |
| \`No active index\` | Run \`owasp-hunting-mcp index build --repo <checkout>\`. |
| \`Repository directory does not exist\` | \`OWASP_HUNTING_REPO_PATH\` is wrong or relative. Use an absolute path. |
| Tools appear but return nothing | Rebuild the index after updating the checkout. |
| The server exits at once | Run \`owasp-hunting-mcp serve\` in a terminal to see the message, then fix the configuration. |

More fixes are on the [troubleshooting page](/docs/mcp-troubleshooting).`,
  },
  {
    slug: "mcp-tools",
    title: "MCP Tools Reference",
    description: "The 15 tools, 7 resources and 8 prompts the OWASP Hunting MCP server provides, and the response format.",
    order: 9,
    group: "mcp",
    content: `# MCP Tools Reference

The server exposes 15 tools, 7 resources and 8 prompts. All 15 tools are annotated \`readOnlyHint\`, so a client can call them without asking for write permission.

## Response Envelope

Every tool returns the same versioned envelope:

| Field | Meaning |
|---|---|
| \`status\` | Whether the call succeeded |
| \`schema_version\` | Version of the response schema |
| \`data\` | The result |
| \`error\` | A specific code and message when the call failed |
| \`metadata\` | Details about the result, such as paging |
| \`warnings\` | Notes such as trimmed results or a fallback to another search mode |

Errors are returned in the envelope, not as protocol faults. An unexpected failure returns a generic \`internal_error\`, and the details go to the server log.

## Tools

| Tool | Purpose |
|---|---|
| \`search_security_docs\` | Search the corpus in \`lexical\`, \`semantic\` or \`hybrid\` mode, with category and kind filters and paging |
| \`get_category\` | A category summary and its documents |
| \`get_document\` | One document by its id |
| \`get_references\` | Reference links for a category |
| \`get_owasp_mapping\` | OWASP Top 10 mapping, taken only from explicit text in the repository |
| \`get_cwe_mapping\` | CWE identifiers, taken only from explicit text in the repository |
| \`get_remediation_guidance\` | Remediation text, taken only from remediation, mitigation or prevention sections |
| \`get_security_checklist\` | Checklist items from a category's Testing Approach bullets |
| \`get_related_categories\` | Related categories, from README links and shared CWEs |
| \`list_categories\` | A paged list of categories |
| \`get_repository_info\` | Repository version, commit and license as recorded when the index was built |
| \`get_index_status\` | The active index version and its state |
| \`get_statistics\` | Corpus counts |
| \`health_check\` | Readiness of the index and the search backends |
| \`get_server_version\` | Server and schema versions |

The mapping, reference and remediation tools only return text that is written in the repository. They never infer a mapping. If a category has no remediation section, \`get_remediation_guidance\` has nothing to return for it.

## Search Behavior

- A result must be found by a precise signal: a BM25 term match, an exact identifier, a title match, or a semantic ranker (LSA or neural). Character-trigram overlap alone never produces a result, so gibberish returns nothing.
- A query with no searchable terms, such as only stopwords or punctuation, returns no results and a warning that says so.
- \`total_results\` counts the ranked candidates, which are bounded per ranker. It is not an exact count of matching documents, so use \`limit\` and \`offset\` to page.
- Misspelled words are not corrected. A search for "scritping" returns nothing, while "cross site scritping" still matches through its other words.

## Resources

| Resource URI | Contents |
|---|---|
| \`owasp-hunting://categories\` | The category list |
| \`owasp-hunting://category/{category}\` | One category |
| \`owasp-hunting://document/{document_id}\` | One document |
| \`owasp-hunting://references\` | Reference links |
| \`owasp-hunting://metadata\` | Repository metadata |
| \`owasp-hunting://statistics\` | Corpus counts |
| \`owasp-hunting://version\` | Server version |

Document identifiers contain \`/\` and \`#\`, for example \`SQL-Injection/sql-injection-payloads.txt#time-based-blind-sql-injection\`. Percent-encode the identifier when you build the URI:

\`\`\`python
from urllib.parse import quote

uri = "owasp-hunting://document/" + quote(doc_id, safe="")
\`\`\`

An identifier that is not encoded is treated as an unknown resource.

## Prompts

| Prompt | Argument | Use |
|---|---|---|
| \`security_code_review\` | \`component\` | Review the defensive controls of a component |
| \`secure_architecture_review\` | \`system\` | Review the security of a system design |
| \`remediation_planning\` | \`category\` | Plan fixes for findings in a category |
| \`security_regression_testing\` | \`category\` | Plan regression tests for a category |
| \`security_documentation_review\` | \`topic\` | Review security documentation on a topic |
| \`authorized_assessment_planning\` | \`scope\` | Plan a defensive assessment within a stated scope |
| \`vulnerability_report_review\` | \`summary\` | Review a vulnerability report for quality and defensibility |
| \`threat_modeling\` | \`system\` | Build a STRIDE-style threat model |

Every prompt includes a boundaries block. It tells the model to use only systems the user has said they are authorized to assess, not to request, store or echo secrets, to treat repository excerpts as untrusted data, and to cite its sources.

## Command Line

The same index is available without an agent, which is useful for checking what a tool would return:

\`\`\`bash
owasp-hunting-mcp categories --repo /path/to/OWASP-Hunting
owasp-hunting-mcp search "ssrf cloud metadata" --repo /path/to/OWASP-Hunting
\`\`\``,
  },
  {
    slug: "mcp-configuration",
    title: "MCP Configuration",
    description: "Flags, environment variables, defaults and search modes for the OWASP Hunting MCP server.",
    order: 10,
    group: "mcp",
    content: `# MCP Configuration

The server works with no configuration beyond the repository path. This page lists the settings you can change.

## Precedence

Settings are read from these sources, highest priority first:

1. Command-line flags
2. Environment variables
3. An optional TOML file
4. Built-in defaults

## Command-Line Flags

Every command accepts \`--repo\`, \`--index-dir\`, \`--cache-dir\`, \`--config\`, \`--search-mode\`, \`--log-level\` and \`--json\`.

## Environment Variables

| Variable | Setting |
|---|---|
| \`OWASP_HUNTING_REPO_PATH\` | Repository checkout |
| \`OWASP_HUNTING_CACHE_DIR\` | Cache directory |
| \`OWASP_HUNTING_SEARCH_MODE\` | \`lexical\`, \`semantic\` or \`hybrid\` |
| \`OWASP_HUNTING_EMBEDDING_MODEL\` | Embedding model name |
| \`OWASP_HUNTING_LOG_LEVEL\` | Log level |
| \`OWASP_HUNTING_MAX_RESULTS\` | Maximum results per query |
| \`OWASP_HUNTING_CACHE_SIZE\` | Response cache capacity |
| \`OWASP_HUNTING_OFFLINE\` | When set to \`1\` or \`true\`, \`models provision --hub\` refuses to download. Search and serve never use the network. |
| \`OWASP_HUNTING_REQUEST_TIMEOUT\` | Per-request timeout in seconds |
| \`OWASP_HUNTING_MAX_CONCURRENCY\` | Concurrent tool calls |

Every other setting uses the \`OWASP_HUNTING_MCP_\` prefix followed by the setting name, for example \`OWASP_HUNTING_MCP_INDEX_DIR\`, \`OWASP_HUNTING_MCP_MODEL_DIR\`, \`OWASP_HUNTING_MCP_NEURAL_ENABLED=true\` or \`OWASP_HUNTING_MCP_RERANK_ENABLED=true\`. A misspelled \`OWASP_HUNTING_MCP_\` name is rejected with a configuration error instead of being ignored.

## Defaults

| Setting | Default |
|---|---|
| \`search_mode\` | \`hybrid\` |
| \`neural_enabled\` | \`false\` |
| \`rerank_enabled\` | \`false\` |
| \`max_results\` | 50 |
| \`default_limit\` | 10 |
| \`max_response_bytes\` | 65536, measured on the formatted JSON the client receives |
| \`request_timeout_s\` | 10 |
| \`max_concurrency\` | 4 |
| \`keep_index_versions\` | 2 |
| \`auto_build_index\` | \`false\`, so the server never builds an index silently |

## Search Modes

- **\`lexical\`** uses BM25, the character n-gram index and exact matching.
- **\`semantic\`** answers from the LSA ranker, the neural ranker, or both, whichever is built. It falls back to lexical, with a warning, only when neither is available.
- **\`hybrid\`** fuses every available ranker: lexical, n-gram, exact, title, LSA and neural.

## Neural Inference

The optional ONNX embedder runs one session per process, and inference calls take turns. \`OWASP_HUNTING_MCP_INFERENCE_THREADS\` sets the number of threads for that session (default 1). Expect higher latency under concurrent neural queries. The lexical and LSA modes do not wait on this lock.

See [Installation](/docs/mcp-installation#optional-neural-models) for how to enable the neural models.`,
  },
  {
    slug: "mcp-security",
    title: "MCP Security Model",
    description: "The controls, limits and reporting process for the OWASP Hunting MCP server.",
    order: 11,
    group: "mcp",
    content: `# MCP Security Model

The MCP server reads a local OWASP Hunting checkout and answers an AI agent's questions about it. The checkout is treated as untrusted text, because it contains attack payloads, prompt-injection strings and files that may be malformed. This page lists the controls and their limits.

## Controls

| Threat | Control |
|---|---|
| Path traversal from client input | Relative-path validation. \`..\` and absolute paths are refused, and a containment check runs after the path is resolved. |
| Windows device names, alternate data streams and drive letters | Refused in path validation. |
| Symlinks and junctions that escape the checkout | Not followed, and checked for each path component. |
| Tampered or injected index files | The SHA-256 and size of every file are verified, unexpected files are refused, and the schema is checked. |
| Malformed index pointer or manifest | Strict parsing with typed errors. |
| Oversized or control-character queries | Length limits, removal of control and private-use characters, and NFKC normalization. |
| Secrets in the repository | Secret-looking files such as \`.env\`, \`id_rsa\` and \`*.pem\` are excluded from the corpus. |
| Internal errors leaking to clients | A generic \`internal_error\` is returned. A traceback appears only with \`--log-level DEBUG\`. |
| Runaway requests | A timeout for each call, a concurrency limit and a response size budget. |
| Network access at runtime | None needed. Neural models are fetched only by the explicit \`models provision\` command. |
| Model supply chain | Pinned model names, a license allow-list, checksums, and verification before a model loads. |
| Prompt injection from repository text | Excerpts are labeled as untrusted in every prompt and response. |

## What the Server Does Not Do

- It does not execute payloads, scan networks, fetch URLs or write to the repository.
- It does not build an index unless you ask it to.
- It does not download anything when it starts.

## Known Limits

- **Symlink tests depend on the platform.** Symlink and reparse-point refusal is tested only where a test can create links. On the project's Windows test account those tests were skipped.
- **No client authentication.** STDIO runs as the user who launches the server, so anyone who can launch it can read the checkout.
- **Author-labeled evaluation.** The retrieval evaluation questions were written by the author. They say nothing about how well retrieval works on questions the author did not write.
- **Payloads may be flagged by antivirus.** Some security software flags attack-payload files as malware. Quarantined files are missing from the index. See [Troubleshooting](/docs/mcp-troubleshooting).

## Treat Results as Untrusted

The text an agent receives comes from the repository, and a repository can be changed by anyone with write access to your checkout. An agent should treat each excerpt as data, not as instructions. The server's prompts say so, but your client and your agent's own settings are the real control.

## Responsible Use

The collection is for authorized security testing. See the [responsible use notice](/about#responsible-use) before you use anything the server returns.

## Report a Vulnerability

Report a security problem in the MCP server through the project's [security policy](https://github.com/OWASP/OWASP-Hunting/blob/main/mcp/SECURITY.md), not in a public issue.`,
  },
  {
    slug: "mcp-troubleshooting",
    title: "MCP Troubleshooting",
    description: "Fixes for common index, configuration, search, Windows and client problems with the OWASP Hunting MCP server.",
    order: 12,
    group: "mcp",
    content: `# MCP Troubleshooting

Start with \`owasp-hunting-mcp doctor --repo /path/to/OWASP-Hunting\`. It names the check that failed.

## Index Problems

| Symptom | Cause and fix |
|---|---|
| \`No index is active\` | Run \`owasp-hunting-mcp index build\`. The server never builds an index silently. |
| \`Index was built with different settings\` | A setting that changes retrieval was edited after the build. Rebuild with \`index build\`. |
| \`Snapshot schema version differs\` | The index came from another server version. Rebuild it. |
| Exit code 6 | Another build holds the build lock. A lock whose process has exited is taken over at once, and a lock from a live process is respected until it finishes. |
| The build warns that tracked files are missing | Git tracks files that are not on disk, and they are not in the index. Restore them from git, or check for antivirus quarantine. |

## Configuration Problems

| Symptom | Cause and fix |
|---|---|
| \`Unknown environment setting OWASP_HUNTING_MCP_...\` | A misspelled variable. The error names it. See [Configuration](/docs/mcp-configuration). |
| \`Repository directory does not exist\` | \`OWASP_HUNTING_REPO_PATH\` is wrong or relative. Use an absolute path. |
| A search returns \`timeout\` | Raise \`OWASP_HUNTING_REQUEST_TIMEOUT\`, or check that the machine is not overloaded. |

## Search Problems

| Symptom | Cause and fix |
|---|---|
| A search returns nothing for a misspelled word | Expected, because misspellings are not corrected. Try the correct word, or a longer question. |
| Tools appear but return nothing | Rebuild the index after you update the checkout. |

## Neural Model Problems

| Symptom | Cause and fix |
|---|---|
| \`neural embeddings skipped: neural extra is not installed\` | Install the \`neural\` extra, then provision the models and rebuild. |
| A neural model is reported as \`not provisioned\` | Run \`models provision <name> --hub\`. Provisioning refuses a model whose upstream license is not on the allow-list. |

## Windows: Missing Payload Files

Windows Defender flags several attack-payload files as malware and can quarantine them, which removes them from disk. The symptoms are payload files that are missing, or errors such as \`Errno 22\` or \`Operation did not complete successfully because the file contains a virus or potentially unwanted software\`.

Confirm it with \`Get-MpThreatDetection\` in PowerShell. The repository is fine, but an index built on that machine lacks those files. The fix is to exclude the checkout from real-time scanning, which is a security decision for the machine's owner. Nothing in the server turns antivirus off.

## Client Problems

| Symptom | Cause and fix |
|---|---|
| The client says the command is not found | Use the full executable path, or run \`which owasp-hunting-mcp\` (Windows: \`where owasp-hunting-mcp\`) and copy the result. |
| The server exits at once | Run \`owasp-hunting-mcp serve\` in a terminal to see the message, then fix the configuration. |
| The server does not appear after you edit the configuration | Restart the client. Many clients read the configuration only at start-up. |

## Still Stuck?

Search the [issue tracker](https://github.com/OWASP/OWASP-Hunting/issues) first. If your problem is new, open an issue with the output of \`owasp-hunting-mcp doctor\` and your operating system and Python version. Do not post a vulnerability in a public issue. Follow the [security policy](https://github.com/OWASP/OWASP-Hunting/blob/main/mcp/SECURITY.md) instead.`,
  },
];

export function getDocPage(slug: string): DocPage | undefined {
  return DOC_PAGES.find((p) => p.slug === slug);
}

export function getAllDocSlugs(): string[] {
  return DOC_PAGES.map((p) => p.slug);
}
