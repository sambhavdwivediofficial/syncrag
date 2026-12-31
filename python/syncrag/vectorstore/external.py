from __future__ import annotations

from typing import Any

import numpy as np

from syncrag.exceptions import ProviderNotInstalledError, VectorStoreError
from syncrag.vectorstore.base import BaseVectorStore


class QdrantVectorStore(BaseVectorStore):
    def __init__(
        self,
        collection_name: str,
        dimension: int,
        url: str = "http://localhost:6333",
        api_key: str | None = None,
    ) -> None:
        try:
            from qdrant_client import QdrantClient
            from qdrant_client.models import Distance, PointStruct, VectorParams
        except ImportError as exc:
            raise ProviderNotInstalledError("qdrant", "qdrant") from exc

        self._PointStruct = PointStruct
        self.collection_name = collection_name
        self.dimension = dimension
        self._client = QdrantClient(url=url, api_key=api_key)

        existing = {c.name for c in self._client.get_collections().collections}
        if collection_name not in existing:
            self._client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(size=dimension, distance=Distance.COSINE),
            )

    @staticmethod
    def _point_id(content_hash: str) -> int:
        return int(content_hash[:16], 16)

    def upsert(self, content_hash: str, vector: np.ndarray) -> None:
        try:
            self._client.upsert(
                collection_name=self.collection_name,
                points=[
                    self._PointStruct(
                        id=self._point_id(content_hash),
                        vector=np.asarray(vector, dtype=np.float32).tolist(),
                        payload={"content_hash": content_hash},
                    )
                ],
            )
        except Exception as exc:
            raise VectorStoreError("qdrant", str(exc)) from exc

    def delete(self, content_hash: str) -> None:
        try:
            self._client.delete(
                collection_name=self.collection_name,
                points_selector=[self._point_id(content_hash)],
            )
        except Exception as exc:
            raise VectorStoreError("qdrant", str(exc)) from exc

    def search(self, query_vector: np.ndarray, top_k: int) -> list[tuple[str, float]]:
        try:
            results: Any = self._client.search(
                collection_name=self.collection_name,
                query_vector=np.asarray(query_vector, dtype=np.float32).tolist(),
                limit=top_k,
            )
        except Exception as exc:
            raise VectorStoreError("qdrant", str(exc)) from exc

        return [
            (point.payload["content_hash"], float(point.score)) for point in results
        ]


class PgVectorStore(BaseVectorStore):
    def __init__(
        self,
        dsn: str,
        table_name: str,
        dimension: int,
    ) -> None:
        try:
            import psycopg
        except ImportError as exc:
            raise ProviderNotInstalledError("pgvector", "pgvector") from exc

        self.table_name = table_name
        self.dimension = dimension
        self._conn = psycopg.connect(dsn, autocommit=True)
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
            cur.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {self.table_name} (
                    content_hash TEXT PRIMARY KEY,
                    embedding VECTOR({self.dimension})
                )
                """
            )

    def upsert(self, content_hash: str, vector: np.ndarray) -> None:
        values = np.asarray(vector, dtype=np.float32).tolist()
        try:
            with self._conn.cursor() as cur:
                cur.execute(
                    f"""
                    INSERT INTO {self.table_name} (content_hash, embedding)
                    VALUES (%s, %s)
                    ON CONFLICT (content_hash) DO UPDATE SET embedding = EXCLUDED.embedding
                    """,
                    (content_hash, values),
                )
        except Exception as exc:
            raise VectorStoreError("pgvector", str(exc)) from exc

    def delete(self, content_hash: str) -> None:
        try:
            with self._conn.cursor() as cur:
                cur.execute(
                    f"DELETE FROM {self.table_name} WHERE content_hash = %s",
                    (content_hash,),
                )
        except Exception as exc:
            raise VectorStoreError("pgvector", str(exc)) from exc

    def search(self, query_vector: np.ndarray, top_k: int) -> list[tuple[str, float]]:
        values = np.asarray(query_vector, dtype=np.float32).tolist()
        try:
            with self._conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT content_hash, 1 - (embedding <=> %s) AS score
                    FROM {self.table_name}
                    ORDER BY embedding <=> %s
                    LIMIT %s
                    """,
                    (values, values, top_k),
                )
                rows = cur.fetchall()
        except Exception as exc:
            raise VectorStoreError("pgvector", str(exc)) from exc

        return [(row[0], float(row[1])) for row in rows]
