"""Common, strongly typed contract for every retrieval backend."""

from __future__ import annotations

import abc
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar

import numpy as np
import numpy.typing as npt

from owasp_hunting_mcp.constants import ENGLISH_STOPWORDS, QUERY_EXPANSIONS

IntArray = npt.NDArray[np.int64]
FloatArray = npt.NDArray[np.float32]
BoolArray = npt.NDArray[np.bool_]

_WORD = re.compile(r"\w+")
_PAYLOAD_CHARS = set("<>\"'`(){}[];=$%&|\\/*")
MAX_TOKEN_CHARS = 40


def normalize_text(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold()


def _light_stem(token: str) -> str:
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 3 and token.endswith("s") and not token.endswith(("ss", "us", "is")):
        return token[:-1]
    return token


def tokenize(text: str) -> list[str]:
    """Lexical tokens shared by BM25 and LSA (documents and queries alike)."""
    tokens = []
    for raw in _WORD.findall(normalize_text(text)):
        for tok in raw.split("_"):
            if not tok or len(tok) > MAX_TOKEN_CHARS or tok in ENGLISH_STOPWORDS:
                continue
            if len(tok) == 1 and not tok.isdigit():
                continue
            tokens.append(_light_stem(tok))
    return tokens


def is_payload_like(text: str) -> bool:
    """Heuristic: queries with many markup/code characters look like payloads, not prose."""
    if not text:
        return False
    special = sum(1 for ch in text if ch in _PAYLOAD_CHARS)
    return special >= 2 and special / len(text) >= 0.08


@dataclass(frozen=True)
class PreparedQuery:
    text: str  # cleaned query as given
    tokens: tuple[str, ...]  # lexical tokens incl. abbreviation expansions
    payload_like: bool
    expanded_terms: tuple[str, ...] = ()

    @classmethod
    def from_text(cls, text: str) -> PreparedQuery:
        base = tokenize(text)
        expanded: list[str] = []
        for raw in _WORD.findall(normalize_text(text)):
            expansion = QUERY_EXPANSIONS.get(raw)
            if expansion:
                expanded.extend(tokenize(expansion))
        tokens = tuple(dict.fromkeys([*base, *expanded]))
        added = tuple(t for t in dict.fromkeys(expanded) if t not in base)
        return cls(
            text=text, tokens=tokens, payload_like=is_payload_like(text), expanded_terms=added
        )


@dataclass
class BackendHits:
    """Ranked document indices (best first) with backend-native scores."""

    indices: IntArray
    scores: FloatArray
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def empty(cls) -> BackendHits:
        return cls(np.empty(0, dtype=np.int64), np.empty(0, dtype=np.float32))

    def __len__(self) -> int:
        return int(self.indices.shape[0])


def top_k(scores: npt.NDArray[np.floating[Any]], k: int, mask: BoolArray | None) -> BackendHits:
    """Deterministic top-k: score descending, then document index ascending.

    Documents with a non-positive score are never returned.
    """
    if mask is not None:
        scores = np.where(mask, scores, 0.0)
    positive = np.flatnonzero(scores > 0)
    if positive.size == 0 or k <= 0:
        return BackendHits.empty()
    if positive.size > k:
        part = positive[np.argpartition(-scores[positive], k - 1)[:k]]
        threshold = float(np.min(scores[part]))
        # include every tie at the threshold so ordering stays deterministic
        positive = np.flatnonzero(scores >= threshold)
    order = np.lexsort((positive, -scores[positive]))
    chosen = positive[order][:k]
    return BackendHits(chosen.astype(np.int64), scores[chosen].astype(np.float32))


class RetrievalBackend(abc.ABC):
    """A search algorithm over the in-memory corpus. Implementations never touch disk
    at query time; ``load`` reads a validated snapshot once at startup."""

    name: ClassVar[str]

    @abc.abstractmethod
    def search(self, query: PreparedQuery, k: int, mask: BoolArray | None) -> BackendHits:
        """Return up to ``k`` hits restricted to ``mask`` (None = all documents)."""

    @abc.abstractmethod
    def save(self, directory: Path) -> list[str]:
        """Persist to ``directory``; return the relative file names written."""

    def describe(self) -> dict[str, Any]:
        return {"name": self.name}

    def close(self) -> None:  # noqa: B027 - optional hook
        """Release resources (model sessions, file handles)."""
