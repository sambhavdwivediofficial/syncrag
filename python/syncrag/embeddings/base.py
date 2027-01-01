from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Protocol, runtime_checkable

import numpy as np


@runtime_checkable
class EmbeddingProvider(Protocol):
    name: str
    dimension: int

    def embed(self, texts: Sequence[str]) -> np.ndarray: ...


class BaseEmbeddingProvider(ABC):
    name: str
    dimension: int
    default_batch_size: int = 64

    @abstractmethod
    def embed(self, texts: Sequence[str]) -> np.ndarray:
        raise NotImplementedError

    def embed_batched(
        self, texts: Sequence[str], batch_size: int | None = None
    ) -> np.ndarray:
        effective_batch_size = batch_size or self.default_batch_size
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)

        batches: list[np.ndarray] = []
        for start in range(0, len(texts), effective_batch_size):
            chunk = texts[start : start + effective_batch_size]
            batches.append(self.embed(chunk))
        return np.concatenate(batches, axis=0)

    def encode_for_storage(self, vector: np.ndarray) -> bytes:
        return np.asarray(vector, dtype=np.float32).tobytes()

    def decode_from_storage(self, data: bytes) -> np.ndarray:
        return np.frombuffer(data, dtype=np.float32).reshape(self.dimension)

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name!r}, dimension={self.dimension})"
