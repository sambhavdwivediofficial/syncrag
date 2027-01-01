# Embedding Adapters

syncrag treats the embedding model as a pluggable boundary, not an assumption baked into the indexing core. This document describes the provider interface and the built-in adapters.

## Why a pluggable interface

The Rust core and the sync pipeline never call an embedding API directly. They only know about content hashes and chunks. Embedding happens entirely on the Python side, behind a single abstract interface, so:

- Switching providers does not touch the index store's schema or the chunking logic.
- A chunk's embedding is recorded against both its content hash and the provider's name, so an index can hold embeddings from more than one provider at once (for example, while migrating from one model to another) without conflict.
- Adding a new provider means writing one adapter class — nothing elsewhere in the codebase needs to change.

## The provider interface

Every embedding provider implements `BaseEmbeddingProvider` (`syncrag/embeddings/base.py`):

| Member | Purpose |
| --- | --- |
| `name` | A stable string identifying the provider and model, used as part of the embedding's storage key so different providers' vectors never collide. |
| `dimension` | The length of the vectors this provider produces. |
| `embed(texts)` | Embeds a sequence of strings and returns their vectors. |
| `embed_batched(texts)` | Embeds a (potentially large) sequence of strings, handling batching against the provider's own limits internally. |
| `encode_for_storage(vector)` | Encodes a single vector into the byte representation the index store persists alongside a chunk's content hash. |

`create_provider(name, **kwargs)` (`syncrag/embeddings/__init__.py`) resolves a provider by its string identifier and keyword arguments — this is what `Index(embedding_provider="openai", ...)` calls internally.

## Built-in adapters

### OpenAI (`"openai"`)

Wraps the OpenAI embeddings API. Accepts a `model` keyword (for example `text-embedding-3-small`) and reads the API key from the environment in the standard way the OpenAI client expects.

### Gemini (`"gemini"`)

Wraps Google's Gemini embedding API. Accepts a `model` keyword and reads credentials from the environment.

### Ollama (`"ollama"`)

Targets a locally running [`Ollama`](https://ollama.com) instance for fully local embedding, with no external API calls. Accepts a `model` keyword naming the Ollama model to use, and a `base_url` keyword if Ollama is not running on its default local address.

### Sentence Transformers (`"sentence-transformers"`)

Runs a [`sentence-transformers`](https://www.sbert.net) model locally via the Python package of the same name. Accepts a `model` keyword naming any compatible model identifier. Useful when no network access to an embedding API is available or desired.

## Writing a custom adapter

A custom provider only needs to satisfy `BaseEmbeddingProvider`:

```python
from syncrag.embeddings.base import BaseEmbeddingProvider

class MyProvider(BaseEmbeddingProvider):
    name = "my-provider-v1"
    dimension = 768

    def embed(self, texts):
        ...

    def embed_batched(self, texts):
        return self.embed(texts)

    def encode_for_storage(self, vector):
        return vector.astype("float32").tobytes()
```

Pass an instance directly as `embedding_provider` to `Index(...)` in place of a provider name; syncrag never needs to know the adapter exists ahead of time.

## Embedding identity and reuse

A chunk is only re-embedded when its content hash has not already been embedded **by the active provider**. This means switching providers on an existing index does not reuse the previous provider's vectors — it embeds every chunk fresh under the new provider's name — while switching back to a provider used previously can reuse embeddings still present in the store, since the `(content_hash, provider_name)` pair for that work was never removed.
