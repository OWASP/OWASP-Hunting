"""Typed response envelope and payload models returned by every MCP tool.

Every tool answers with ``Envelope[T]``. Errors use the same envelope with ``status="error"``
and a stable ``error.code``, so clients can branch on one shape. Excerpts are repository
content and are labelled untrusted in ``metadata.content_notice``.
"""

from __future__ import annotations

from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = "1.0"
T = TypeVar("T")


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ErrorInfo(_Model):
    code: str
    message: str


class Metadata(_Model):
    search_time_ms: float | None = None
    cache_hit: bool | None = None
    index_version: str | None = None
    content_notice: str | None = None
    truncated: bool = False


class Envelope(BaseModel, Generic[T]):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: Literal["success", "error"]
    schema_version: str = SCHEMA_VERSION
    data: T | None = None
    error: ErrorInfo | None = None
    metadata: Metadata = Field(default_factory=Metadata)
    warnings: list[str] = Field(default_factory=list)


class Source(_Model):
    """Provenance of a returned fragment: repository, path, line range and commit."""

    repository: str
    path: str
    line_start: int | None = None
    line_end: int | None = None
    commit: str | None = None
    url: str | None = None


class Reference(_Model):
    title: str
    url: str


class CategorySummary(_Model):
    name: str
    title: str | None
    description: str | None
    readme_path: str | None
    payload_files: int
    payload_entries: int
    attack_vector_count: int


class CategoryPage(_Model):
    categories: list[CategorySummary]
    total: int
    limit: int
    offset: int
    next_offset: int | None


class CategoryDetail(_Model):
    summary: CategorySummary
    attack_vectors: list[str]
    sections: list[str]
    references: list[Reference]
    excerpt: str | None
    source: Source | None


class SearchHit(_Model):
    id: str
    category: str
    kind: str
    title: str
    section: str
    summary: str
    score: float
    rankers: dict[str, int]
    matched_lines: list[int]
    source: Source


class SearchData(_Model):
    query: str
    requested_mode: str
    search_mode: str
    total_results: int
    results: list[SearchHit]
    next_offset: int | None


class DocumentData(_Model):
    id: str
    category: str
    kind: str
    title: str
    section: str
    text: str
    truncated: bool
    content_hash: str
    entry_count: int
    source: Source


class ReferencesData(_Model):
    category: str
    references: list[Reference]
    total: int
    note: str | None


class GuidanceItem(_Model):
    id: str
    section: str
    excerpt: str
    source: Source


class GuidanceData(_Model):
    category: str
    found: bool
    items: list[GuidanceItem]
    note: str


class ChecklistData(_Model):
    category: str
    items: list[str]
    basis: str
    source: Source | None


class RelatedCategory(_Model):
    category: str
    reason: str


class RelatedData(_Model):
    category: str
    related: list[RelatedCategory]


class MappingItem(_Model):
    identifier: str
    label: str
    source: Source


class MappingData(_Model):
    category: str
    scheme: str
    items: list[MappingItem]
    note: str


class RepositoryInfo(_Model):
    repository: str
    url: str
    commit: str | None
    branch: str | None
    dirty: bool | None
    commit_source: str
    license: str | None
    version: str | None
    files: int
    chunks: int
    fingerprint: str


class IndexStatus(_Model):
    state: Literal["ready", "no_index"]
    version: str | None
    created_at: str | None
    index_commit: str | None
    current_commit: str | None
    stale: bool | None
    backends: list[str]
    documents: int
    search_modes: dict[str, bool]


class Statistics(_Model):
    categories: int
    files: int
    documents: int
    payload_entries: int
    documents_by_kind: dict[str, int]
    largest_categories: list[CategorySummary]


class Health(_Model):
    status: Literal["ready", "degraded"]
    index_loaded: bool
    search_modes: dict[str, bool]
    uptime_s: float
    notes: list[str]


class ServerVersion(_Model):
    server: str
    version: str
    schema_version: str
    index_schema_version: int
    sdk: str
    python: str
    platform: str
