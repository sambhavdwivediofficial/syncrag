from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

import numpy as np


@dataclass(frozen=True, slots=True)
class ScoredChunk:
    content_hash: str
    score: float
    text: str


@runtime_checkable
class VectorStore(Protocol):
    def upsert(self, content_hash: str, vector: np.ndarray) -> None: ...
    def delete(self, content_hash: str) -> None: ...
    def search(self, query_vector: np.ndarray, top_k: int) -> list[tuple[str, float]]: ...


class BaseVectorStore(ABC):
    @abstractmethod
    def upsert(self, content_hash: str, vector: np.ndarray) -> None:
        raise NotImplementedError

    @abstractmethod
    def delete(self, content_hash: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def search(self, query_vector: np.ndarray, top_k: int) -> list[tuple[str, float]]:
        raise NotImplementedError

    @staticmethod
    def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
        a_norm = np.linalg.norm(a)
        b_norm = np.linalg.norm(b)
        if a_norm == 0.0 or b_norm == 0.0:
            return 0.0
        return float(np.dot(a, b) / (a_norm * b_norm))
