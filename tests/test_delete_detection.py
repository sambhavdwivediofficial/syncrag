from __future__ import annotations

from syncrag import Index


def test_deleting_a_file_removes_it_from_the_index(sample_corpus, mock_provider) -> None:
    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        idx.sync()
        before = idx.stats()

        (sample_corpus / "notes.txt").unlink()
        stats = idx.sync()

        after = idx.stats()

        assert stats.files_deleted == 1
        assert after["files"] == before["files"] - 1


def test_deleting_a_file_prunes_its_unique_chunks(sample_corpus, mock_provider) -> None:
    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        idx.sync()
        before = idx.stats()

        (sample_corpus / "architecture.md").unlink()
        stats = idx.sync()

        after = idx.stats()

        assert stats.files_deleted == 1
        assert after["chunks"] <= before["chunks"]
        assert after["vectors"] == after["chunks"]


def test_deleting_all_files_empties_the_index(sample_corpus, mock_provider) -> None:
    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        idx.sync()

        for file in sample_corpus.iterdir():
            if file.is_file():
                file.unlink()

        stats = idx.sync()
        after = idx.stats()

        assert stats.files_deleted == 3
        assert after["files"] == 0
        assert after["chunks"] == 0
        assert after["vectors"] == 0


def test_recreating_a_deleted_file_reindexes_it(sample_corpus, mock_provider) -> None:
    with Index(sample_corpus, embedding_provider=mock_provider) as idx:
        idx.sync()

        target = sample_corpus / "intro.txt"
        content = target.read_text()
        target.unlink()
        idx.sync()

        target.write_text(content)
        stats = idx.sync()

        assert stats.files_added == 1
