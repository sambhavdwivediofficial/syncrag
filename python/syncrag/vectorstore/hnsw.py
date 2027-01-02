from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np

from syncrag import _core
from syncrag.vectorstore.base import BaseVectorStore


class HnswVectorStore(BaseVectorStore):
    def __init__(self, db_path: Path, dimension: int) -> None:
        self.root = str(db_path.parent.parent)
        self.dimension = dimension
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(db_path))
        self._conn.execute("PRAGMA journal_mode = WAL")
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS hnsw_items (
                item_id INTEGER PRIMARY KEY,
                content_hash TEXT NOT NULL UNIQUE
            )
            """
        )
        self._conn.commit()

    def upsert(self, content_hash: str, vector: np.ndarray) -> None:
        flattened = np.asarray(vector, dtype=np.float32)
        if flattened.shape[0] != self.dimension:
            raise ValueError(
                f"vector dimension mismatch: expected {self.dimension}, got {flattened.shape[0]}"
            )
        item_id = _core.hnsw_item_id_for_hash(content_hash)
        _core.hnsw_upsert(self.root, content_hash, flattened.tolist())
        self._conn.execute(
            """
            INSERT INTO hnsw_items (item_id, content_hash) VALUES (?, ?)
            ON CONFLICT(item_id) DO UPDATE SET content_hash = excluded.content_hash
            """,
            (item_id, content_hash),
        )
        self._conn.commit()

    def delete(self, content_hash: str) -> None:
        _core.hnsw_delete(self.root, content_hash, self.dimension)
        self._conn.execute("DELETE FROM hnsw_items WHERE content_hash = ?", (content_hash,))
        self._conn.commit()

    def search(self, query_vector: np.ndarray, top_k: int) -> list[tuple[str, float]]:
        query = np.asarray(query_vector, dtype=np.float32)
        if query.shape[0] != self.dimension:
            raise ValueError(
                f"query vector dimension mismatch: expected {self.dimension}, got {query.shape[0]}"
            )
        results = _core.hnsw_search(self.root, query.tolist(), top_k)
        scored: list[tuple[str, float]] = []
        for item_id, score in results:
            row = self._conn.execute(
                "SELECT content_hash FROM hnsw_items WHERE item_id = ?", (item_id,)
            ).fetchone()
            if row is not None:
                scored.append((row[0], score))
        return scored

    def count(self) -> int:
        cursor = self._conn.execute("SELECT COUNT(*) FROM hnsw_items")
        row = cursor.fetchone()
        return int(row[0]) if row else 0

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> HnswVectorStore:
        return self

    def __exit__(self, *_exc_info: object) -> None:
        self.close()
