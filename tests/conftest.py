from __future__ import annotations

import shutil
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pytest

from syncrag.embeddings.base import BaseEmbeddingProvider

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "sample_docs"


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
            digest = hash(text)
            rng = np.random.default_rng(abs(digest) % (2**32))
            vectors[row] = rng.standard_normal(self.dimension).astype(np.float32)
        return vectors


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
