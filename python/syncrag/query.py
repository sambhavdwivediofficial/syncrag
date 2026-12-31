from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from syncrag.exceptions import QueryError


@dataclass(frozen=True, slots=True)
class QueryResult:
    content_hash: str
    score: float
    relative_path: str
    offset: int
    length: int
    text: str

    def __str__(self) -> str:
        preview = self.text if len(self.text) <= 120 else f"{self.text[:117]}..."
        return f"[{self.score:.4f}] {self.relative_path} :: {preview}"


def run_query(
    root: Path,
    matches: list[tuple[str, float]],
    db_path: Path,
) -> list[QueryResult]:
    if not matches:
        return []

    if not db_path.exists():
        raise QueryError(f"index database not found at '{db_path}'")

    conn = sqlite3.connect(str(db_path))
    try:
        results: list[QueryResult] = []
        for content_hash, score in matches:
            row = conn.execute(
                """
                SELECT relative_path, offset, length
                FROM file_chunks
                WHERE content_hash = ?
                LIMIT 1
                """,
                (content_hash,),
            ).fetchone()

            if row is None:
                continue

            relative_path, offset, length = row
            text = _read_chunk_text(root, relative_path, offset, length)

            results.append(
                QueryResult(
                    content_hash=content_hash,
                    score=score,
                    relative_path=relative_path,
                    offset=offset,
                    length=length,
                    text=text,
                )
            )

        return results
    finally:
        conn.close()


def _read_chunk_text(root: Path, relative_path: str, offset: int, length: int) -> str:
    file_path = root / relative_path
    try:
        with file_path.open("rb") as handle:
            handle.seek(offset)
            raw = handle.read(length)
    except OSError:
        return ""
    return raw.decode("utf-8", errors="replace")
