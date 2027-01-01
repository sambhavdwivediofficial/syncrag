# Changelog

All notable changes to this project will be documented in this file.

The format is based on [`Keep a Changelog`](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [`Semantic Versioning`](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
