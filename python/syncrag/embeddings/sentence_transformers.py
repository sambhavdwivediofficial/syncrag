from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from syncrag.embeddings.base import BaseEmbeddingProvider
from syncrag.exceptions import EmbeddingError, ProviderNotInstalledError

_DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


class SentenceTransformersProvider(BaseEmbeddingProvider):
    def __init__(
        self,
        model: str = _DEFAULT_MODEL,
        device: str | None = None,
        normalize: bool = True,
    ) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise ProviderNotInstalledError(
                "sentence_transformers", "sentence-transformers"
            ) from exc

        self.name = model
        self.normalize = normalize
        try:
            self._model = SentenceTransformer(model, device=device)
        except Exception as exc:
            raise EmbeddingError("sentence_transformers", str(exc)) from exc

        self.dimension = int(self._model.get_sentence_embedding_dimension())

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)
        try:
            vectors = self._model.encode(
                list(texts),
                normalize_embeddings=self.normalize,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
        except Exception as exc:
            raise EmbeddingError("sentence_transformers", str(exc)) from exc
        return np.asarray(vectors, dtype=np.float32)
