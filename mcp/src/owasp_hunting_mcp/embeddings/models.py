"""Known optional models, explicit provisioning and integrity verification.

Models are never downloaded during MCP requests. ``owasp-hunting-mcp models provision``
fetches them once (network required) or copies them from a local directory; afterwards
the server runs offline. Every file's SHA-256 is recorded in ``model_manifest.json`` and
re-verified before a model is loaded.
"""

from __future__ import annotations

import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from owasp_hunting_mcp.exceptions import BackendUnavailableError, ConfigurationError
from owasp_hunting_mcp.indexing.storage import read_json, write_json
from owasp_hunting_mcp.ingestion.fingerprint import sha256_bytes

MANIFEST = "model_manifest.json"
ALLOWED_LICENSES = frozenset({"mit", "apache-2.0", "bsd-3-clause"})


@dataclass(frozen=True)
class ModelSpec:
    name: str
    role: str  # "embedding" | "reranker"
    repo_id: str  # ONNX conversion mirror on the Hub
    base_model: str  # upstream model the conversion comes from
    upstream_repo_id: str  # where the license is declared
    files: dict[str, str]  # local name -> path in the source repository
    expected_license: str
    pooling: str = "cls"
    query_prefix: str = ""
    max_length: int = 512
    dimensions: int | None = None


KNOWN_MODELS: dict[str, ModelSpec] = {
    "bge-small-en-v1.5": ModelSpec(
        name="bge-small-en-v1.5",
        role="embedding",
        repo_id="Xenova/bge-small-en-v1.5",
        base_model="BAAI/bge-small-en-v1.5",
        upstream_repo_id="BAAI/bge-small-en-v1.5",
        files={"model.onnx": "onnx/model_quantized.onnx", "tokenizer.json": "tokenizer.json"},
        expected_license="mit",
        pooling="cls",
        query_prefix="Represent this sentence for searching relevant passages: ",
        max_length=512,
        dimensions=384,
    ),
    "ms-marco-MiniLM-L-6-v2": ModelSpec(
        name="ms-marco-MiniLM-L-6-v2",
        role="reranker",
        repo_id="Xenova/ms-marco-MiniLM-L-6-v2",
        base_model="cross-encoder/ms-marco-MiniLM-L6-v2",
        upstream_repo_id="cross-encoder/ms-marco-MiniLM-L6-v2",
        files={"model.onnx": "onnx/model_quantized.onnx", "tokenizer.json": "tokenizer.json"},
        expected_license="apache-2.0",
        max_length=512,
    ),
}


def spec_for(name: str) -> ModelSpec:
    try:
        return KNOWN_MODELS[name]
    except KeyError:
        raise ConfigurationError(
            f"Unknown model {name!r}. Known models: {', '.join(sorted(KNOWN_MODELS))}"
        ) from None


def model_path(models_root: Path, name: str) -> Path:
    return models_root / name


def _hash_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def write_manifest(target: Path, spec: ModelSpec, source: dict[str, Any], license_id: str) -> None:
    files = {
        local: {"sha256": _hash_file(target / local), "bytes": (target / local).stat().st_size}
        for local in spec.files
    }
    write_json(
        target / MANIFEST,
        {
            "name": spec.name,
            "role": spec.role,
            "base_model": spec.base_model,
            "license": license_id,
            "source": source,
            "files": files,
            "pooling": spec.pooling,
            "query_prefix": spec.query_prefix,
            "max_length": spec.max_length,
            "dimensions": spec.dimensions,
            "provisioned_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        },
    )


def verify_model(models_root: Path, name: str) -> dict[str, Any]:
    """Return the manifest if every file is present and matches its recorded SHA-256."""
    target = model_path(models_root, name)
    if not (target / MANIFEST).is_file():
        raise BackendUnavailableError(
            f"Model {name} is not provisioned. Run: owasp-hunting-mcp models provision {name}"
        )
    manifest = read_json(target / MANIFEST, max_bytes=1024 * 1024)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), dict):
        raise BackendUnavailableError(f"Model manifest for {name} is malformed.")
    if str(manifest.get("license", "")).lower() not in ALLOWED_LICENSES:
        raise BackendUnavailableError(f"Model {name} has an unapproved license.")
    for local, info in manifest["files"].items():
        path = target / local
        if Path(local).name != local or not path.is_file():
            raise BackendUnavailableError(f"Model file {local} for {name} is missing.")
        if _hash_file(path) != info.get("sha256"):
            raise BackendUnavailableError(f"Model file {local} for {name} failed integrity check.")
    return manifest


def provision_from_directory(
    models_root: Path, name: str, source_dir: Path, license_id: str
) -> Path:
    """Copy model files from a local directory (offline provisioning)."""
    spec = spec_for(name)
    if license_id.lower() not in ALLOWED_LICENSES:
        raise ConfigurationError(f"License {license_id!r} is not in the allowed list.")
    target = model_path(models_root, name)
    target.mkdir(parents=True, exist_ok=True)
    for local, remote in spec.files.items():
        candidate = source_dir / remote
        if not candidate.is_file():
            candidate = source_dir / local
        if not candidate.is_file():
            raise ConfigurationError(f"{source_dir} does not contain {remote} or {local}.")
        shutil.copyfile(candidate, target / local)
    write_manifest(target, spec, {"type": "directory"}, license_id.lower())
    return target


def provision_from_hub(
    models_root: Path, name: str, revision: str | None = None
) -> Path:  # pragma: no cover - network
    """Download pinned files from the Hugging Face Hub (explicit, one-time, needs network).

    The license is read from the *upstream* model (the ONNX mirror often declares none) and must
    match the spec's expected license and the allow-list. Both revisions are recorded.
    """
    try:
        from huggingface_hub import HfApi, hf_hub_download
    except ImportError:
        raise BackendUnavailableError(
            "Install the neural extra first: uv sync --extra neural"
        ) from None
    spec = spec_for(name)
    api = HfApi()
    upstream = api.model_info(spec.upstream_repo_id)
    card = getattr(upstream, "card_data", None) or getattr(upstream, "cardData", None) or {}
    license_id = str(
        card.get("license", "") if isinstance(card, dict) else getattr(card, "license", "")
    ).lower()
    if license_id != spec.expected_license or license_id not in ALLOWED_LICENSES:
        raise ConfigurationError(
            f"{spec.upstream_repo_id} reports license {license_id or 'unknown'!r}; expected "
            f"{spec.expected_license!r}. Refusing to provision."
        )
    mirror = api.model_info(spec.repo_id, revision=revision)
    target = model_path(models_root, name)
    target.mkdir(parents=True, exist_ok=True)
    for local, remote in spec.files.items():
        downloaded = hf_hub_download(spec.repo_id, remote, revision=mirror.sha)
        shutil.copyfile(downloaded, target / local)
    write_manifest(
        target,
        spec,
        {
            "type": "huggingface",
            "repo_id": spec.repo_id,
            "revision": mirror.sha,
            "upstream_repo_id": spec.upstream_repo_id,
            "upstream_revision": upstream.sha,
        },
        license_id,
    )
    return target
