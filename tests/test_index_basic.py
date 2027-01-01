from __future__ import annotations

from pathlib import Path

from syncrag import Index
from syncrag.exceptions import InvalidRootError


def test_index_creation_requires_existing_directory(tmp_path: Path, mock_provider) -> None:
    missing = tmp_path / "does_not_exist"
    try:
        Index(missing, embedding_provider=mock_provider)
        raise AssertionError("expected InvalidRootError")
    except InvalidRootError:
        pass


def test_sync_indexes_all_files_in_fresh_corpus(sample_corpus, mock_provider) -> None:
    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        stats = idx.sync()

        assert stats.files_added == 3
        assert stats.files_modified == 0
        assert stats.files_deleted == 0
        assert stats.chunks_embedded > 0

        index_stats = idx.stats()
        assert index_stats["files"] == 3
        assert index_stats["vectors"] == index_stats["chunks"]


def test_second_sync_with_no_changes_does_nothing(sample_corpus, mock_provider) -> None:
    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        idx.sync()
        second = idx.sync()

        assert second.files_added == 0
        assert second.files_modified == 0
        assert second.files_deleted == 0
        assert second.chunks_embedded == 0


def test_sync_on_empty_corpus_is_a_no_op(empty_corpus, mock_provider) -> None:
    with Index(empty_corpus, embedding_provider=mock_provider) as idx:
        stats = idx.sync()

        assert stats.files_added == 0
        assert stats.files_modified == 0
        assert stats.files_deleted == 0


def test_query_returns_results_after_sync(sample_corpus, mock_provider) -> None:
    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        idx.sync()
        results = idx.query("how does chunking work", top_k=3)

        assert len(results) > 0
        assert all(result.score >= -1.0001 and result.score <= 1.0001 for result in results)


def test_query_before_sync_returns_no_results(sample_corpus, mock_provider) -> None:
    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        results = idx.query("anything", top_k=3)
        assert results == []
