from __future__ import annotations

import json
import os
import random
import shutil
import string
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from syncrag import Index
from syncrag.embeddings.base import BaseEmbeddingProvider
from collections.abc import Sequence

import numpy as np

RESULTS_DIR = Path(__file__).parent / "results"

FILE_COUNT = 200
WORDS_PER_FILE = 4000
FILES_CHANGED_ON_SECOND_SYNC = 1


class BenchmarkEmbeddingProvider(BaseEmbeddingProvider):
    name = "benchmark-embedding-v1"
    dimension = 32

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)
        vectors = np.zeros((len(texts), self.dimension), dtype=np.float32)
        for row, text in enumerate(texts):
            rng = np.random.default_rng(abs(hash(text)) % (2**32))
            vectors[row] = rng.standard_normal(self.dimension).astype(np.float32)
        return vectors


def random_word(rng: random.Random, length: int = 6) -> str:
    return "".join(rng.choices(string.ascii_lowercase, k=length))


def generate_corpus(root: Path, file_count: int, words_per_file: int, seed: int) -> None:
    rng = random.Random(seed)
    for i in range(file_count):
        words = [random_word(rng) for _ in range(words_per_file)]
        (root / f"doc_{i:04d}.txt").write_text(" ".join(words))


def run_benchmark() -> dict[str, object]:
    provider = BenchmarkEmbeddingProvider()

    with tempfile.TemporaryDirectory(prefix="syncrag_bench_") as tmp:
        root = Path(tmp)
        generate_corpus(root, FILE_COUNT, WORDS_PER_FILE, seed=42)

        with Index(root, embedding_provider=provider) as idx:
            start = time.perf_counter()
            initial_stats = idx.sync()
            initial_duration = time.perf_counter() - start

            rng = random.Random(7)
            changed_files = rng.sample(range(FILE_COUNT), FILES_CHANGED_ON_SECOND_SYNC)
            for file_index in changed_files:
                path = root / f"doc_{file_index:04d}.txt"
                existing = path.read_text()
                path.write_text(existing + " appended benchmark content")

            start = time.perf_counter()
            incremental_stats = idx.sync()
            incremental_duration = time.perf_counter() - start

            start = time.perf_counter()
            full_rebuild_root = Path(tmp) / "rebuild_copy"
            shutil.copytree(root, full_rebuild_root, ignore=shutil.ignore_patterns(".syncrag"))

        rebuild_provider = BenchmarkEmbeddingProvider()
        with Index(full_rebuild_root, embedding_provider=rebuild_provider) as rebuild_idx:
            full_rebuild_stats = rebuild_idx.sync()
        full_rebuild_duration = time.perf_counter() - start

        speedup = (
            full_rebuild_duration / incremental_duration
            if incremental_duration > 0
            else float("inf")
        )

        return {
            "file_count": FILE_COUNT,
            "words_per_file": WORDS_PER_FILE,
            "files_changed": FILES_CHANGED_ON_SECOND_SYNC,
            "initial_sync": {
                "duration_seconds": initial_duration,
                "chunks_embedded": initial_stats.chunks_embedded,
                "chunks_reused": initial_stats.chunks_reused,
            },
            "incremental_sync": {
                "duration_seconds": incremental_duration,
                "chunks_embedded": incremental_stats.chunks_embedded,
                "chunks_reused": incremental_stats.chunks_reused,
            },
            "full_rebuild_sync": {
                "duration_seconds": full_rebuild_duration,
                "chunks_embedded": full_rebuild_stats.chunks_embedded,
                "chunks_reused": full_rebuild_stats.chunks_reused,
            },
            "incremental_speedup_factor": speedup,
        }


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    result = run_benchmark()

    print(f"Corpus: {result['file_count']} files, {result['words_per_file']} words each")
    print(f"Files changed before second sync: {result['files_changed']}")
    print()
    print(
        f"Initial full sync:      "
        f"{result['initial_sync']['duration_seconds']:.4f}s, "
        f"{result['initial_sync']['chunks_embedded']} chunks embedded"
    )
    print(
        f"Incremental resync:     "
        f"{result['incremental_sync']['duration_seconds']:.4f}s, "
        f"{result['incremental_sync']['chunks_embedded']} chunks embedded, "
        f"{result['incremental_sync']['chunks_reused']} reused"
    )
    print(
        f"Full rebuild (fresh):   "
        f"{result['full_rebuild_sync']['duration_seconds']:.4f}s, "
        f"{result['full_rebuild_sync']['chunks_embedded']} chunks embedded"
    )
    print()
    print(f"Incremental speedup over full rebuild: {result['incremental_speedup_factor']:.1f}x")

    output = {
        "benchmark": "full_vs_incremental",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "platform": os.name,
        "result": result,
    }

    output_path = RESULTS_DIR / f"full_vs_incremental_{int(time.time())}.json"
    output_path.write_text(json.dumps(output, indent=2))
    print(f"\nResults written to {output_path}")


if __name__ == "__main__":
    main()
