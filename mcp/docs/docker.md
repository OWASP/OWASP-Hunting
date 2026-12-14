# Container image

The MCP server is also distributed as a container image. The image contains the `owasp-hunting` Python package and its locked dependencies. It does not contain the OWASP Hunting repository: you mount a checkout, and build the index into a volume.

> **Status.** The Dockerfile and workflows are in the repository. The image has **not yet been published** to any registry. Official pull commands will be added once OWASP has authorized publication to `ghcr.io/owasp/owasp-hunting`.

## What the image is

| Property | Value |
|---|---|
| Base image | `python:3.12-slim-bookworm` (tag, not digest-pinned; see [Updating the base image](#updating-the-base-image)) |
| Runtime user | `10001:10001` (non-root, no login shell) |
| Entry point | `owasp-hunting-mcp` (exec form) |
| Default command | `serve` (MCP server over STDIO) |
| Repository mount | `/repo` (read-only recommended) |
| Index and cache volume | `/data` |
| Network | Not needed after the build; the server does not use the network |
| Architectures (planned) | `linux/amd64`, `linux/arm64` |
| License | MIT |

## Build locally

From the `mcp/` directory:

```bash
docker build -t owasp-hunting:local .
docker run --rm owasp-hunting:local --version
```

Pass build metadata if you want the labels to be meaningful:

```bash
docker build -t owasp-hunting:local \
  --build-arg VERSION=1.0.4 \
  --build-arg REVISION="$(git rev-parse HEAD)" \
  --build-arg CREATED="$(date -u +%Y-%m-%dT%H:%M:%SZ)" .
```

## Build the index

The index is built from the mounted checkout into the `/data` volume. Run this once, and again after the repository changes:

```bash
docker volume create owasp-hunting-data
docker run --rm \
  -v /path/to/OWASP-Hunting:/repo:ro \
  -v owasp-hunting-data:/data \
  owasp-hunting:local index build --repo /repo
```

On Windows (Docker Desktop, Linux containers), use a forward-slash path such as `D:/Projects/OWASP-Hunting:/repo:ro`.

## Run the server

The MCP server speaks over STDIO, so run it interactively from an MCP client. Most clients start the container for you. A client configuration looks like this:

```json
{
  "mcpServers": {
    "owasp-hunting": {
      "command": "docker",
      "args": [
        "run", "--rm", "-i",
        "--read-only", "--tmpfs", "/tmp",
        "--cap-drop=ALL", "--security-opt=no-new-privileges", "--network=none",
        "-v", "/path/to/OWASP-Hunting:/repo:ro",
        "-v", "owasp-hunting-data:/data",
        "owasp-hunting:local"
      ]
    }
  }
}
```

Keep `-i` so STDIO stays open. Do not add `-t`: a pseudo-terminal corrupts the protocol stream.

## Check the image

```bash
docker run --rm -v owasp-hunting-data:/data -v /path/to/OWASP-Hunting:/repo:ro \
  --read-only --tmpfs /tmp --cap-drop=ALL --security-opt=no-new-privileges --network=none \
  owasp-hunting:local doctor --repo /repo
```

`doctor` checks the environment, the configuration and the index. Exit code 0 means every check passed; 7 means at least one check failed, and its message says which.

## Security configuration

The image is built to run with these restrictions. All of them have been designed in, and the container tests exercise them where Docker is available:

- **Non-root.** Runs as UID/GID `10001`, with no login shell.
- **Read-only root filesystem.** Use `--read-only`. The writable paths are `/data` (a volume) and `/tmp` (use `--tmpfs /tmp`).
- **No capabilities.** Use `--cap-drop=ALL`. The server needs none.
- **No privilege escalation.** Use `--security-opt=no-new-privileges`.
- **No network.** Use `--network=none`. Search and indexing are offline. Model provisioning needs the network, so do it outside the container (see below).
- **No secrets in the image.** The build context excludes `.env`, keys, certificates and credentials (see `.dockerignore`). The container tests search the image for secret-looking files.
- **No Docker socket, no privileged mode, no published ports.** The server uses STDIO only.

Legitimate exceptions:
- **Model provisioning** (`models provision --hub`) downloads models and needs the network. Run it in a separate, networked container or on the host, then mount the model folder at `/data/models`.

## Image metadata

The image carries the standard OCI labels: `title`, `description`, `source`, `url`, `documentation`, `version`, `revision`, `created`, `licenses` and `vendor`. Build arguments `VERSION`, `REVISION` and `CREATED` fill in the version-specific labels. Check them with:

```bash
docker image inspect owasp-hunting:local --format '{{json .Config.Labels}}'
```

## Supply-chain checks

| Check | Where | Behaviour |
|---|---|---|
| Container test suite | `.github/workflows/docker-ci.yml` | Builds the image and runs `tests/compatibility/test_container.py` |
| Vulnerability scan (Trivy) | `docker-ci.yml`, and before any publish | Fails on CRITICAL or HIGH findings that have a fix available |
| SBOM (SPDX) | `docker-ci.yml`; and as an attestation on publish | Uploaded as a workflow artifact |
| Build provenance | `docker-publish.yml` (`provenance: mode=max`) | Attached to the pushed image |
| Dependency lock | `uv export --frozen` in the Dockerfile | Runtime installs exactly the versions in `uv.lock` |

To run the scan yourself:

```bash
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:latest image --severity CRITICAL,HIGH owasp-hunting:local
```

Mounting the Docker socket is required for this scanner. Do not run the **server** container with it. The scanner tag `latest` is not pinned; pin it to a version before relying on this command in a release process.

## Platforms

- **Linux** (Docker Engine): supported.
- **macOS** (Docker Desktop): supported in principle; not yet tested.
- **Windows** (Docker Desktop with Linux containers): the image is a Linux image. Use Linux containers, and use forward-slash host paths in `-v`. Native Windows containers are not supported.

Architectures: the workflow is configured for `linux/amd64` and `linux/arm64`. Only the amd64 build is exercised by CI in this repository until the publish workflow is enabled.

## Measured results

Not yet measured. The image has not been built in the environment where this document was written, because no Docker daemon was available. Sizes, build times, startup times and memory figures will be added from a real build.

## Updating the base image

`python:3.12-slim-bookworm` is a tag, so it moves when Docker Hub updates it. Before a release:

1. Pull the current tag and note its digest: `docker pull python:3.12-slim-bookworm`, then `docker image inspect --format '{{index .RepoDigests 0}}' python:3.12-slim-bookworm`.
2. Rebuild and run the container tests.
3. Record the digest in the release notes. Pinning the digest in the Dockerfile is the next hardening step, and should be done by a maintainer with network access.

## Maintainer release procedure

1. Update the version in `pyproject.toml` and `src/owasp_hunting_mcp/__init__.py`. They must match.
2. Update `CHANGELOG.md`.
3. Run `uv run pytest --cov --cov-fail-under=90` and `uv build`.
4. Build the image locally and run the container tests (`OWASP_HUNTING_IMAGE=owasp-hunting:local uv run pytest tests/compatibility/test_container.py`).
5. Merge to `main`. `docker-ci.yml` must pass.
6. Tag the release `vX.Y.Z`. Publishing is manual, and requires the authorization steps in the next section.

## Publishing to GHCR (not yet authorized)

`docker-publish.yml` publishes only when all of these hold:

- It is started manually with the confirmation text `PUBLISH-GHCR`.
- The repository variable `ENABLE_GHCR_PUBLISH` is `true`. Administrators set it, and only after OWASP has authorized publication.
- The run is in `OWASP/OWASP-Hunting` and ref is a release tag `vMAJOR.MINOR.PATCH[-pre]`.
- The tag matches the package version.
- The test suite passes.
- A local amd64 build passes the Trivy scan. Only then is the multi-architecture build pushed, with provenance and SBOM.

Tags: `X.Y.Z`, `X.Y`, `X`, and `latest`. `latest` and `X` are not published for pre-release tags (those containing `-`).

Organization-level prerequisites (to be confirmed by OWASP administrators, not changed by this repository):

- GitHub Packages is enabled for the organization, and members may create container packages.
- The `OWASP/OWASP-Hunting` repository has Actions enabled, with `GITHUB_TOKEN` permission to write packages.
- The `owasp-hunting` package is linked to this repository and has the intended visibility (public, for anonymous pulls).
- A package administrator can manage the package.

No personal access token is required or used.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `No index is active` | Run `index build` into the `/data` volume (see above). |
| `Repository directory does not exist` | The `/repo` mount is missing or wrong. Check the `-v` path. |
| Exit code 7 from `doctor` | A check failed. Read the `[FAIL]` line. |
| Client hangs at start | A `-t` flag was added, or the image is still being pulled. Remove `-t`. |
| `permission denied` on `/data` | The volume is owned by another user. Recreate the volume, or `chown` it to `10001`. |
