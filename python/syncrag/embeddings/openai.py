from __future__ import annotations

import os
from collections.abc import Sequence

import numpy as np

from syncrag.embeddings.base import BaseEmbeddingProvider
from syncrag.exceptions import EmbeddingError, ProviderNotInstalledError

_DIMENSIONS_BY_MODEL = {
    "text-embedding-3-small": 1536,
    "text-embedding-3-large": 3072,
    "text-embedding-ada-002": 1536,
}
_DEFAULT_MODEL = "text-embedding-3-small"
_MAX_RETRIES = 3


class OpenAIEmbeddingProvider(BaseEmbeddingProvider):
    default_batch_size = 256

    def __init__(
        self,
        model: str = _DEFAULT_MODEL,
        api_key: str | None = None,
        dimensions: int | None = None,
    ) -> None:
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise ProviderNotInstalledError("openai", "openai") from exc

        resolved_key = api_key or os.environ.get("OPENAI_API_KEY")
        if not resolved_key:
            raise EmbeddingError(
                "openai",
                "no API key provided; pass api_key= or set OPENAI_API_KEY",
            )

        self.name = model
        self._client = OpenAI(api_key=resolved_key)
        self.dimension = dimensions or _DIMENSIONS_BY_MODEL.get(model, 1536)

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)

        last_error: Exception | None = None
        for attempt in range(_MAX_RETRIES):
            try:
                response = self._client.embeddings.create(
                    model=self.name,
                    input=list(texts),
                    dimensions=self.dimension,
                )
                vectors = [item.embedding for item in response.data]
                return np.asarray(vectors, dtype=np.float32)
            except Exception as exc:
                last_error = exc
                if attempt == _MAX_RETRIES - 1:
                    break
        raise EmbeddingError("openai", str(last_error))
