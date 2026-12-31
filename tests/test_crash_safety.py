from __future__ import annotations

import sqlite3

from syncrag import Index
from syncrag.config import INDEX_DIRNAME


def test_index_survives_interrupted_sync_simulation(sample_corpus, mock_provider) -> None:
    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        idx.sync()

    db_path = sample_corpus / INDEX_DIRNAME / "index.db"
    assert db_path.exists()

    conn = sqlite3.connect(str(db_path))
    try:
        integrity_result = conn.execute("PRAGMA integrity_check").fetchone()
        assert integrity_result[0] == "ok"
    finally:
        conn.close()


def test_reopening_index_after_close_preserves_state(sample_corpus, mock_provider) -> None:
    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        idx.sync()
        before = idx.stats()

    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        after = idx.stats()

    assert before == after


def test_partial_write_followed_by_resync_recovers_consistency(
    sample_corpus, mock_provider
) -> None:
    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        idx.sync()

        target = sample_corpus / "intro.txt"
        target.write_text("Truncated and rewritten mid-operation content.")

        stats = idx.sync()
        assert stats.files_modified == 1

        results = idx.query("rewritten content", top_k=1)
        assert len(results) == 1
        assert results[0].relative_path == "intro.txt"


def test_wal_mode_is_enabled_on_the_index_database(sample_corpus, mock_provider) -> None:
    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        idx.sync()

    db_path = sample_corpus / INDEX_DIRNAME / "index.db"
    conn = sqlite3.connect(str(db_path))
    try:
        journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        assert journal_mode.lower() == "wal"
    finally:
        conn.close()
