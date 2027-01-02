# Changelog

All notable changes to this project will be documented in this file.

The format is based on [`Keep a Changelog`](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [`Semantic Versioning`](https://semver.org/spec/v2.0.0.html).

## [1.1.0] - 2027-01-02

### Added

- HNSW-based approximate nearest neighbor vector search, backed by an
  LMDB-based native index, for fast similarity search over large numbers
  of vectors. Enabled per-index via `SyncragConfig(vector_store="hnsw")`.
- Incremental vector insertion, update, and deletion for the HNSW store,
  matching the existing incremental semantics of a sync.
- Optional `file_types` and `path` keyword arguments on `Index.query()`
  for filtering semantic search results by file extension or path
  substring.

### Changed

- The local SQLite-backed vector store remains the default and is kept
  as the fallback implementation for smaller indexes and for
  environments where the native HNSW extension is unavailable.

## [1.0.0] - 2027-01-01

### Added

- Initial public release of syncrag, an incremental indexing engine for
  retrieval-augmented generation (RAG).
- Rust core for directory walking, content-defined chunking, content
  hashing, and a crash-safe SQLite-backed index store, exposed to
  Python through native bindings.
- Python `Index` API with `sync()`, `query()`, and `stats()` for
  creating and maintaining an incremental index over a folder.
- Pluggable embedding provider interface, with built-in support for
  OpenAI, Gemini, Ollama, and Sentence Transformers.
- Pluggable vector store interface, with a local SQLite-backed store
  and support for Qdrant and pgvector.
- Command-line interface with `sync`, `query`, and `status`
  subcommands.
- Packaging metadata, licensing, CI/CD workflows, and contributor
  documentation.
