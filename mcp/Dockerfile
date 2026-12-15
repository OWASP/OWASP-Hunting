# syntax=docker/dockerfile:1.7
#
# OWASP Hunting MCP server: container image.
#
# Two stages. The build stage builds the wheel and exports the locked runtime dependencies.
# The runtime stage installs only those, as an unprivileged user, with no build tools.
#
# Runtime layout:
#   /repo   the OWASP Hunting checkout, mounted read-only by the operator
#   /data   index, cache and optional models (a writable volume)
#
# Build:  docker build -t owasp-hunting:local mcp
# Run:    see docs/docker.md

ARG PYTHON_IMAGE=python:3.12-slim-bookworm
ARG UV_VERSION=0.13.13

# ---------------------------------------------------------------- build stage
FROM ${PYTHON_IMAGE} AS build
ARG UV_VERSION
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_COMPILE_BYTECODE=0
RUN pip install --no-cache-dir "uv==${UV_VERSION}"
WORKDIR /src
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY src ./src
RUN uv build --wheel --out-dir /dist \
 && uv export --frozen --no-dev --no-emit-project --no-hashes --no-header --no-annotate \
        --output-file /dist/requirements.txt
# Validate the wheel before it is copied into the runtime image: it must contain the package,
# the models subpackage (a past packaging bug dropped it) and the console entry point.
RUN python - <<'PY'
import glob, sys, zipfile
wheel = glob.glob("/dist/*.whl")
assert len(wheel) == 1, f"expected one wheel, found {wheel}"
names = set(zipfile.ZipFile(wheel[0]).namelist())
required = [
    "owasp_hunting_mcp/cli.py",
    "owasp_hunting_mcp/models/response.py",
    "owasp_hunting_mcp/__init__.py",
]
missing = [name for name in required if name not in names]
if missing:
    sys.exit(f"wheel is missing: {missing}")
if not any(n.endswith("entry_points.txt") for n in names):
    sys.exit("wheel has no entry_points.txt")
print("wheel OK:", wheel[0])
PY

# ---------------------------------------------------------------- runtime stage
FROM ${PYTHON_IMAGE} AS runtime

# OCI image metadata. Values are injected by the build workflow; the defaults describe this
# repository and are not a release claim.
ARG VERSION=1.0.4
ARG REVISION=unknown
ARG CREATED=unknown
LABEL org.opencontainers.image.title="OWASP Hunting MCP" \
      org.opencontainers.image.description="Local, offline MCP server for source-attributed search over the OWASP Hunting payload and documentation collection." \
      org.opencontainers.image.source="https://github.com/OWASP/OWASP-Hunting" \
      org.opencontainers.image.url="https://owasp.org/projects/hunting" \
      org.opencontainers.image.documentation="https://github.com/OWASP/OWASP-Hunting/blob/main/mcp/docs/docker.md" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${REVISION}" \
      org.opencontainers.image.created="${CREATED}" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.vendor="OWASP Foundation"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    OWASP_HUNTING_REPO_PATH=/repo \
    OWASP_HUNTING_MCP_INDEX_DIR=/data/index \
    OWASP_HUNTING_MCP_CACHE_DIR=/data/cache \
    OWASP_HUNTING_MCP_MODEL_DIR=/data/models \
    OWASP_HUNTING_OFFLINE=1

# Apply Debian security updates published since the base image was built, so the image does not
# ship known-fixed vulnerabilities. The package lists are removed afterwards.
RUN apt-get update \
 && apt-get -y --no-install-recommends upgrade \
 && rm -rf /var/lib/apt/lists/*

# Fixed UID/GID so volume ownership is predictable across hosts. No login shell, no home secrets.
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --home-dir /home/app --create-home --shell /usr/sbin/nologin app \
 && mkdir -p /repo /data \
 && chown app:app /data

COPY --from=build /dist/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --no-compile -r /tmp/requirements.txt \
 && rm -f /tmp/requirements.txt

COPY --from=build /dist/*.whl /tmp/
RUN pip install --no-cache-dir --no-compile --no-deps /tmp/*.whl \
 && rm -f /tmp/*.whl \
 && owasp-hunting-mcp --version

USER 10001:10001
WORKDIR /home/app
VOLUME ["/data"]

# Exec form: signals reach the server directly and its exit code is passed through unchanged.
ENTRYPOINT ["owasp-hunting-mcp"]
CMD ["serve"]
