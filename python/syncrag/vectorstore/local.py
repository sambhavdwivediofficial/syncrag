from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np

from syncrag.exceptions import VectorStoreError
from syncrag.vectorstore.base import BaseVectorStore


class LocalSqliteVectorStore(BaseVectorStore):
    def __init__(self, db_path: Path, dimension: int) -> None:
        self.db_path = db_path
        self.dimension = dimension
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(db_path))
        self._conn.execute("PRAGMA journal_mode = WAL")
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS vectors (
                content_hash TEXT PRIMARY KEY,
                vector BLOB NOT NULL
            )
            """
        )
        self._conn.commit()

    def upsert(self, content_hash: str, vector: np.ndarray) -> None:
        flattened = np.asarray(vector, dtype=np.float32)
        if flattened.shape[0] != self.dimension:
            raise VectorStoreError(
                "local",
                f"vector dimension mismatch: expected {self.dimension}, "
                f"got {flattened.shape[0]}",
            )
        self._conn.execute(
            """
            INSERT INTO vectors (content_hash, vector) VALUES (?, ?)
            ON CONFLICT(content_hash) DO UPDATE SET vector = excluded.vector
            """,
            (content_hash, flattened.tobytes()),
        )
        self._conn.commit()

    def delete(self, content_hash: str) -> None:
        self._conn.execute("DELETE FROM vectors WHERE content_hash = ?", (content_hash,))
        self._conn.commit()

    def search(self, query_vector: np.ndarray, top_k: int) -> list[tuple[str, float]]:
        query = np.asarray(query_vector, dtype=np.float32)
        if query.shape[0] != self.dimension:
            raise VectorStoreError(
                "local",
                f"query vector dimension mismatch: expected {self.dimension}, "
                f"got {query.shape[0]}",
            )

        cursor = self._conn.execute("SELECT content_hash, vector FROM vectors")
        scored: list[tuple[str, float]] = []
        for content_hash, blob in cursor:
            candidate = np.frombuffer(blob, dtype=np.float32)
            score = self.cosine_similarity(query, candidate)
            scored.append((content_hash, score))

        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]

    def count(self) -> int:
        cursor = self._conn.execute("SELECT COUNT(*) FROM vectors")
        row = cursor.fetchone()
        return int(row[0]) if row else 0

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "LocalSqliteVectorStore":
        return self

    def __exit__(self, *_exc_info: object) -> None:
        self.close()
