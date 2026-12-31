"""Application service: the logic behind every MCP tool, resource and CLI query.

The service owns the active snapshot and search engine, reloads them when CURRENT changes,
and caches search responses in a bounded LRU keyed by snapshot version. It never writes to
the repository and never performs network I/O.
"""

from __future__ import annotations

import re
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from owasp_hunting_mcp import __version__
from owasp_hunting_mcp.config import ResolvedPaths, Settings
from owasp_hunting_mcp.constants import INDEX_SCHEMA_VERSION, UPSTREAM_REPOSITORY, UPSTREAM_URL
from owasp_hunting_mcp.embeddings.runtime import NeuralRuntime, load_neural
from owasp_hunting_mcp.exceptions import IndexDataError, InvalidRequestError, NotFoundError
from owasp_hunting_mcp.indexing import snapshot as snap
from owasp_hunting_mcp.indexing.snapshot import Snapshot
from owasp_hunting_mcp.ingestion.fingerprint import read_git_info
from owasp_hunting_mcp.ingestion.parser import Chunk
from owasp_hunting_mcp.models.response import (
    CategoryDetail,
    CategoryPage,
    CategorySummary,
    ChecklistData,
    DocumentData,
    GuidanceData,
    GuidanceItem,
    Health,
    IndexStatus,
    MappingData,
    MappingItem,
    Reference,
    ReferencesData,
    RelatedCategory,
    RelatedData,
    RepositoryInfo,
    SearchData,
    SearchHit,
    ServerVersion,
    Source,
    Statistics,
)
from owasp_hunting_mcp.search.cache import LRUCache
from owasp_hunting_mcp.search.engine import SearchEngine
from owasp_hunting_mcp.security.text import clamp_text, clean_query

DOC_KINDS_FOR_MAPPINGS = frozenset({"readme", "category_doc"})
_CWE = re.compile(r"\bCWE-(\d{1,4})\b")
_CWE_LINK = re.compile(r"\[(CWE-\d{1,4}[^\]]{0,160})\]")
_OWASP = re.compile(
    r"OWASP\s+(?:Top\s*10|Top\s*Ten|API\s+Security|ASVS|MASVS|Testing\s+Guide)[^\n\]]{0,80}"
    r"|\bA(?:0[1-9]|10):20(?:17|21)\b"
    r"|\bWSTG-[A-Z]{4}-\d{2}\b"
)
# Exact OWASP identifiers. A guide name can run on over them (for example
# "OWASP Top 10:2021 A03:2021 Injection"), so they are also returned on their own.
_OWASP_ID = re.compile(r"\bA(?:0[1-9]|10):20(?:17|21)\b|\bWSTG-[A-Z]{4}-\d{2}\b")
_LINK_TO_CATEGORY = re.compile(
    r"\]\((?:\.\./|\./)?([A-Za-z0-9][A-Za-z0-9._-]*)/README\.md(?:#[^)]*)?\)"
)
_REMEDIATION_SECTION = re.compile(
    r"remedia|mitigat|prevent|defen|secure coding|hardening|fix", re.I
)
# Unordered ("-", "*", "+") and ordered ("1.", "1)") Markdown list items.
_BULLET = re.compile(r"^\s*(?:[-*+]|\d{1,3}[.)])\s+(.+?)\s*$")
_DOC_ID_MAX = 300
_ID_OK = re.compile(r"^[^\x00-\x1f\x7f]+$")
_LIST_MAX = 200
MAX_CHECKLIST_ITEMS = 60
MAX_GUIDANCE_ITEMS = 20
SUMMARY_CHARS = 400
_STARTED = time.monotonic()


@dataclass
class _Loaded:
    snapshot: Snapshot
    engine: SearchEngine
    neural: NeuralRuntime


class HuntingService:
    def __init__(self, settings: Settings, paths: ResolvedPaths) -> None:
        self.settings = settings
        self.paths = paths
        self._lock = threading.Lock()
        self._loaded: _Loaded | None = None
        self._load_error: str | None = None
        self._cache: LRUCache[tuple[SearchData, list[str]]] = LRUCache(settings.cache_capacity)
        self._by_id: dict[str, int] = {}
        self._categories_sorted: list[str] = []

    # ----------------------------------------------------------------- lifecycle
    def open(self) -> bool:
        """Load the active snapshot if present. Returns False (no exception) when absent."""
        try:
            self._ensure()
        except IndexDataError as exc:
            self._load_error = str(exc)
            return False
        return True

    def current_version(self) -> str | None:
        loaded = self._loaded
        return loaded.snapshot.version if loaded is not None else None

    def close(self) -> None:
        with self._lock:
            if self._loaded is not None:
                self._loaded.snapshot.close()
                self._loaded = None

    def _ensure(self) -> _Loaded:
        pointer = snap.read_current(self.paths.index_root)
        if pointer is None:
            raise IndexDataError("No index is active. Run: owasp-hunting-mcp index build")
        version = str(pointer["version"])
        with self._lock:
            if self._loaded is not None and self._loaded.snapshot.version == version:
                return self._loaded
            root = snap.snapshot_dir(self.paths.index_root, version)
            snapshot = snap.load_snapshot(root, self.settings, verify=True)
            neural = load_neural(self.settings, self.paths, want_rerank=True)
            if self._loaded is not None:
                self._loaded.snapshot.close()
            self._loaded = _Loaded(snapshot, SearchEngine(snapshot, self.settings, neural), neural)
            self._by_id = {d.doc_id: i for i, d in enumerate(snapshot.documents)}
            self._categories_sorted = sorted(
                {d.category for d in snapshot.documents if d.category != "project"}
            )
            self._cache.clear()
            self._load_error = None
            return self._loaded

    # ------------------------------------------------------------------ helpers
    def _source(self, chunk: Chunk, snapshot: Snapshot) -> Source:
        commit = snapshot.repository.get("commit")
        url = None
        if commit:
            url = f"{UPSTREAM_URL}/blob/{commit}/{chunk.path}#L{chunk.line_start}-L{chunk.line_end}"
        return Source(
            repository=UPSTREAM_REPOSITORY,
            path=chunk.path,
            line_start=chunk.line_start,
            line_end=chunk.line_end,
            commit=commit,
            url=url,
        )

    def _category_info(self, snapshot: Snapshot, name: str) -> dict[str, Any]:
        info = snapshot.categories.get(name)
        if not isinstance(info, dict):
            raise NotFoundError(f"Unknown category: {name!r}. Use list_categories.")
        return info

    def _summary(self, info: dict[str, Any]) -> CategorySummary:
        return CategorySummary(
            name=str(info["name"]),
            title=_opt_str(info.get("title")),
            description=_opt_str(info.get("description")),
            readme_path=_opt_str(info.get("readme_path")),
            payload_files=len(info.get("payload_files") or []),
            payload_entries=int(info.get("payload_entries") or 0),
            attack_vector_count=len(info.get("attack_vectors") or []),
        )

    def _category_chunks(self, snapshot: Snapshot, name: str, kinds: frozenset[str]) -> list[Chunk]:
        return [d for d in snapshot.documents if d.category == name and d.kind in kinds]

    @staticmethod
    def _clean_category(name: str) -> str:
        if not isinstance(name, str) or not name.strip() or len(name) > 120:
            raise InvalidRequestError(
                "category must be a non-empty name of at most 120 characters."
            )
        return name.strip()

    def _canonical_category(self, name: str) -> str:
        """Resolve a category name case-insensitively when the match is unambiguous.

        Category names are directory names. Clients often send "xss" for "XSS", so an exact
        match is preferred and a single case-insensitive match is accepted. Anything else is
        returned unchanged so the caller reports it as unknown.
        """
        cleaned = self._clean_category(name)
        categories = self._snap().snapshot.categories
        if cleaned in categories:
            return cleaned
        folded = [key for key in categories if key.casefold() == cleaned.casefold()]
        return folded[0] if len(folded) == 1 else cleaned

    def _snap(self) -> _Loaded:
        return self._ensure()

    # ---------------------------------------------------------------- categories
    def list_categories(self, limit: int = 50, offset: int = 0) -> CategoryPage:
        if not 1 <= limit <= _LIST_MAX or offset < 0:
            raise InvalidRequestError(f"limit must be 1-{_LIST_MAX} and offset must be >= 0.")
        loaded = self._snap()
        infos = [loaded.snapshot.categories[n] for n in sorted(loaded.snapshot.categories)]
        page = infos[offset : offset + limit]
        nxt = offset + limit if offset + limit < len(infos) else None
        return CategoryPage(
            categories=[self._summary(i) for i in page],
            total=len(infos),
            limit=limit,
            offset=offset,
            next_offset=nxt,
        )

    def get_category(self, category: str) -> CategoryDetail:
        name = self._canonical_category(category)
        loaded = self._snap()
        info = self._category_info(loaded.snapshot, name)
        readme = self._category_chunks(loaded.snapshot, name, frozenset({"readme"}))
        excerpt = None
        source = None
        if readme:
            first = next((c for c in readme if c.section.lower() == "description"), readme[0])
            excerpt, _ = clamp_text(first.text, self.settings.max_excerpt_chars)
            source = self._source(first, loaded.snapshot)
        refs = [Reference(title=t, url=u) for t, u in (info.get("references") or [])][:100]
        return CategoryDetail(
            summary=self._summary(info),
            attack_vectors=[str(v) for v in (info.get("attack_vectors") or [])][:100],
            sections=[str(s) for s in (info.get("sections") or [])][:50],
            references=refs,
            excerpt=excerpt,
            source=source,
        )

    # -------------------------------------------------------------------- search
    def search(
        self,
        query: str,
        *,
        mode: str | None,
        category: str | None,
        kind: str | None,
        limit: int | None,
        offset: int,
    ) -> tuple[SearchData, bool, float, list[str], str]:
        loaded = self._snap()
        snapshot = loaded.snapshot
        clean = clean_query(query, self.settings.max_query_length)
        requested = mode or self.settings.search_mode
        effective_limit = self.settings.default_limit if limit is None else limit
        key = (
            snapshot.version,
            clean.casefold(),
            requested,
            category,
            kind,
            effective_limit,
            offset,
        )
        started = time.perf_counter()

        def compute() -> tuple[SearchData, list[str]]:
            outcome = loaded.engine.search(
                clean,
                mode=requested,
                category=category,
                kind=kind,
                limit=effective_limit,
                offset=offset,
            )
            results = []
            for hit in outcome.hits:
                doc = snapshot.documents[hit.doc]
                summary, _ = clamp_text(
                    doc.text, min(SUMMARY_CHARS, self.settings.max_excerpt_chars)
                )
                results.append(
                    SearchHit(
                        id=doc.doc_id,
                        category=doc.category,
                        kind=doc.kind,
                        title=doc.title,
                        section=doc.section,
                        summary=summary,
                        score=round(hit.score, 6),
                        rankers=hit.rankers,
                        matched_lines=hit.matched_lines[:50],
                        source=self._source(doc, snapshot),
                    )
                )
            nxt = offset + effective_limit
            data = SearchData(
                query=outcome.query,
                requested_mode=outcome.mode_requested,
                search_mode=outcome.mode_active,
                total_results=outcome.total,
                results=results,
                next_offset=nxt if nxt < outcome.total else None,
            )
            return data, list(outcome.warnings)

        (data, warnings), hit_cache = self._cache.get_or_compute(key, compute)
        elapsed = round((time.perf_counter() - started) * 1000, 3)
        return data, hit_cache, elapsed, warnings, snapshot.version

    # ------------------------------------------------------------------ documents
    @staticmethod
    def _id_hints(loaded: _Loaded, document_id: str) -> list[str]:
        """Real identifiers that share the requested path. Document ids always carry a
        ``#fragment``, so a bare path such as ``XSS/README.md`` is the most common mistake."""
        path = document_id.split("#", 1)[0].strip().strip("/")
        if not path:
            return []
        found = [d.doc_id for d in loaded.snapshot.documents if d.doc_id.split("#", 1)[0] == path]
        return found[:5]

    def get_document(self, document_id: str, max_chars: int | None = None) -> DocumentData:
        if not isinstance(document_id, str) or not document_id or len(document_id) > _DOC_ID_MAX:
            raise InvalidRequestError(
                "document_id must be a non-empty identifier of at most 300 characters."
            )
        if not _ID_OK.match(document_id):
            raise InvalidRequestError("document_id contains control characters.")
        loaded = self._snap()
        idx = self._by_id.get(document_id)
        if idx is None:
            hints = self._id_hints(loaded, document_id)
            suggestion = f" Did you mean: {', '.join(hints)}?" if hints else ""
            raise NotFoundError(
                "No document with that id. Use search_security_docs to find ids." + suggestion
            )
        doc = loaded.snapshot.documents[idx]
        limit = min(max_chars or self.settings.max_excerpt_chars, self.settings.max_excerpt_chars)
        text, truncated = clamp_text(doc.text, limit)
        return DocumentData(
            id=doc.doc_id,
            category=doc.category,
            kind=doc.kind,
            title=doc.title,
            section=doc.section,
            text=text,
            truncated=truncated,
            content_hash=doc.content_hash,
            entry_count=doc.entry_count,
            source=self._source(doc, loaded.snapshot),
        )

    # --------------------------------------------------------------- references
    def get_references(self, category: str) -> ReferencesData:
        name = self._canonical_category(category)
        loaded = self._snap()
        info = self._category_info(loaded.snapshot, name)
        refs = [Reference(title=t, url=u) for t, u in (info.get("references") or [])]
        note = None if refs else "No References section is documented for this category."
        return ReferencesData(category=name, references=refs[:200], total=len(refs), note=note)

    # ------------------------------------------------------------- remediation
    def get_remediation_guidance(self, category: str, limit: int = 10) -> GuidanceData:
        name = self._canonical_category(category)
        if not 1 <= limit <= MAX_GUIDANCE_ITEMS:
            raise InvalidRequestError(f"limit must be between 1 and {MAX_GUIDANCE_ITEMS}.")
        loaded = self._snap()
        self._category_info(loaded.snapshot, name)
        items = []
        for chunk in self._category_chunks(loaded.snapshot, name, DOC_KINDS_FOR_MAPPINGS):
            if _REMEDIATION_SECTION.search(chunk.section):
                excerpt, _ = clamp_text(chunk.text, self.settings.max_excerpt_chars)
                items.append(
                    GuidanceItem(
                        id=chunk.doc_id,
                        section=chunk.section,
                        excerpt=excerpt,
                        source=self._source(chunk, loaded.snapshot),
                    )
                )
        items = items[:limit]
        if items:
            note = "Mitigation text documented in the repository. It is not a complete remediation."
        else:
            note = (
                "This category documents no Remediation section. Use get_security_checklist for "
                "the documented defensive testing approach."
            )
        return GuidanceData(category=name, found=bool(items), items=items, note=note)

    # ------------------------------------------------------------ checklists
    def get_security_checklist(self, category: str) -> ChecklistData:
        name = self._canonical_category(category)
        loaded = self._snap()
        self._category_info(loaded.snapshot, name)
        chunks = [
            c
            for c in self._category_chunks(loaded.snapshot, name, frozenset({"readme"}))
            if "testing approach" in c.section.lower()
        ]
        items: list[str] = []
        for chunk in chunks:
            for line in chunk.text.split("\n"):
                match = _BULLET.match(line)
                if match:
                    items.append(clamp_text(match.group(1), 300)[0])
        items = items[:MAX_CHECKLIST_ITEMS]
        source = self._source(chunks[0], loaded.snapshot) if chunks else None
        return ChecklistData(
            category=name,
            items=items,
            basis="Bullets from the 'Testing Approach' section of the category README.",
            source=source,
        )

    # -------------------------------------------------------------- related
    def get_related_categories(self, category: str, limit: int = 20) -> RelatedData:
        name = self._canonical_category(category)
        if not 1 <= limit <= _LIST_MAX:
            raise InvalidRequestError(f"limit must be between 1 and {_LIST_MAX}.")
        loaded = self._snap()
        snapshot = loaded.snapshot
        self._category_info(snapshot, name)
        reasons: dict[str, list[str]] = {}
        readme_links: dict[str, set[str]] = {}
        for chunk in snapshot.documents:
            if chunk.kind != "readme":
                continue
            for target in set(_LINK_TO_CATEGORY.findall(chunk.text)):
                if target != chunk.category and target in snapshot.categories:
                    readme_links.setdefault(chunk.category, set()).add(target)
        for target in sorted(readme_links.get(name, set())):
            reasons.setdefault(target, []).append("linked from this category README")
        for other, targets in sorted(readme_links.items()):
            if name in targets:
                reasons.setdefault(other, []).append("links to this category README")
        mine = set(self._cwes_for(snapshot, name))
        if mine:
            for other in self._categories_sorted:
                if other == name:
                    continue
                shared = mine & self._cwes_for(snapshot, other)
                if shared:
                    ids = ", ".join(f"CWE-{i}" for i in sorted(shared, key=int)[:3])
                    reasons.setdefault(other, []).append(f"shares documented {ids}")
        related = [
            RelatedCategory(category=cat, reason="; ".join(rs))
            for cat, rs in sorted(reasons.items())
            if cat in snapshot.categories
        ]
        return RelatedData(category=name, related=related[:limit])

    def _cwes_for(self, snapshot: Snapshot, name: str) -> set[str]:
        found: set[str] = set()
        for chunk in snapshot.documents:
            if chunk.category == name and chunk.kind in DOC_KINDS_FOR_MAPPINGS:
                found.update(_CWE.findall(chunk.text))
        return found

    # ----------------------------------------------------------------- mappings
    def get_owasp_mapping(self, category: str) -> MappingData:
        return self._mapping(category, "OWASP", self._owasp_items)

    def get_cwe_mapping(self, category: str) -> MappingData:
        return self._mapping(category, "CWE", self._cwe_items)

    def _mapping(self, category: str, scheme: str, extract: Any) -> MappingData:
        name = self._canonical_category(category)
        loaded = self._snap()
        self._category_info(loaded.snapshot, name)
        items: list[MappingItem] = []
        seen: set[str] = set()
        for chunk in self._category_chunks(loaded.snapshot, name, DOC_KINDS_FOR_MAPPINGS):
            for identifier, label, line in extract(chunk):
                key = f"{identifier}|{chunk.path}|{line}"
                if key in seen:
                    continue
                seen.add(key)
                items.append(
                    MappingItem(
                        identifier=identifier,
                        label=label,
                        source=Source(
                            repository=UPSTREAM_REPOSITORY,
                            path=chunk.path,
                            line_start=line,
                            line_end=line,
                            commit=loaded.snapshot.repository.get("commit"),
                            url=None,
                        ),
                    )
                )
        items = items[:200]
        note = (
            f"Only {scheme} identifiers written explicitly in this category's documentation are "
            "returned. OWASP Hunting is not a vulnerability database; absence is not evidence."
        )
        return MappingData(category=name, scheme=scheme, items=items, note=note)

    @staticmethod
    def _owasp_items(chunk: Chunk) -> list[tuple[str, str, int]]:
        out = []
        for offset, line in enumerate(chunk.text.split("\n")):
            found: list[str] = []
            for match in _OWASP.finditer(line):
                label = match.group(0).strip()
                found.append(label)
                found.extend(_OWASP_ID.findall(label))
            for label in dict.fromkeys(found):
                out.append((label, label, chunk.line_start + offset))
        return out

    @staticmethod
    def _cwe_items(chunk: Chunk) -> list[tuple[str, str, int]]:
        out = []
        for offset, line in enumerate(chunk.text.split("\n")):
            labelled = _CWE_LINK.search(line)
            for match in _CWE.finditer(line):
                identifier = f"CWE-{match.group(1)}"
                label = labelled.group(1) if labelled else identifier
                out.append((identifier, label, chunk.line_start + offset))
        return out

    # --------------------------------------------------------------- repository
    def get_repository_info(self) -> RepositoryInfo:
        loaded = self._snap()
        repo = loaded.snapshot.repository
        manifest = loaded.snapshot.manifest
        return RepositoryInfo(
            repository=UPSTREAM_REPOSITORY,
            url=UPSTREAM_URL,
            commit=_opt_str(repo.get("commit")),
            branch=_opt_str(repo.get("branch")),
            dirty=repo.get("dirty"),
            commit_source=str(repo.get("git_source", "unavailable")),
            license=_opt_str(repo.get("license")),
            version=_opt_str(repo.get("repository_version")),
            files=int(manifest["corpus"]["files"]),
            chunks=int(manifest["corpus"]["chunks"]),
            fingerprint=str(manifest["corpus"]["fingerprint"]),
        )

    def get_index_status(self) -> IndexStatus:
        pointer = snap.read_current(self.paths.index_root)
        if pointer is None:
            return IndexStatus(
                state="no_index",
                version=None,
                created_at=None,
                index_commit=None,
                current_commit=None,
                stale=None,
                backends=[],
                documents=0,
                search_modes={"lexical": False, "semantic": False, "hybrid": False},
            )
        loaded = self._snap()
        manifest = loaded.snapshot.manifest
        index_commit = _opt_str(manifest.get("repository", {}).get("commit"))
        current_commit = _current_commit(self.paths.repository)
        stale = (
            None
            if current_commit is None or index_commit is None
            else current_commit != index_commit
        )
        return IndexStatus(
            state="ready",
            version=loaded.snapshot.version,
            created_at=_opt_str(manifest.get("created_at")),
            index_commit=index_commit,
            current_commit=current_commit,
            stale=stale,
            backends=list(manifest.get("backends", [])),
            documents=loaded.snapshot.num_docs,
            search_modes=loaded.engine.available_modes(),
        )

    def get_statistics(self) -> Statistics:
        loaded = self._snap()
        snapshot = loaded.snapshot
        by_kind: dict[str, int] = {}
        for chunk in snapshot.documents:
            by_kind[chunk.kind] = by_kind.get(chunk.kind, 0) + 1
        summaries = sorted(
            (self._summary(info) for info in snapshot.categories.values()),
            key=lambda s: (-s.payload_entries, s.name),
        )
        return Statistics(
            categories=len(snapshot.categories),
            files=int(snapshot.manifest["corpus"]["files"]),
            documents=snapshot.num_docs,
            payload_entries=int(snapshot.manifest["corpus"]["payload_entries"]),
            documents_by_kind=dict(sorted(by_kind.items())),
            largest_categories=summaries[:10],
        )

    def health(self) -> Health:
        notes: list[str] = []
        loaded_ok = self.open()
        modes = {"lexical": False, "semantic": False, "hybrid": False}
        if loaded_ok and self._loaded is not None:
            modes = self._loaded.engine.available_modes()
            if self._loaded.neural.embedder_reason and self.settings.neural_enabled:
                notes.append(f"neural retrieval unavailable: {self._loaded.neural.embedder_reason}")
        else:
            notes.append(self._load_error or "no index is active")
        return Health(
            status="ready" if loaded_ok else "degraded",
            index_loaded=loaded_ok,
            search_modes=modes,
            uptime_s=round(time.monotonic() - _STARTED, 3),
            notes=notes,
        )


def server_version() -> ServerVersion:
    import importlib.metadata as md
    import platform as plat

    try:
        sdk = md.version("mcp")
    except md.PackageNotFoundError:  # pragma: no cover
        sdk = "unknown"
    return ServerVersion(
        server="owasp-hunting-mcp",
        version=__version__,
        schema_version="1.0",
        index_schema_version=INDEX_SCHEMA_VERSION,
        sdk=sdk,
        python=f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        platform=f"{plat.system()} {plat.machine()}",
    )


def _opt_str(value: Any) -> str | None:
    return None if value is None or value == "" else str(value)


def _current_commit(repo: Path) -> str | None:
    return read_git_info(repo).commit
