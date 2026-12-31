from __future__ import annotations

import json
import os
import random
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from syncrag import _core

RESULTS_DIR = Path(__file__).parent / "results"

SIZES_MB = [1, 8, 32, 64]
REPEATS = 5
MIN_SIZE = 2048
AVG_SIZE = 8192
MAX_SIZE = 32768


def generate_payload(size_mb: int, seed: int) -> bytes:
    rng = random.Random(seed)
    chunk = bytes(rng.getrandbits(8) for _ in range(4096))
    repeats = (size_mb * 1024 * 1024) // len(chunk) + 1
    return (chunk * repeats)[: size_mb * 1024 * 1024]


def run_single(size_mb: int) -> dict[str, float]:
    payload = generate_payload(size_mb, seed=size_mb)
    timings: list[float] = []
    chunk_counts: list[int] = []

    for _ in range(REPEATS):
        start = time.perf_counter()
        chunks = _core.chunk_bytes(payload, MIN_SIZE, AVG_SIZE, MAX_SIZE)
        elapsed = time.perf_counter() - start
        timings.append(elapsed)
        chunk_counts.append(len(chunks))

    throughput_mb_s = [size_mb / t for t in timings]

    return {
        "size_mb": size_mb,
        "mean_seconds": statistics.mean(timings),
        "stdev_seconds": statistics.stdev(timings) if len(timings) > 1 else 0.0,
        "min_seconds": min(timings),
        "max_seconds": max(timings),
        "mean_throughput_mb_s": statistics.mean(throughput_mb_s),
        "chunk_count": chunk_counts[0],
    }


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    results = [run_single(size_mb) for size_mb in SIZES_MB]

    print(f"{'size (MB)':>10} {'mean (s)':>10} {'stdev (s)':>10} {'MB/s':>10} {'chunks':>8}")
    for row in results:
        print(
            f"{row['size_mb']:>10} "
            f"{row['mean_seconds']:>10.4f} "
            f"{row['stdev_seconds']:>10.4f} "
            f"{row['mean_throughput_mb_s']:>10.2f} "
            f"{row['chunk_count']:>8}"
        )

    output = {
        "benchmark": "chunking_speed",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "config": {
            "min_size": MIN_SIZE,
            "avg_size": AVG_SIZE,
            "max_size": MAX_SIZE,
            "repeats": REPEATS,
        },
        "platform": os.name,
        "results": results,
    }

    output_path = RESULTS_DIR / f"chunking_speed_{int(time.time())}.json"
    output_path.write_text(json.dumps(output, indent=2))
    print(f"\nResults written to {output_path}")


if __name__ == "__main__":
    main()
