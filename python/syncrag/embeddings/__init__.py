from __future__ import annotations

from syncrag.embeddings.base import BaseEmbeddingProvider, EmbeddingProvider
from syncrag.exceptions import ConfigurationError, ProviderNotInstalledError

_PROVIDER_REGISTRY: dict[str, str] = {
    "openai": "syncrag.embeddings.openai:OpenAIEmbeddingProvider",
    "gemini": "syncrag.embeddings.gemini:GeminiEmbeddingProvider",
    "ollama": "syncrag.embeddings.ollama:OllamaEmbeddingProvider",
    "sentence_transformers": (
        "syncrag.embeddings.sentence_transformers:SentenceTransformersProvider"
    ),
}


def create_provider(name: str, **kwargs: object) -> BaseEmbeddingProvider:
    target = _PROVIDER_REGISTRY.get(name)
    if target is None:
        available = ", ".join(sorted(_PROVIDER_REGISTRY))
        raise ConfigurationError(
            f"unknown embedding provider '{name}'; available providers: {available}"
        )

    module_path, _, class_name = target.partition(":")
    import importlib

    try:
        module = importlib.import_module(module_path)
    except ImportError as exc:
        extra = name.replace("_", "-")
        raise ProviderNotInstalledError(name, extra) from exc

    provider_class = getattr(module, class_name)
    return provider_class(**kwargs)


__all__ = [
    "BaseEmbeddingProvider",
    "EmbeddingProvider",
    "create_provider",
]
