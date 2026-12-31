from __future__ import annotations

from syncrag.config import ChunkingConfig, EmbeddingConfig, SyncragConfig
from syncrag.exceptions import (
    ConfigurationError,
    CorruptIndexError,
    EmbeddingDimensionMismatchError,
    EmbeddingError,
    IndexNotFoundError,
    InvalidRootError,
    ProviderNotInstalledError,
    QueryError,
    SyncragError,
    VectorStoreError,
)
from syncrag.index import Index, SyncStats
from syncrag.query import QueryResult

__version__ = "1.0.0"

__all__ = [
    "Index",
    "SyncStats",
    "QueryResult",
    "SyncragConfig",
    "ChunkingConfig",
    "EmbeddingConfig",
    "SyncragError",
    "IndexNotFoundError",
    "InvalidRootError",
    "CorruptIndexError",
    "EmbeddingError",
    "EmbeddingDimensionMismatchError",
    "ProviderNotInstalledError",
    "VectorStoreError",
    "QueryError",
    "ConfigurationError",
    "__version__",
]
