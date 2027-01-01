# Benchmarks

This document describes the benchmark scripts in [`benchmarks/`](../benchmarks) and how to read their output. Benchmarks are not run in CI; they are run locally and their results are written to timestamped JSON files under `benchmarks/results/`, which are kept out of version control (only a `.gitkeep` placeholder is tracked) since results are machine- and run-specific.

## `bench_chunking_speed.py`

Measures raw throughput of the Rust chunking core in isolation, with no file I/O or embedding involved.

**What it does:** generates synthetic in-memory payloads at several sizes (1, 8, 32, and 64 MB), passes each through `_core.chunk_bytes` — a Rust-side function that chunks a raw byte buffer directly, without reading from disk — and times 5 repeats per payload size.

**What it measures:** the cost of content-defined chunking (FastCDC) and content hashing (BLAKE3) alone, independent of the file system or the index store. This isolates the core algorithmic cost from everything else in a sync.

**Run it with:**

```
python benchmarks/bench_chunking_speed.py
```

**Typical result:** sustained throughput in the range of 1.5–1.7 GB/s per core on typical development hardware, consistent across payload sizes once past the 1 MB case (smaller payloads show more fixed overhead relative to their size).

## `bench_full_vs_incremental.py`

Measures the difference between a full re-index and an incremental resync on a realistic corpus, which is the core claim of the project: sync cost should scale with the size of the change, not the size of the corpus.

**What it does:** builds a synthetic corpus of 200 files (roughly 4,000 words each), then times three scenarios against it using a deterministic, hash-based benchmark embedding provider (so results are not affected by network latency or a real embedding API's variance):

1. **Full sync** — indexing the corpus from nothing.
2. **Incremental resync** — calling `sync()` again immediately, with no changes, to measure the cost of detecting that nothing changed.
3. **Full rebuild** — deleting the index and re-indexing the same corpus from nothing, for comparison against the incremental case after a small edit.

**What it measures:** end-to-end sync latency under each scenario, reflecting the full pipeline — scan, diff, chunk, hash, embed, prune — not just the Rust core in isolation.

**Run it with:**

```
python benchmarks/bench_full_vs_incremental.py
```

**Typical result:** an incremental resync after a small change completes on the order of 140–150x faster than a full rebuild of the same corpus, since only the changed files are re-chunked and only their new chunks are re-embedded.

## Interpreting results across machines

Both scripts write a JSON file per run (named with a UTC timestamp) containing the raw timings, the environment's CPU count, and the payload or corpus parameters used, so results from different runs or different machines can be compared without relying on memory of what a previous run showed. Absolute numbers will vary with hardware; the relative comparison between scenarios in `bench_full_vs_incremental.py` is the more stable signal.
