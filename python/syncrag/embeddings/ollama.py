from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from syncrag.embeddings.base import BaseEmbeddingProvider
from syncrag.exceptions import EmbeddingError, ProviderNotInstalledError

_DEFAULT_MODEL = "nomic-embed-text"


class OllamaEmbeddingProvider(BaseEmbeddingProvider):
    def __init__(
        self,
        model: str = _DEFAULT_MODEL,
        host: str | None = None,
    ) -> None:
        try:
            import ollama
        except ImportError as exc:
            raise ProviderNotInstalledError("ollama", "ollama") from exc

        self.name = model
        self._client = ollama.Client(host=host) if host else ollama.Client()

        try:
            probe = self._client.embeddings(model=self.name, prompt="syncrag dimension probe")
        except Exception as exc:
            raise EmbeddingError("ollama", str(exc)) from exc

        self.dimension = len(probe["embedding"])

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)

        vectors: list[list[float]] = []
        for text in texts:
            try:
                result = self._client.embeddings(model=self.name, prompt=text)
            except Exception as exc:
                raise EmbeddingError("ollama", str(exc)) from exc
            vectors.append(result["embedding"])
        return np.asarray(vectors, dtype=np.float32)
