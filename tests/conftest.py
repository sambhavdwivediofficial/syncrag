from __future__ import annotations

import hashlib
import shutil
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pytest
from syncrag.embeddings.base import BaseEmbeddingProvider

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "sample_docs"

_COMMON_WORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "and",
        "or",
        "but",
        "if",
        "so",
        "to",
        "of",
        "in",
        "on",
        "at",
        "by",
        "for",
        "with",
        "as",
        "from",
        "that",
        "this",
        "it",
        "its",
        "their",
        "they",
        "only",
        "not",
        "no",
        "never",
        "own",
    }
)


def _stable_seed(word: str) -> int:
    digest = hashlib.sha256(word.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], byteorder="big")


class MockEmbeddingProvider(BaseEmbeddingProvider):
    name = "mock-embedding-v1"
    dimension = 16

    def __init__(self, dimension: int = 16) -> None:
        self.dimension = dimension

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)

        vectors = np.zeros((len(texts), self.dimension), dtype=np.float32)
        for row, text in enumerate(texts):
            vectors[row] = self._vector_for_text(text)
        return vectors

    def _vector_for_text(self, text: str) -> np.ndarray:
        vector = np.zeros(self.dimension, dtype=np.float32)
        words = [w for w in text.lower().split() if w.isalpha()]
        if not words:
            return vector

        for word in words:
            weight = 0.05 if word in _COMMON_WORDS else 1.0
            rng = np.random.default_rng(_stable_seed(word))
            vector += weight * rng.standard_normal(self.dimension).astype(np.float32)

        norm = np.linalg.norm(vector)
        if norm > 0:
            vector /= norm
        return vector


@pytest.fixture
def mock_provider() -> MockEmbeddingProvider:
    return MockEmbeddingProvider()


@pytest.fixture
def sample_corpus(tmp_path: Path) -> Path:
    target = tmp_path / "corpus"
    shutil.copytree(FIXTURES_DIR, target)
    return target


@pytest.fixture
def empty_corpus(tmp_path: Path) -> Path:
    target = tmp_path / "empty_corpus"
    target.mkdir()
    return target
