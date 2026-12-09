"""Input sanitization for queries and identifiers."""

from __future__ import annotations

import unicodedata

from owasp_hunting_mcp.exceptions import InvalidRequestError


def clean_query(raw: str, max_length: int) -> str:
    """Normalize a search query: NFKC, drop control/surrogate characters, collapse whitespace.

    Raises InvalidRequestError for empty or oversized input. The length limit is applied
    to the raw input, so huge inputs are rejected before any processing.
    """
    if not isinstance(raw, str):
        raise InvalidRequestError("Query must be a string.")
    if len(raw) > max_length:
        raise InvalidRequestError(f"Query is longer than {max_length} characters.")
    text = unicodedata.normalize("NFKC", raw)
    kept = []
    for ch in text:
        cat = unicodedata.category(ch)
        if cat in ("Cs", "Co", "Cn"):
            continue  # lone surrogates, private use and unassigned code points
        if cat == "Cc" and ch not in "\t\n\r":
            continue
        kept.append(ch)
    cleaned = " ".join("".join(kept).split())
    if not cleaned:
        raise InvalidRequestError("Query is empty after normalization.")
    return cleaned


def clamp_text(text: str, max_chars: int) -> tuple[str, bool]:
    """Truncate on a character boundary; report whether truncation happened."""
    if len(text) <= max_chars:
        return text, False
    return text[: max(0, max_chars - 1)].rstrip() + "…", True
