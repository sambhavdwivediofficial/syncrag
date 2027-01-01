from __future__ import annotations

import os
from collections.abc import Sequence

import numpy as np

from syncrag.embeddings.base import BaseEmbeddingProvider
from syncrag.exceptions import EmbeddingError, ProviderNotInstalledError

_DEFAULT_MODEL = "models/text-embedding-004"
_DEFAULT_DIMENSION = 768


class GeminiEmbeddingProvider(BaseEmbeddingProvider):
    default_batch_size = 100

    def __init__(
        self,
        model: str = _DEFAULT_MODEL,
        api_key: str | None = None,
        dimension: int = _DEFAULT_DIMENSION,
    ) -> None:
        try:
            from google import genai
        except ImportError as exc:
            raise ProviderNotInstalledError("gemini", "gemini") from exc

        resolved_key = api_key or os.environ.get("GEMINI_API_KEY")
        if not resolved_key:
            raise EmbeddingError(
                "gemini",
                "no API key provided; pass api_key= or set GEMINI_API_KEY",
            )

        self.name = model
        self.dimension = dimension
        self._client = genai.Client(api_key=resolved_key)

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)

        try:
            response = self._client.models.embed_content(
                model=self.name,
                contents=list(texts),
            )
            vectors = [embedding.values for embedding in response.embeddings]
            return np.asarray(vectors, dtype=np.float32)
        except Exception as exc:
            raise EmbeddingError("gemini", str(exc)) from exc
