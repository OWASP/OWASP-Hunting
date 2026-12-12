"""CPU ONNX Runtime inference for embedding and cross-encoder models (optional extra)."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from owasp_hunting_mcp.exceptions import BackendUnavailableError


def neural_dependencies_available() -> bool:
    try:
        import onnxruntime  # noqa: F401
        import tokenizers  # noqa: F401
    except ImportError:
        return False
    return True


def _session(model_file: Path, threads: int) -> Any:
    try:
        import onnxruntime as ort
    except ImportError:
        raise BackendUnavailableError("onnxruntime is not installed (neural extra).") from None
    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    options.log_severity_level = 3
    return ort.InferenceSession(
        str(model_file), sess_options=options, providers=["CPUExecutionProvider"]
    )


def _tokenizer(path: Path, max_length: int) -> Any:
    try:
        from tokenizers import Tokenizer
    except ImportError:
        raise BackendUnavailableError("tokenizers is not installed (neural extra).") from None
    tok = Tokenizer.from_file(str(path))
    tok.enable_truncation(max_length=max_length)
    tok.enable_padding()
    return tok


class OnnxEmbedder:
    """Sentence embeddings with CLS pooling and L2 normalization (BGE convention)."""

    def __init__(
        self, model_dir: Path, manifest: dict[str, Any], threads: int, max_length: int = 256
    ) -> None:
        self._session = _session(model_dir / "model.onnx", threads)
        self._tokenizer = _tokenizer(
            model_dir / "tokenizer.json", min(max_length, int(manifest["max_length"]))
        )
        self._inputs = {i.name for i in self._session.get_inputs()}
        self.query_prefix: str = manifest.get("query_prefix", "")
        self.pooling: str = manifest.get("pooling", "cls")
        self.name: str = manifest["name"]
        self._lock = threading.Lock()

    def encode(self, texts: list[str], batch_size: int = 32) -> npt.NDArray[np.float32]:
        out = []
        for start in range(0, len(texts), batch_size):
            batch = self._tokenizer.encode_batch(texts[start : start + batch_size])
            ids = np.asarray([e.ids for e in batch], dtype=np.int64)
            mask = np.asarray([e.attention_mask for e in batch], dtype=np.int64)
            feeds = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self._inputs:
                feeds["token_type_ids"] = np.zeros_like(ids)
            with self._lock:
                hidden = self._session.run(None, feeds)[0]
            if self.pooling == "mean":
                weights = mask[..., None].astype(np.float32)
                pooled = (hidden * weights).sum(axis=1) / np.maximum(weights.sum(axis=1), 1e-9)
            else:
                pooled = hidden[:, 0]
            norms = np.linalg.norm(pooled, axis=1, keepdims=True)
            out.append((pooled / np.maximum(norms, 1e-12)).astype(np.float32))
        return np.vstack(out) if out else np.empty((0, 0), dtype=np.float32)

    def encode_query(self, text: str) -> npt.NDArray[np.float32]:
        return np.asarray(self.encode([self.query_prefix + text])[0], dtype=np.float32)


class OnnxCrossEncoder:
    """Cross-encoder relevance scores with a hard latency budget.

    Inference runs on one worker thread; on timeout ONNX Runtime is asked to terminate the
    run (RunOptions.terminate) so no runaway inference keeps the CPU busy.
    """

    def __init__(
        self, model_dir: Path, manifest: dict[str, Any], threads: int, max_length: int = 256
    ) -> None:
        import onnxruntime as ort

        self._ort = ort
        self._session = _session(model_dir / "model.onnx", threads)
        self._tokenizer = _tokenizer(model_dir / "tokenizer.json", max_length)
        self._inputs = {i.name for i in self._session.get_inputs()}
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="rerank")
        self.name: str = manifest["name"]

    def score(
        self, query: str, passages: list[str], budget_s: float
    ) -> npt.NDArray[np.float32] | None:
        batch = self._tokenizer.encode_batch([(query, p) for p in passages])
        ids = np.asarray([e.ids for e in batch], dtype=np.int64)
        mask = np.asarray([e.attention_mask for e in batch], dtype=np.int64)
        feeds = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in self._inputs:
            feeds["token_type_ids"] = np.asarray([e.type_ids for e in batch], dtype=np.int64)
        run_options = self._ort.RunOptions()
        future = self._executor.submit(self._session.run, None, feeds, run_options)
        try:
            logits = future.result(timeout=budget_s)[0]
        except FutureTimeout:
            run_options.terminate = True
            return None
        except Exception:  # ONNX Runtime raises its own error types
            return None
        return np.asarray(logits, dtype=np.float32).reshape(len(passages), -1)[:, 0]

    def close(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)
