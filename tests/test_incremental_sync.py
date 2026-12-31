from __future__ import annotations

from pathlib import Path

from syncrag import Index


def test_editing_one_file_only_re_embeds_its_own_chunks(sample_corpus, mock_provider) -> None:
    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        first_stats = idx.sync()
        assert first_stats.chunks_embedded > 0

        edited_file = sample_corpus / "notes.txt"
        original_text = edited_file.read_text()
        edited_file.write_text(original_text + "\nOne more sentence was appended here.\n")

        second_stats = idx.sync()

        assert second_stats.files_added == 0
        assert second_stats.files_modified == 1
        assert second_stats.files_deleted == 0
        assert second_stats.chunks_embedded > 0
        assert second_stats.chunks_embedded < first_stats.chunks_embedded


def test_adding_a_new_file_only_embeds_that_files_chunks(sample_corpus, mock_provider) -> None:
    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        idx.sync()

        new_file = sample_corpus / "extra.txt"
        new_file.write_text("A brand new document added after the initial sync.")

        stats = idx.sync()

        assert stats.files_added == 1
        assert stats.files_modified == 0
        assert stats.files_deleted == 0
        assert stats.chunks_embedded > 0


def test_unrelated_files_are_not_resynced_when_one_file_changes(
    sample_corpus, mock_provider
) -> None:
    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        idx.sync()

        edited_file = sample_corpus / "intro.txt"
        edited_file.write_text("Completely replaced content for this file.")

        stats = idx.sync()

        assert stats.files_modified == 1
        assert stats.files_added == 0
        assert stats.files_deleted == 0


def test_repeated_syncs_are_idempotent(sample_corpus, mock_provider) -> None:
    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        idx.sync()
        stats_a = idx.sync()
        stats_b = idx.sync()

        assert stats_a.files_added == stats_a.files_modified == stats_a.files_deleted == 0
        assert stats_b.files_added == stats_b.files_modified == stats_b.files_deleted == 0
