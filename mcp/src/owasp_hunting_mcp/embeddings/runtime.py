"""Optional neural components, loaded only when enabled, installed and verified.

Every failure returns ``None`` plus a human-readable reason, so callers can fall back to
the lexical and LSA backends and report the reason in the response.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from owasp_hunting_mcp.config import ResolvedPaths, Settings
from owasp_hunting_mcp.embeddings.models import model_path, verify_model
from owasp_hunting_mcp.embeddings.onnx import (
    OnnxCrossEncoder,
    OnnxEmbedder,
    neural_dependencies_available,
)
from owasp_hunting_mcp.exceptions import BackendUnavailableError


@dataclass
class NeuralRuntime:
    embedder: OnnxEmbedder | None
    embedder_reason: str | None
    reranker: OnnxCrossEncoder | None
    reranker_reason: str | None


def _load(paths: ResolvedPaths, name: str, threads: int, reranker: bool) -> tuple[Any, str | None]:
    if not neural_dependencies_available():
        return None, "neural extra is not installed (uv sync --extra neural)"
    try:
        manifest = verify_model(paths.models, name)
        directory = model_path(paths.models, name)
        cls = OnnxCrossEncoder if reranker else OnnxEmbedder
        return cls(directory, manifest, threads), None
    except BackendUnavailableError as exc:
        return None, str(exc)


def load_neural(
    settings: Settings, paths: ResolvedPaths, want_rerank: bool = False
) -> NeuralRuntime:
    if not settings.neural_enabled:
        return NeuralRuntime(None, "neural retrieval is disabled", None, "disabled")
    embedder, e_reason = _load(paths, settings.neural_model_name, settings.inference_threads, False)
    reranker: OnnxCrossEncoder | None = None
    r_reason: str | None = "reranking is disabled"
    if want_rerank and settings.rerank_enabled:
        reranker, r_reason = _load(
            paths, settings.rerank_model_name, settings.inference_threads, True
        )
    return NeuralRuntime(embedder, e_reason, reranker, r_reason)
