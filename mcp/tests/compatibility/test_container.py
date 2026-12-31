"""Container image checks.

Static checks run everywhere: they read the Dockerfile and .dockerignore and enforce the security
and packaging rules. Runtime checks build the image and run it; they are skipped unless a Docker
daemon that runs Linux containers is reachable. CI runs them on Linux; a workstation without
Docker, or a daemon in Windows-containers mode such as the GitHub Windows runner, skips them.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from owasp_hunting_mcp.config import ENV_ALIASES, ENV_PREFIX, FIELD_NAMES

MCP_ROOT = Path(__file__).resolve().parents[2]
DOCKERFILE = MCP_ROOT / "Dockerfile"
DOCKERIGNORE = MCP_ROOT / ".dockerignore"
IMAGE = os.environ.get("OWASP_HUNTING_IMAGE", "owasp-hunting:test")
UID = "10001"


def _package_version() -> str:
    import tomllib

    with (MCP_ROOT / "pyproject.toml").open("rb") as handle:
        return str(tomllib.load(handle)["project"]["version"])


def _instructions(text: str) -> list[tuple[str, str]]:
    """Return (INSTRUCTION, argument) pairs, joining backslash continuations."""
    joined = re.sub(r"\\\n\s*", " ", text)
    out: list[tuple[str, str]] = []
    for line in joined.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        keyword, _, rest = stripped.partition(" ")
        out.append((keyword.upper(), rest))
    return out


@pytest.fixture(scope="module")
def dockerfile() -> str:
    return DOCKERFILE.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def instructions(dockerfile: str) -> list[tuple[str, str]]:
    return _instructions(dockerfile)


def test_base_image_is_pinned_to_python_312_slim(instructions) -> None:  # type: ignore[no-untyped-def]
    froms = [arg for kw, arg in instructions if kw == "FROM"]
    assert froms, "no FROM instruction"
    assert all("python:3.12-slim" in f or "${PYTHON_IMAGE}" in f for f in froms)


def test_runtime_runs_as_numeric_non_root_user(instructions) -> None:  # type: ignore[no-untyped-def]
    users = [arg for kw, arg in instructions if kw == "USER"]
    assert users, "no USER instruction"
    assert users[-1] == f"{UID}:{UID}"


def test_entrypoint_is_exec_form_and_cmd_defaults_to_serve(instructions) -> None:  # type: ignore[no-untyped-def]
    entry = [arg for kw, arg in instructions if kw == "ENTRYPOINT"][-1]
    cmd = [arg for kw, arg in instructions if kw == "CMD"][-1]
    assert json.loads(entry) == ["owasp-hunting-mcp"]
    assert json.loads(cmd) == ["serve"]


def test_required_oci_labels_present(dockerfile: str) -> None:
    for key in (
        "org.opencontainers.image.title",
        "org.opencontainers.image.description",
        "org.opencontainers.image.source",
        "org.opencontainers.image.url",
        "org.opencontainers.image.documentation",
        "org.opencontainers.image.version",
        "org.opencontainers.image.revision",
        "org.opencontainers.image.licenses",
        "org.opencontainers.image.created",
        "org.opencontainers.image.vendor",
    ):
        assert key in dockerfile, key
    assert 'org.opencontainers.image.source="https://github.com/OWASP/OWASP-Hunting"' in dockerfile
    assert 'org.opencontainers.image.licenses="MIT"' in dockerfile


def test_no_credentials_or_secret_style_env(instructions) -> None:  # type: ignore[no-untyped-def]
    env_names = []
    for kw, arg in instructions:
        if kw == "ENV":
            env_names += re.findall(r"([A-Z_][A-Z0-9_]*)=", arg)
    secret_like = [n for n in env_names if re.search(r"TOKEN|PASSWORD|SECRET|API_?KEY|PRIVATE", n)]
    assert secret_like == []


def test_runtime_installs_no_network_or_build_tools(dockerfile: str) -> None:
    runtime = dockerfile.split("FROM ${PYTHON_IMAGE} AS runtime", 1)[1]
    for tool in ("curl", "wget", "git ", "openssh", "gcc", "build-essential"):
        assert tool not in runtime, tool


def test_dependencies_come_from_the_lock_file(dockerfile: str) -> None:
    assert "uv export --frozen" in dockerfile
    assert "--no-emit-project" in dockerfile


def test_wheel_is_validated_before_install(dockerfile: str) -> None:
    assert "zipfile" in dockerfile
    assert "owasp_hunting_mcp/models/response.py" in dockerfile


def test_dockerignore_excludes_secrets_and_caches() -> None:
    lines = {
        line.strip()
        for line in DOCKERIGNORE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }
    for required in (".git", ".venv", "__pycache__", "*.pyc", ".env", ".env.*", "*.pem", "*.key"):
        assert required in lines or f"**/{required}" in lines, required


def test_dockerignore_does_not_exclude_package_source() -> None:
    """Anchored patterns only: a bare models pattern would drop the models subpackage."""
    lines = {
        line.strip()
        for line in DOCKERIGNORE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }
    assert "models" not in lines
    assert "index" not in lines
    assert "cache" not in lines
    for needed in ("README.md", "LICENSE"):
        assert needed not in lines


def test_build_stage_only_copies_packaging_inputs(dockerfile: str) -> None:
    build = dockerfile.split("AS build", 1)[1].split("AS runtime", 1)[0]
    copies = re.findall(r"^COPY (.+)$", build, flags=re.MULTILINE)
    flattened = " ".join(copies)
    assert "COPY pyproject.toml uv.lock README.md LICENSE" in build
    assert ".git" not in flattened
    assert "tests" not in flattened


def test_every_docker_env_name_is_a_real_setting(instructions) -> None:  # type: ignore[no-untyped-def]
    """A misspelled variable would be silently ignored in the image; catch it here."""
    names = []
    for kw, arg in instructions:
        if kw == "ENV":
            names += re.findall(r"(OWASP_HUNTING_[A-Z0-9_]+)=", arg)
    assert names, "no OWASP_HUNTING_* variables found"
    for name in names:
        if name in ENV_ALIASES:
            continue
        assert name.startswith(ENV_PREFIX), name
        assert name[len(ENV_PREFIX) :].lower() in FIELD_NAMES, name


# ----------------------------------------------------------------------------- runtime checks


def _docker_available() -> bool:
    """True when a Docker daemon is reachable and runs Linux containers.

    The image is Linux-only. A daemon in Windows-containers mode (the default on GitHub's
    Windows runners) answers ``docker info`` but cannot build it, so it counts as unavailable.
    """
    if shutil.which("docker") is None:
        return False
    probe = subprocess.run(
        ["docker", "info", "--format", "{{.OSType}}"],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    return probe.returncode == 0 and probe.stdout.strip() == "linux"


_NO_DOCKER = "no Docker daemon running Linux containers is reachable"
docker_only = pytest.mark.skipif(not _docker_available(), reason=_NO_DOCKER)


def _run(*args: str, timeout: int = 600) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", *args], capture_output=True, text=True, check=False, timeout=timeout
    )


@pytest.fixture(scope="module")
def built_image() -> str:
    if not _docker_available():
        pytest.skip(_NO_DOCKER)
    result = _run("build", "-t", IMAGE, str(MCP_ROOT))
    assert result.returncode == 0, result.stderr[-2000:]
    return IMAGE


@docker_only
def test_image_reports_package_version(built_image: str) -> None:
    result = _run("run", "--rm", built_image, "--version")
    assert result.returncode == 0, result.stderr
    assert _package_version() in result.stdout


@docker_only
def test_image_runs_as_non_root(built_image: str) -> None:
    result = _run("run", "--rm", "--entrypoint", "id", built_image, "-u")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == UID


@docker_only
def test_image_works_with_hardened_runtime_flags(built_image: str) -> None:
    """Read-only root filesystem, no capabilities, no new privileges, no network."""
    result = _run(
        "run",
        "--rm",
        "--read-only",
        "--tmpfs",
        "/tmp",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--network=none",
        "-v",
        f"{MCP_ROOT.parent}:/repo:ro",
        built_image,
        "doctor",
        "--repo",
        "/repo",
    )
    # doctor may report an index problem on a fresh /data volume; it must not crash.
    assert result.returncode in (0, 7), result.stderr[-2000:]
    assert "Traceback" not in result.stderr


@docker_only
def test_image_has_no_embedded_secret_files(built_image: str) -> None:
    result = _run(
        "run",
        "--rm",
        "--entrypoint",
        "sh",
        built_image,
        "-c",
        # Public CA bundles shipped by the base image and by pip's vendored certifi are not secrets.
        "find / -xdev \\( -name '*.pem' -o -name '*.key' -o -name '.env' "
        "-o -name 'id_rsa*' \\) "
        "-not -path '/etc/ssl/certs/*' -not -path '/usr/share/ca-certificates/*' "
        "-not -path '/usr/lib/ssl/cert.pem' -not -path '*/_vendor/certifi/cacert.pem' "
        "2>/dev/null | head -20",
    )
    assert result.returncode == 0
    assert result.stdout.strip() == ""


@docker_only
def test_image_labels_match_the_package(built_image: str) -> None:
    result = _run("image", "inspect", built_image, "--format", "{{json .Config.Labels}}")
    assert result.returncode == 0, result.stderr
    labels = json.loads(result.stdout)
    assert labels["org.opencontainers.image.source"] == "https://github.com/OWASP/OWASP-Hunting"
    assert labels["org.opencontainers.image.licenses"] == "MIT"


@pytest.mark.parametrize(
    ("returncode", "stdout", "expected"),
    [
        (0, "linux\n", True),
        (0, "windows\n", False),
        (1, "", False),
    ],
)
def test_docker_available_requires_a_linux_daemon(
    monkeypatch: pytest.MonkeyPatch, returncode: int, stdout: str, expected: bool
) -> None:
    calls: list[list[str]] = []

    def fake_run(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args, returncode, stdout=stdout, stderr="")

    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/bin/docker")
    monkeypatch.setattr(subprocess, "run", fake_run)
    assert _docker_available() is expected
    assert calls == [["docker", "info", "--format", "{{.OSType}}"]]


def test_docker_available_without_the_docker_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    assert _docker_available() is False
