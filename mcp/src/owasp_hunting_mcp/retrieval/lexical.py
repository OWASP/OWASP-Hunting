"""BM25 lexical retrieval with SQLite FTS5.

The index is a standalone SQLite file inside the index snapshot. It is opened read-only at
query time. Query text is never concatenated into SQL: tokens are re-derived with the same
analyzer used at build time, validated against a strict word pattern and passed as one
parameter. Malformed input therefore cannot produce an FTS syntax error; sqlite errors are
still caught and reported as an empty result.
"""

from __future__ import annotations

import contextlib
import re
import sqlite3
import threading
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from owasp_hunting_mcp.exceptions import BackendUnavailableError, IndexDataError
from owasp_hunting_mcp.retrieval.base import (
    BackendHits,
    BoolArray,
    PreparedQuery,
    RetrievalBackend,
    tokenize,
)

FILE_NAME = "lexical.sqlite"
_SAFE_TOKEN = re.compile(r"^\w{1,40}$")
_PHRASE = re.compile(r'"([^"\n]{1,200})"')
MAX_FETCH = 5000
_TABLE_SQL = """
CREATE VIRTUAL TABLE chunks USING fts5(
    doc_idx UNINDEXED,
    title,
    section,
    body,
    tokenize = 'unicode61 remove_diacritics 2'
);
"""


def fts5_available() -> bool:
    try:
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
        conn.close()
    except sqlite3.Error:
        return False
    return True


def analyze(text: str) -> str:
    """Analyzer shared by indexing and querying: lowercase, stemmed, stopwords removed."""
    return " ".join(tokenize(text))


def build_query(query: PreparedQuery) -> str | None:
    """Build a safe FTS5 MATCH expression from tokens and quoted phrases.

    Every term is a double-quoted word (or phrase) made only of word characters, so no
    user-supplied FTS operator can reach the parser.
    """
    terms: list[str] = []
    for phrase in _PHRASE.findall(query.text):
        words = tokenize(phrase)
        if len(words) >= 2 and all(_SAFE_TOKEN.match(w) for w in words):
            terms.append('"' + " ".join(words) + '"')
    for token in query.tokens:
        if _SAFE_TOKEN.match(token):
            terms.append(f'"{token}"')
    if not terms:
        return None
    return " OR ".join(dict.fromkeys(terms))


class FTS5Backend(RetrievalBackend):
    name = "fts5"

    def __init__(
        self,
        conn: sqlite3.Connection,
        num_docs: int,
        title_weight: float,
        section_weight: float,
    ) -> None:
        self._conn = conn
        self._num_docs = num_docs
        self._title_weight = title_weight
        self._section_weight = section_weight
        self._lock = threading.Lock()  # one shared connection: serialize queries

    @classmethod
    def build(cls, path: Path, rows: Sequence[tuple[int, str, str, str]]) -> None:
        """Create the database. ``rows``: (doc_idx, title, section, text) per document."""
        if path.exists():
            path.unlink()
        conn = sqlite3.connect(path)
        try:
            conn.execute(_TABLE_SQL)
            conn.executemany(
                "INSERT INTO chunks (doc_idx, title, section, body) VALUES (?, ?, ?, ?)",
                [
                    (i, analyze(title), analyze(section), analyze(text))
                    for i, title, section, text in rows
                ],
            )
            conn.execute("INSERT INTO chunks(chunks) VALUES('optimize')")
            conn.commit()
        finally:
            conn.close()

    @classmethod
    def open(
        cls, path: Path, num_docs: int, title_weight: float, section_weight: float
    ) -> FTS5Backend:
        if not fts5_available():
            raise BackendUnavailableError("This Python build of SQLite lacks FTS5.")
        if not path.is_file():
            raise IndexDataError("Lexical index file is missing.")
        uri = path.resolve().as_uri() + "?mode=ro"
        try:
            conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
            try:
                check = conn.execute("PRAGMA quick_check").fetchone()
                count = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
                if check is None or check[0] != "ok":
                    raise IndexDataError("Lexical index failed the integrity check.")
                if int(count) != num_docs:
                    raise IndexDataError("Lexical index does not match the document store.")
            except BaseException:
                # A failing close must not replace the original error.
                with contextlib.suppress(sqlite3.Error):
                    conn.close()
                raise
        except sqlite3.Error as exc:
            raise IndexDataError(
                f"Lexical index could not be opened: {type(exc).__name__}"
            ) from None
        return cls(conn, num_docs, title_weight, section_weight)

    def search(self, query: PreparedQuery, k: int, mask: BoolArray | None) -> BackendHits:
        expr = build_query(query)
        if expr is None or k <= 0:
            return BackendHits.empty()
        limit = min(MAX_FETCH, max(k * 20, 500))
        try:
            with self._lock:
                rows = self._conn.execute(
                    "SELECT doc_idx, bm25(chunks, 0.0, ?, ?, 1.0) AS rank "
                    "FROM chunks WHERE chunks MATCH ? ORDER BY rank LIMIT ?",
                    (self._title_weight, self._section_weight, expr, limit),
                ).fetchall()
        except sqlite3.Error:
            return BackendHits.empty()
        if not rows:
            return BackendHits.empty()
        docs = np.asarray([int(r[0]) for r in rows], dtype=np.int64)
        # bm25() is lower-is-better and negative; convert to a positive, higher-is-better score.
        scores = np.asarray([-float(r[1]) for r in rows], dtype=np.float32)
        if mask is not None:
            keep = mask[docs]
            docs, scores = docs[keep], scores[keep]
        order = np.lexsort((docs, -scores))[:k]
        return BackendHits(docs[order], scores[order])

    def save(self, directory: Path) -> list[str]:
        """The database file is written by ``build``; nothing else to persist."""
        return [FILE_NAME] if (directory / FILE_NAME).is_file() else []

    def describe(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "engine": "sqlite-fts5",
            "sqlite_version": sqlite3.sqlite_version,
            "title_weight": self._title_weight,
            "section_weight": self._section_weight,
        }

    def close(self) -> None:
        self._conn.close()
