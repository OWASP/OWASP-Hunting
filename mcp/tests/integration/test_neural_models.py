"""Real ONNX models (BGE embedder, MS MARCO cross-encoder).

Skipped unless the neural extra is installed and both models are provisioned in the directory
named by OWASP_HUNTING_MCP_MODEL_DIR. These run the actual inference path, not a stub.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pytest

from owasp_hunting_mcp.config import Settings, resolve_paths
from owasp_hunting_mcp.embeddings.models import model_path, verify_model
from owasp_hunting_mcp.embeddings.onnx import neural_dependencies_available
from owasp_hunting_mcp.embeddings.runtime import load_neural

EMBED = "bge-small-en-v1.5"
RERANK = "ms-marco-MiniLM-L-6-v2"


def _models_dir() -> Path:
    raw = os.environ.get("OWASP_HUNTING_MCP_MODEL_DIR")
    if not raw:
        pytest.skip("set OWASP_HUNTING_MCP_MODEL_DIR to a directory with provisioned models")
    return Path(raw)


@pytest.fixture(scope="module")
def runtime():  # type: ignore[no-untyped-def]
    if not neural_dependencies_available():
        pytest.skip("neural extra not installed (uv sync --extra neural)")
    models = _models_dir()
    try:
        verify_model(models, EMBED)
        verify_model(models, RERANK)
    except Exception as exc:  # not provisioned or integrity failure
        pytest.skip(f"models not provisioned: {exc}")
    settings = Settings(
        repository_dir=Path(os.environ["OWASP_HUNTING_REPO_PATH"])
        if os.environ.get("OWASP_HUNTING_REPO_PATH")
        else None,
        index_dir=Path(os.environ["OWASP_HUNTING_MCP_INDEX_DIR"])
        if os.environ.get("OWASP_HUNTING_MCP_INDEX_DIR")
        else None,
        model_dir=models,
        neural_enabled=True,
        rerank_enabled=True,
        neural_model_name=EMBED,
        rerank_model_name=RERANK,
    )
    paths = resolve_paths(settings)
    rt = load_neural(settings, paths, want_rerank=True)
    assert rt.embedder is not None, rt.embedder_reason
    assert rt.reranker is not None, rt.reranker_reason
    yield rt
    rt.reranker.close()


def test_embeddings_are_normalized_and_deterministic(runtime) -> None:  # type: ignore[no-untyped-def]
    emb = runtime.embedder
    vectors = emb.encode(["session fixation", "cross site scripting"])
    assert vectors.shape == (2, 384)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-3)
    alone_a = emb.encode(["session fixation"])[0]
    alone_b = emb.encode(["session fixation"])[0]
    # Same input alone is bit-identical. Batching with a longer text pads the input and
    # shifts the vector slightly (measured cosine ~0.997), so compare with a cosine bound.
    assert np.array_equal(alone_a, alone_b)
    assert float(vectors[0] @ alone_a) > 0.99


def test_embeddings_rank_related_text_closer(runtime) -> None:  # type: ignore[no-untyped-def]
    emb = runtime.embedder
    q = emb.encode_query("steal a logged in user's session cookie")
    docs = emb.encode(
        [
            "Session fixation: reuse a pre-authentication session identifier after login.",
            "SQL injection: concatenating input into a database query string.",
        ]
    )
    scores = docs @ q
    assert scores[0] > scores[1]


def test_empty_batch_and_empty_input(runtime) -> None:  # type: ignore[no-untyped-def]
    assert runtime.embedder.encode([]).shape == (0, 0)


def test_cross_encoder_prefers_relevant_passage(runtime) -> None:  # type: ignore[no-untyped-def]
    scores = runtime.reranker.score(
        "time based blind sql injection",
        [
            "Time-based blind SQL injection uses SLEEP() to infer results from delay.",
            "Chocolate chip cookie recipe with brown sugar.",
        ],
        budget_s=30.0,
    )
    assert scores is not None
    assert scores[0] > scores[1]


def test_cross_encoder_respects_latency_budget(runtime) -> None:  # type: ignore[no-untyped-def]
    # A zero budget cannot be met by any real inference, so the scorer must return None.
    assert runtime.reranker.score("query", ["passage"], budget_s=0.0) is None


def test_mean_pooling_path_runs(runtime) -> None:  # type: ignore[no-untyped-def]
    from owasp_hunting_mcp.embeddings.onnx import OnnxEmbedder

    manifest = dict(verify_model(_models_dir(), EMBED))
    manifest["pooling"] = "mean"
    directory = model_path(_models_dir(), EMBED)
    mean = OnnxEmbedder(directory, manifest, threads=1)
    out = mean.encode(["mean pooled text"])
    assert out.shape == (1, 384)
    assert np.isclose(np.linalg.norm(out[0]), 1.0, atol=1e-3)


def test_disabled_neural_reports_reason(settings, paths) -> None:  # type: ignore[no-untyped-def]
    rt = load_neural(settings, paths, want_rerank=True)
    assert rt.embedder is None and rt.embedder_reason


def test_incremental_neural_update_reuses_unchanged_vectors(
    tmp_path: Path, repo: Path, settings
) -> None:  # type: ignore[no-untyped-def]
    """An incremental update must reuse vectors of unchanged chunks and embed only new content."""
    from owasp_hunting_mcp.config import resolve_paths
    from owasp_hunting_mcp.indexing import snapshot as snap
    from owasp_hunting_mcp.indexing.builder import build_index

    models = _models_dir()
    if not neural_dependencies_available():
        pytest.skip("neural extra not installed (uv sync --extra neural)")
    try:
        verify_model(models, EMBED)
    except Exception as exc:
        pytest.skip(f"models not provisioned: {exc}")
    neural_settings = settings.model_copy(
        update={
            "neural_enabled": True,
            "model_dir": models,
            "neural_model_name": EMBED,
            "index_dir": tmp_path / "neural-index",
        }
    )
    neural_paths = resolve_paths(neural_settings)
    first = build_index(neural_paths, neural_settings, incremental=False, force=True)
    assert (
        "neural"
        in snap.read_manifest(snap.snapshot_dir(neural_paths.index_root, first.version))["backends"]
    )

    # Change one document; every other chunk's vector should come from the previous build.
    target = repo / "XSS" / "README.md"
    target.write_text(
        target.read_text(encoding="utf-8") + "\nNew note about DOM sinks.\n", encoding="utf-8"
    )
    second = build_index(neural_paths, neural_settings, incremental=True, force=False)
    assert second.action == "built"
    assert second.chunks_reused > 0
    loaded = snap.load_current(neural_paths.index_root, neural_settings, verify=True)
    assert loaded is not None
    try:
        assert loaded.doc_embeddings is not None
        assert loaded.doc_embeddings.shape[0] == len(loaded.documents)
    finally:
        loaded.close()
