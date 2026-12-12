"""Exact matching with hash lookups.

Semantics (documented for clients):
* The whole query, whitespace-collapsed, equals one payload line (whitespace-collapsed),
  as the duplicate checker compares entries. Case-insensitive unless requested.
* Or the query equals a document ID, a repository-relative file path or a category name
  (case-insensitive). A path or category returns that file's / category README's chunks.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from owasp_hunting_mcp.exceptions import IndexDataError
from owasp_hunting_mcp.indexing.storage import read_json, write_json
from owasp_hunting_mcp.ingestion.parser import is_payload_entry
from owasp_hunting_mcp.retrieval.base import BackendHits, BoolArray, PreparedQuery, RetrievalBackend


def line_key(line: str) -> str:
    return " ".join(line.split())


class ExactBackend(RetrievalBackend):
    name = "exact"

    def __init__(
        self,
        lines: dict[str, list[list[int]]],
        identifiers: dict[str, list[int]],
        num_docs: int,
        case_sensitive_default: bool,
    ) -> None:
        self._lines = lines
        self._lines_ci: dict[str, list[list[int]]] = defaultdict(list)
        for key, postings in lines.items():
            self._lines_ci[key.casefold()].extend(postings)
        self._identifiers = identifiers
        self._num_docs = num_docs
        self.case_sensitive_default = case_sensitive_default
        for postings in lines.values():
            for doc, _line in postings:
                if not 0 <= doc < num_docs:
                    raise IndexDataError("Exact index references unknown documents.")

    @classmethod
    def build(
        cls,
        chunks: list[tuple[str, str, str, str, int, str]],
        case_sensitive_default: bool,
    ) -> ExactBackend:
        """``chunks``: (doc_id, path, category, kind, line_start, text) in document order."""
        lines: dict[str, list[list[int]]] = defaultdict(list)
        identifiers: dict[str, list[int]] = defaultdict(list)
        for doc, (doc_id, path, category, kind, line_start, text) in enumerate(chunks):
            identifiers[doc_id.casefold()].append(doc)
            identifiers[path.casefold()].append(doc)
            if kind == "readme":
                identifiers[category.casefold()].append(doc)
            if kind != "payload":
                continue
            for offset, line in enumerate(text.split("\n")):
                if is_payload_entry(line):
                    lines[line_key(line)].append([doc, line_start + offset])
        return cls(dict(lines), dict(identifiers), len(chunks), case_sensitive_default)

    @classmethod
    def load(cls, directory: Path, num_docs: int, case_sensitive_default: bool) -> ExactBackend:
        data = read_json(directory / "exact.json")
        if not isinstance(data, dict) or not {"lines", "identifiers"} <= set(data):
            raise IndexDataError("Exact index has an unexpected format.")
        return cls(data["lines"], data["identifiers"], num_docs, case_sensitive_default)

    def save(self, directory: Path) -> list[str]:
        write_json(
            directory / "exact.json", {"lines": self._lines, "identifiers": self._identifiers}
        )
        return ["exact.json"]

    def lookup_lines(self, text: str, case_sensitive: bool) -> list[list[int]]:
        key = line_key(text)
        return (
            self._lines.get(key, []) if case_sensitive else self._lines_ci.get(key.casefold(), [])
        )

    def search(
        self,
        query: PreparedQuery,
        k: int,
        mask: BoolArray | None,
        case_sensitive: bool | None = None,
    ) -> BackendHits:
        cs = self.case_sensitive_default if case_sensitive is None else case_sensitive
        matched_lines: dict[int, list[int]] = defaultdict(list)
        for doc, line in self.lookup_lines(query.text, cs):
            matched_lines[doc].append(line)
        docs = list(matched_lines)
        docs.extend(
            d for d in self._identifiers.get(query.text.casefold(), []) if d not in matched_lines
        )
        if mask is not None:
            docs = [d for d in docs if mask[d]]
        docs = docs[:k]
        if not docs:
            return BackendHits.empty()
        return BackendHits(
            np.asarray(docs, dtype=np.int64),
            np.ones(len(docs), dtype=np.float32),
            extra={
                "matched_lines": {d: sorted(matched_lines[d]) for d in docs if d in matched_lines}
            },
        )

    def describe(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "payload_lines": len(self._lines),
            "identifiers": len(self._identifiers),
            "case_sensitive_default": self.case_sensitive_default,
        }
