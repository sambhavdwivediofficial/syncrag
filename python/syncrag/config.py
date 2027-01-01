from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from syncrag.exceptions import ConfigurationError

DEFAULT_MIN_CHUNK_SIZE = 2048
DEFAULT_AVG_CHUNK_SIZE = 8192
DEFAULT_MAX_CHUNK_SIZE = 32768
DEFAULT_TOP_K = 5
DEFAULT_CONFIG_FILENAME = "config.json"
INDEX_DIRNAME = ".syncrag"
VALID_VECTOR_STORES = ("sqlite", "hnsw")


@dataclass(frozen=True, slots=True)
class ChunkingConfig:
    min_size: int = DEFAULT_MIN_CHUNK_SIZE
    avg_size: int = DEFAULT_AVG_CHUNK_SIZE
    max_size: int = DEFAULT_MAX_CHUNK_SIZE

    def __post_init__(self) -> None:
        if not (0 < self.min_size < self.avg_size < self.max_size):
            raise ConfigurationError(
                "chunking sizes must satisfy 0 < min_size < avg_size < max_size, "
                f"got min={self.min_size}, avg={self.avg_size}, max={self.max_size}"
            )


@dataclass(frozen=True, slots=True)
class EmbeddingConfig:
    provider: str = "sentence_transformers"
    model: str | None = None
    batch_size: int = 64
    extra: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.batch_size <= 0:
            raise ConfigurationError(
                f"embedding batch_size must be positive, got {self.batch_size}"
            )


@dataclass(frozen=True, slots=True)
class SyncragConfig:
    chunking: ChunkingConfig = field(default_factory=ChunkingConfig)
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)
    top_k: int = DEFAULT_TOP_K
    ignore_patterns: tuple[str, ...] = field(default_factory=tuple)
    vector_store: str = "sqlite"

    def __post_init__(self) -> None:
        if self.top_k <= 0:
            raise ConfigurationError(f"top_k must be positive, got {self.top_k}")
        if self.vector_store not in VALID_VECTOR_STORES:
            raise ConfigurationError(
                f"vector_store must be one of {VALID_VECTOR_STORES}, got '{self.vector_store}'"
            )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SyncragConfig:
        chunking_data = data.get("chunking", {})
        embedding_data = data.get("embedding", {})
        return cls(
            chunking=ChunkingConfig(**chunking_data) if chunking_data else ChunkingConfig(),
            embedding=EmbeddingConfig(**embedding_data) if embedding_data else EmbeddingConfig(),
            top_k=data.get("top_k", DEFAULT_TOP_K),
            ignore_patterns=tuple(data.get("ignore_patterns", ())),
            vector_store=data.get("vector_store", "sqlite"),
        )

    def save(self, root: Path) -> None:
        config_path = root / INDEX_DIRNAME / DEFAULT_CONFIG_FILENAME
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(json.dumps(self.to_dict(), indent=2, sort_keys=True))

    @classmethod
    def load(cls, root: Path) -> SyncragConfig:
        config_path = root / INDEX_DIRNAME / DEFAULT_CONFIG_FILENAME
        if not config_path.exists():
            return cls()
        try:
            data = json.loads(config_path.read_text())
        except (json.JSONDecodeError, OSError) as exc:
            raise ConfigurationError(f"failed to read config at '{config_path}': {exc}") from exc
        return cls.from_dict(data)

    @classmethod
    def load_or_create(cls, root: Path, **overrides: Any) -> SyncragConfig:
        existing = cls.load(root)
        if overrides:
            merged = existing.to_dict()
            merged.update(overrides)
            return cls.from_dict(merged)
        return existing
