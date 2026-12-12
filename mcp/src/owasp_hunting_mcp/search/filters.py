"""Metadata filters as boolean document masks, cached per (category, kind)."""

from __future__ import annotations

import threading

import numpy as np

from owasp_hunting_mcp.exceptions import InvalidRequestError
from owasp_hunting_mcp.ingestion.parser import Chunk
from owasp_hunting_mcp.retrieval.base import BoolArray

KINDS = frozenset(
    {"payload", "readme", "category_doc", "project_doc", "changelog", "release_notes"}
)
_MAX_CACHED_MASKS = 128


class MaskCache:
    def __init__(self, documents: list[Chunk]) -> None:
        self._documents = documents
        self._categories = {c.category.casefold(): c.category for c in documents}
        self._masks: dict[tuple[str | None, str | None], BoolArray] = {}
        self._lock = threading.Lock()

    def known_categories(self) -> list[str]:
        return sorted(self._categories.values())

    def resolve_category(self, category: str | None) -> str | None:
        if category is None or not category.strip():
            return None
        found = self._categories.get(category.strip().casefold())
        if found is None:
            raise InvalidRequestError(f"Unknown category: {category!r}. Use list_categories.")
        return found

    def mask(self, category: str | None, kind: str | None) -> BoolArray | None:
        cat = self.resolve_category(category)
        if kind is not None and kind not in KINDS:
            raise InvalidRequestError(f"Unknown document kind: {kind!r}.")
        if cat is None and kind is None:
            return None
        key = (cat, kind)
        with self._lock:
            cached = self._masks.get(key)
            if cached is not None:
                return cached
        mask = np.fromiter(
            (
                (cat is None or d.category == cat) and (kind is None or d.kind == kind)
                for d in self._documents
            ),
            dtype=np.bool_,
            count=len(self._documents),
        )
        with self._lock:
            if len(self._masks) >= _MAX_CACHED_MASKS:
                self._masks.clear()
            self._masks[key] = mask
        return mask
