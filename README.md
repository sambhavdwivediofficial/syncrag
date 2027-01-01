<p align="center">
  <img src="https://raw.githubusercontent.com/sambhavdwivediofficial/syncrag/refs/heads/main/docs/assets/image.png" alt="syncrag" width="420">
</p>

Syncrag is an incremental indexing engine for retrieval-augmented
generation (RAG). It watches a folder or codebase and keeps a vector
index synchronized with the content on disk, re-embedding only the
chunks that actually changed instead of rebuilding the entire index on
every run.

## The Problem

Document and code collections change continuously in real applications.
Most RAG setups handle this by re-chunking and re-embedding the entire
corpus on every update, which wastes embedding API calls, slows down
ingestion as the corpus grows, and makes "live" indexing impractical for
anything beyond small, static datasets.

## How syncrag Works

syncrag tracks the state of every file and chunk it has indexed. When
`sync()` is called, it walks the target directory, detects which files
have been added, modified, or deleted since the last sync, and applies
content-defined chunking to changed files so that an edit in one part of
a document only shifts the chunk boundaries near that edit, not the
entire file. Each chunk is identified by a content hash, so unchanged
chunks are recognized and skipped even when surrounding content moves.
Only chunks that are genuinely new or changed are sent to an embedding
provider and written into the index.

The parts of syncrag responsible for walking the file system, chunking
content, hashing, and maintaining the on-disk index are implemented in
Rust and exposed to Python through native bindings, so the indexing
path itself stays fast even as a corpus grows. The embedding and query
layers are implemented in Python with a pluggable provider interface,
since embedding models and vector backends change far more often than
the indexing logic itself.

## Design Principles

- **Only reprocess what changed.** A sync operation should do work
  proportional to the size of the change, not the size of the corpus.
- **No external services required.** The index is a local, crash-safe
  store; there is no database server or message queue to run.
- **Small, explicit public API.** Creating an index, syncing it, and
  querying it should each be a single, obvious call.
- **Pluggable embeddings.** syncrag does not tie a user to one
  embedding provider; any provider can be wired in through a common
  interface.

## Status

syncrag is under active development. The public API and on-disk index
format may change between releases until a stable 1.x line is declared.

## License

syncrag is licensed under the [`Apache License`](LICENSE).
