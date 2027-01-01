# Architecture

This document describes how syncrag is put together: the indexing pipeline, the on-disk formats, and the boundary between the Rust core and the Python API.

## Overview

syncrag is split into two layers:

- A **Rust core** (`rust/`, compiled as the native extension `syncrag._core`) that owns everything that has to be fast and correct at the byte level: walking the file system, content-defined chunking, content hashing, and the on-disk index store.
- A **Python layer** (`python/syncrag/`) that owns everything that changes independently of the indexing path: the public `Index` API, embedding providers, vector stores, configuration, and the CLI.

The split exists because embedding models, vector backends, and configuration conventions change far more often than directory-walking and chunking logic. Keeping the volatile parts in Python keeps the native core stable and lets new providers or stores be added without touching Rust at all.

## The Sync Pipeline

A call to `Index.sync()` runs the following stages, in order:

### 1. Scan (`rust/src/walker.rs`)

The target directory is walked using the [`ignore`](https://docs.rs/ignore) crate, which respects `.gitignore` and other standard ignore files. For every file encountered, its size and modification time are compared against the last recorded state in the index store.

### 2. Diff (`rust/src/diff.rs`)

Each file is classified into one of: `Added`, `Modified`, `Deleted`, or unchanged (and therefore skipped). A file is only reconsidered for modification if its size or modification time differs from what was last recorded — files that have not been touched are never read from disk during a sync.

### 3. Chunk (`rust/src/chunker.rs`)

Added and modified files are split into chunks using [`FastCDC`](https://docs.rs/fastcdc) (the 2020 variant), a content-defined chunking algorithm. Unlike fixed-size chunking, FastCDC's boundaries are determined by a rolling hash over the content itself, so inserting or deleting bytes near the start of a file shifts only the chunks adjacent to the edit — not every chunk boundary after it. This is the property that makes chunk reuse possible across edits.

### 4. Hash (`rust/src/hasher.rs`)

Every chunk is identified by a [`BLAKE3`](https://github.com/BLAKE3-team/BLAKE3) hash of its content. Content hashing, rather than position-based identity, means a chunk that reappears — in the same file after an edit, or in an entirely different file — is recognized as already indexed and is never re-embedded.

### 5. Apply (`rust/src/store/`)

The file's new state (size, modification time, content hash) and its chunk boundaries are written to the index store in a single transaction, so a crash mid-sync cannot leave the index in an inconsistent state. The store is a SQLite database (via [`rusqlite`](https://docs.rs/rusqlite), built with the bundled SQLite so no system SQLite installation is required), opened in WAL mode for safe concurrent reads during a write.

### 6. Embed (Python: `syncrag/index.py`, `syncrag/embeddings/`)

Back in Python, the set of chunk hashes that do not yet have an embedding for the active provider is computed. Only those chunks are read from disk, decoded, and sent to the configured embedding provider in a batch. The resulting vectors are written both into the Rust-owned store (as an `(content_hash, provider_name) -> embedding` record) and into the Python-owned vector store used for similarity search.

### 7. Prune (Rust + Python)

Chunks that no longer belong to any indexed file — because a file was deleted or because an edit caused a chunk's content to no longer appear anywhere — are identified and removed from the index store. The corresponding vectors are removed from the vector store in the same step, so the two stores never drift apart.

## On-Disk Layout

Every indexed root directory gets a single `.syncrag/` directory:

```
<root>/.syncrag/
  index.db     # files, chunks, and embedding records (Rust-owned)
  vectors.db   # vector store for similarity search (Python-owned)
  config.toml  # resolved SyncragConfig for this root
```

`index.db` and `vectors.db` are kept as separate SQLite databases deliberately: the index store's schema and write path are owned entirely by the Rust core and must stay stable across embedding providers and vector store backends, while the vector store's schema is owned by whichever `BaseVectorStore` implementation is active and may vary (a local SQLite store, Qdrant, or pgvector all shape this differently).

## The Rust/Python Boundary

The native extension is built with [`PyO3`](https://pyo3.rs) and [`maturin`](https://www.maturin.rs/), targeting the stable ABI (`abi3-py310`) so a single compiled wheel per platform works across Python 3.10 and later, without a rebuild per Python version.

The core exposes a small, explicit function surface to Python — directory scanning, chunking, applying a sync, pruning, and the embedding-bookkeeping queries — rather than exposing its internal types directly. This keeps the boundary narrow and lets the Rust internals change freely as long as that function surface stays stable.

## Configuration

`SyncragConfig` (`syncrag/config.py`) is a frozen, slotted dataclass loaded from `.syncrag/config.toml` if present, or created with defaults on first use. It controls chunking parameters (minimum, average, and maximum chunk size), the default embedding provider and model, and the default `top_k` for queries.
