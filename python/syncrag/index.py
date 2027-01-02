from __future__ import annotations

import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from syncrag import _core
from syncrag.config import INDEX_DIRNAME, SyncragConfig
from syncrag.embeddings import create_provider
from syncrag.embeddings.base import BaseEmbeddingProvider
from syncrag.exceptions import (
    CorruptIndexError,
    IndexNotFoundError,
    InvalidRootError,
)
from syncrag.query import QueryResult, run_query
from syncrag.vectorstore.base import BaseVectorStore
from syncrag.vectorstore.hnsw import HnswVectorStore
from syncrag.vectorstore.local import LocalSqliteVectorStore


@dataclass(frozen=True, slots=True)
class SyncStats:
    files_added: int
    files_modified: int
    files_deleted: int
    chunks_embedded: int
    chunks_reused: int
    orphans_pruned: int
    duration_seconds: float

    def __str__(self) -> str:
        return (
            f"sync complete in {self.duration_seconds:.2f}s: "
            f"+{self.files_added} files, ~{self.files_modified} modified, "
            f"-{self.files_deleted} deleted, "
            f"{self.chunks_embedded} chunks embedded "
            f"({self.chunks_reused} reused), "
            f"{self.orphans_pruned} orphan chunks pruned"
        )


class Index:
    def __init__(
        self,
        root: str | Path,
        embedding_provider: BaseEmbeddingProvider | str | None = None,
        config: SyncragConfig | None = None,
        **embedding_kwargs: Any,
    ) -> None:
        self.root = Path(root).resolve()
        self._validate_root()

        self.config = config or SyncragConfig.load_or_create(self.root)
        self._lock = threading.Lock()

        self._embedding_provider = self._resolve_embedding_provider(
            embedding_provider, embedding_kwargs
        )
        self._vector_store = self._create_vector_store()
        self._text_cache: dict[str, str] = {}

    def _validate_root(self) -> None:
        if not self.root.exists():
            raise InvalidRootError(str(self.root), "path does not exist")
        if not self.root.is_dir():
            raise InvalidRootError(str(self.root), "path is not a directory")

    def _resolve_embedding_provider(
        self,
        provider: BaseEmbeddingProvider | str | None,
        kwargs: dict[str, Any],
    ) -> BaseEmbeddingProvider:
        if isinstance(provider, BaseEmbeddingProvider):
            return provider

        provider_name = provider or self.config.embedding.provider
        resolved_kwargs: dict[str, Any] = dict(self.config.embedding.extra)
        resolved_kwargs.update(kwargs)
        if self.config.embedding.model and "model" not in resolved_kwargs:
            resolved_kwargs["model"] = self.config.embedding.model

        return create_provider(provider_name, **resolved_kwargs)

    def _create_vector_store(self) -> BaseVectorStore:
        if self.config.vector_store == "hnsw":
            return HnswVectorStore(
                db_path=self.root / INDEX_DIRNAME / "hnsw_items.db",
                dimension=self._embedding_provider.dimension,
            )
        return LocalSqliteVectorStore(
            db_path=self.root / INDEX_DIRNAME / "vectors.db",
            dimension=self._embedding_provider.dimension,
        )

    def sync(self) -> SyncStats:
        with self._lock:
            start_time = time.monotonic()

            changes = _core.scan_changes(str(self.root))
            added = modified = deleted = 0
            pending_chunks: list[tuple[str, _core.Chunk]] = []

            for change in changes:
                kind = change.kind
                if kind == _core.FileChangeKind.Deleted:
                    _core.remove_from_index(str(self.root), change.relative_path)
                    deleted += 1
                    continue

                if kind == _core.FileChangeKind.Added:
                    added += 1
                elif kind == _core.FileChangeKind.Modified:
                    modified += 1
                else:
                    continue

                chunks = _core.chunk_file(
                    str(self.root),
                    change.relative_path,
                    self.config.chunking.min_size,
                    self.config.chunking.avg_size,
                    self.config.chunking.max_size,
                )

                file_path = self.root / change.relative_path
                try:
                    stat_result = file_path.stat()
                except OSError as exc:
                    raise CorruptIndexError(
                        str(self.root),
                        f"could not stat '{change.relative_path}' during sync: {exc}",
                    ) from exc

                file_bytes = file_path.read_bytes()
                file_hash = _core.hash_hex(file_bytes)

                _core.apply_sync(
                    str(self.root),
                    change.relative_path,
                    stat_result.st_size,
                    stat_result.st_mtime_ns,
                    file_hash,
                    [(c.offset, c.length, c.content_hash) for c in chunks],
                )

                for chunk in chunks:
                    pending_chunks.append((change.relative_path, chunk))

            embedded_count, reused_count = self._embed_pending_chunks(pending_chunks)

            hashes_before_prune = self._all_chunk_hashes()
            pruned = _core.prune_orphans(str(self.root))
            if pruned:
                hashes_after_prune = self._all_chunk_hashes()
                orphaned_hashes = hashes_before_prune - hashes_after_prune
                for content_hash in orphaned_hashes:
                    self._vector_store.delete(content_hash)

            duration = time.monotonic() - start_time
            return SyncStats(
                files_added=added,
                files_modified=modified,
                files_deleted=deleted,
                chunks_embedded=embedded_count,
                chunks_reused=reused_count,
                orphans_pruned=pruned,
                duration_seconds=duration,
            )

    def _all_chunk_hashes(self) -> set[str]:
        db_path = self.root / INDEX_DIRNAME / "index.db"
        conn = sqlite3.connect(str(db_path))
        try:
            rows = conn.execute("SELECT content_hash FROM chunks").fetchall()
        finally:
            conn.close()
        return {row[0] for row in rows}

    def _embed_pending_chunks(
        self, pending_chunks: list[tuple[str, _core.Chunk]]
    ) -> tuple[int, int]:
        if not pending_chunks:
            return (0, 0)

        needing_embedding = set(
            _core.chunks_needing_embedding(str(self.root), self._embedding_provider.name)
        )

        to_embed: list[tuple[str, str]] = []
        seen_hashes: set[str] = set()
        for relative_path, chunk in pending_chunks:
            if chunk.content_hash in needing_embedding and chunk.content_hash not in seen_hashes:
                text = self._read_chunk_text(relative_path, chunk)
                to_embed.append((chunk.content_hash, text))
                seen_hashes.add(chunk.content_hash)

        reused_count = len(pending_chunks) - len(to_embed)
        if not to_embed:
            return (0, reused_count)

        hashes = [item[0] for item in to_embed]
        texts = [item[1] for item in to_embed]
        vectors = self._embedding_provider.embed_batched(texts)

        for content_hash, vector in zip(hashes, vectors, strict=True):
            encoded = self._embedding_provider.encode_for_storage(vector)
            _core.store_chunk_embedding(
                str(self.root), content_hash, encoded, self._embedding_provider.name
            )
            self._vector_store.upsert(content_hash, vector)

        return (len(to_embed), reused_count)

    def _read_chunk_text(self, relative_path: str, chunk: _core.Chunk) -> str:
        file_path = self.root / relative_path
        data = file_path.read_bytes()
        raw = data[chunk.offset : chunk.offset + chunk.length]
        return raw.decode("utf-8", errors="replace")

    def query(
        self,
        text: str,
        top_k: int | None = None,
        file_types: list[str] | None = None,
        path: str | None = None,
    ) -> list[QueryResult]:
        effective_top_k = top_k or self.config.top_k
        query_vector = self._embedding_provider.embed([text])[0]

        fetch_k = effective_top_k
        if file_types or path:
            fetch_k = max(effective_top_k * 5, effective_top_k)

        matches = self._vector_store.search(query_vector, fetch_k)
        results = run_query(
            root=self.root,
            matches=matches,
            db_path=self.root / INDEX_DIRNAME / "index.db",
        )

        if file_types:
            normalized_types = {ext.lower() for ext in file_types}
            results = [
                result for result in results if Path(result.path).suffix.lower() in normalized_types
            ]

        if path:
            results = [result for result in results if path in result.path]

        return results[:effective_top_k]

    def stats(self) -> dict[str, int]:
        db_path = self.root / INDEX_DIRNAME / "index.db"
        if not db_path.exists():
            raise IndexNotFoundError(str(self.root))

        conn = sqlite3.connect(str(db_path))
        try:
            file_count = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]
            chunk_count = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        finally:
            conn.close()

        return {
            "files": int(file_count),
            "chunks": int(chunk_count),
            "vectors": self._vector_store.count(),
        }

    def close(self) -> None:
        self._vector_store.close()

    def __enter__(self) -> Index:
        return self

    def __exit__(self, *_exc_info: object) -> None:
        self.close()

    def __repr__(self) -> str:
        return f"Index(root={str(self.root)!r}, provider={self._embedding_provider.name!r})"
