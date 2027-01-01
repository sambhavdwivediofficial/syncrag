<p align="center">
  <img src="https://raw.githubusercontent.com/sambhavdwivediofficial/syncrag/main/docs/assets/image.png" alt="syncrag" width="420">
</p>

<p align="center">
  <strong>Incremental, content-addressed indexing for retrieval-augmented generation.</strong>
</p>

<p align="center">
  <a href="https://pypi.org/project/syncrag/"><img src="https://img.shields.io/pypi/v/syncrag.svg?color=blue" alt="PyPI version"></a>
  <a href="https://pypi.org/project/syncrag/"><img src="https://img.shields.io/pypi/pyversions/syncrag.svg" alt="Python versions"></a>
  <a href="https://github.com/sambhavdwivediofficial/syncrag/actions/workflows/ci.yml"><img src="https://github.com/sambhavdwivediofficial/syncrag/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <a href="https://github.com/sambhavdwivediofficial/syncrag/blob/main/LICENSE"><img src="https://img.shields.io/pypi/l/syncrag.svg" alt="License"></a>
  <a href="https://github.com/sambhavdwivediofficial/syncrag/releases"><img src="https://img.shields.io/github/v/release/sambhavdwivediofficial/syncrag" alt="Latest release"></a>
</p>

<p align="center">
  <a href="#the-problem">The Problem</a> ·
  <a href="#how-syncrag-works">How It Works</a> ·
  <a href="#installation">Installation</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#api-reference">API Reference</a> ·
  <a href="#embedding-providers">Embedding Providers</a> ·
  <a href="#vector-stores">Vector Stores</a> ·
  <a href="#command-line-interface">CLI</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="#design-principles">Design Principles</a> ·
  <a href="#architecture">Architecture</a>
</p>

---

Syncrag keeps a vector index synchronized with a folder or codebase on disk. Instead of re-chunking and re-embedding an entire corpus on every update, it walks the target directory, detects exactly which files changed since the last run, and re-processes only the content that actually moved. Unchanged chunks are recognized by content hash and reused as-is, even when surrounding content shifts.

## The Problem

Most RAG ingestion pipelines treat every sync as a full rebuild: walk every file, chunk every file, embed every chunk. That is correct but wasteful. As a corpus grows past a few thousand files, a full rebuild means:

- Re-paying embedding API cost for content that has not changed.
- Ingestion latency that scales with total corpus size, not with the size of the edit.
- "Live" indexing — keeping an index current as a codebase or document set changes continuously — becoming impractical beyond small, static datasets.

syncrag is built around a different invariant: **the cost of a sync should scale with the size of the change, not the size of the corpus.**

## How syncrag Works

1. **Scan.** syncrag walks the target directory, respecting `.gitignore`, and compares the current state of every file (size, modification time, content hash) against the last recorded state.
2. **Classify.** Each file is classified as added, modified, deleted, or unchanged. Unchanged files are skipped entirely — no I/O beyond the initial stat.
3. **Chunk.** Added and modified files are split using content-defined chunking (FastCDC), so an edit near the start of a file does not shift the boundaries of every chunk after it. Boundaries are determined by the content itself, not by fixed byte offsets.
4. **Hash.** Every chunk is identified by a [`BLAKE3`](https://github.com/BLAKE3-team/BLAKE3) content hash. A chunk with a hash the index has already seen — whether from the same file or a different one — is recognized as unchanged and is never re-embedded.
5. **Embed.** Only chunks with a genuinely new hash are sent to an embedding provider. The resulting vectors are written to the index alongside the chunk's content hash, file path, and byte offsets.
6. **Prune.** Chunks that no longer belong to any indexed file (from deletions or overwrites) are identified and removed from both the index and the vector store, keeping the two in lockstep.

The parts of this pipeline responsible for walking the file system, chunking, hashing, and maintaining the on-disk index are implemented in Rust and exposed to Python through native bindings, so the indexing path stays fast independent of corpus size. The embedding and query layers are implemented in Python behind a pluggable interface, since embedding models and vector backends change far more often than the indexing logic itself.

## Installation

```
pip install syncrag
```

Pre-built wheels are published for Linux, Windows, and macOS across Python 3.10–3.13. No Rust toolchain is required to install from PyPI.

## Quick Start

```python
from syncrag import Index

index = Index("./docs", embedding_provider="openai")

stats = index.sync()
print(stats)

results = index.query("how does authentication work?", top_k=5)
for result in results:
    print(result.path, result.score)
```

Calling `sync()` again after editing, adding, or removing files re-processes only what changed:

```python
stats = index.sync()
print(stats)
# sync complete in 0.04s: +0 files, ~1 modified, -0 deleted,
# 3 chunks embedded (41 reused), 0 orphan chunks pruned
```

## API Reference

### `Index`

```python
Index(
    root: str | Path,
    embedding_provider: BaseEmbeddingProvider | str | None = None,
    config: SyncragConfig | None = None,
    **embedding_kwargs,
)
```

Opens or creates an index rooted at `root`. The index's on-disk state lives in a `.syncrag/` directory inside `root`. `embedding_provider` accepts a provider name (`"openai"`, `"gemini"`, `"ollama"`, `"sentence-transformers"`), an already-constructed provider instance, or `None` to fall back to the project's configuration.

| Method | Description |
| --- | --- |
| `sync()` | Scans `root` for changes and brings the index up to date. Returns a `SyncStats` summary. |
| `query(text, top_k=None)` | Embeds `text`, searches the vector store, and returns ranked `QueryResult` entries. |
| `stats()` | Returns current index counts: indexed files, stored chunks, and stored vectors. |
| `close()` | Releases the underlying vector store connection. `Index` also supports use as a context manager. |

### `SyncStats`

Returned by every call to `sync()`:

| Field | Meaning |
| --- | --- |
| `files_added` | Files newly discovered since the last sync. |
| `files_modified` | Previously indexed files whose content changed. |
| `files_deleted` | Previously indexed files no longer present. |
| `chunks_embedded` | Chunks that required a new embedding call. |
| `chunks_reused` | Chunks whose content hash already existed in the index. |
| `orphans_pruned` | Chunks removed because no indexed file references them anymore. |
| `duration_seconds` | Wall-clock time for the sync. |

### `QueryResult`

Each result returned by `query()` carries the matched chunk's source `path`, its `text`, a similarity `score`, and the chunk's byte `offset` and `length` within the source file.

## Embedding Providers

syncrag defines a small `BaseEmbeddingProvider` interface so an index is never tied to one embedding backend:

| Provider | Identifier |
| --- | --- |
| OpenAI | `"openai"` |
| Google Gemini | `"gemini"` |
| Ollama (local models) | `"ollama"` |
| Sentence Transformers (local models) | `"sentence-transformers"` |

A custom provider is a class implementing `embed()` and `embed_batched()`; pass an instance directly as `embedding_provider` to use it in place of a built-in name.

## Vector Stores

The default vector store is a local, file-based SQLite database stored alongside the index — no external service required. [`Qdrant`](https://qdrant.tech/) and [`pgvector`](https://github.com/pgvector/pgvector) are supported as pluggable alternatives for deployments that already run one of those backends.

## Command-Line Interface

```
syncrag sync   ./docs
syncrag query  ./docs "how does authentication work?"
syncrag status ./docs
```

## Benchmarks

Reproducible benchmark scripts live in [`benchmarks/`](benchmarks) and write timestamped JSON results to `benchmarks/results/`. See [`docs/benchmarks.md`](docs/benchmarks.md) for methodology and the latest recorded numbers, including raw chunking throughput and full-sync-vs-incremental-resync comparisons.

## Design Principles

- **Proportional work.** A sync operation should cost roughly what the change costs, not what the corpus costs.
- **No external services required.** The index is a local, crash-safe store; there is no database server or message queue to run.
- **Small, explicit public API.** Creating an index, syncing it, and querying it are each a single, obvious call.
- **Pluggable at the boundaries.** Embedding providers and vector stores are interfaces, not assumptions.

## Architecture

A full description of the indexing pipeline, on-disk formats, and the Rust/Python boundary is in [`docs/architecture.md`](docs/architecture.md). Embedding provider internals are covered in [`docs/embedding_adapters.md`](docs/embedding_adapters.md).

## Status

syncrag is under active development. The public API and on-disk index format may change between releases until a stable 1.x line is declared.

## License

syncrag is licensed under the [`Apache License, Version 2.0`](LICENSE).
