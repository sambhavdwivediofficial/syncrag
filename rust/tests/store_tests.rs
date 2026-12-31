use syncrag_core::chunker::Chunk;
use syncrag_core::store::atomic::{
    apply_file_sync, get_chunks_without_embedding, get_indexed_file, list_indexed_files,
    prune_orphan_chunks, remove_file, set_chunk_embedding, FileSyncPlan,
};
use syncrag_core::store::IndexStore;
use tempfile::tempdir;

fn plan(path: &str, hash: &str, chunk_hash: &str) -> FileSyncPlan {
    FileSyncPlan {
        relative_path: path.to_string(),
        size: 128,
        modified_unix_ns: 42,
        file_content_hash: hash.to_string(),
        chunks: vec![Chunk {
            offset: 0,
            length: 128,
            content_hash: chunk_hash.to_string(),
        }],
    }
}

#[test]
fn sync_and_read_back_roundtrips() {
    let mut store = IndexStore::open_in_memory().unwrap();
    apply_file_sync(&mut store.conn, &plan("a.txt", "fh1", "ch1")).unwrap();

    let record = get_indexed_file(&store.conn, "a.txt").unwrap().unwrap();
    assert_eq!(record.content_hash, "fh1");
    assert_eq!(record.size, 128);
}

#[test]
fn listing_returns_all_indexed_files() {
    let mut store = IndexStore::open_in_memory().unwrap();
    apply_file_sync(&mut store.conn, &plan("a.txt", "fh1", "ch1")).unwrap();
    apply_file_sync(&mut store.conn, &plan("b.txt", "fh2", "ch2")).unwrap();

    let all = list_indexed_files(&store.conn).unwrap();
    assert_eq!(all.len(), 2);
}

#[test]
fn removing_a_file_drops_its_record() {
    let mut store = IndexStore::open_in_memory().unwrap();
    apply_file_sync(&mut store.conn, &plan("a.txt", "fh1", "ch1")).unwrap();
    remove_file(&mut store.conn, "a.txt").unwrap();

    assert!(get_indexed_file(&store.conn, "a.txt").unwrap().is_none());
}

#[test]
fn orphaned_chunks_are_pruned_after_removal() {
    let mut store = IndexStore::open_in_memory().unwrap();
    apply_file_sync(&mut store.conn, &plan("a.txt", "fh1", "shared")).unwrap();
    remove_file(&mut store.conn, "a.txt").unwrap();

    let pruned = prune_orphan_chunks(&mut store.conn).unwrap();
    assert_eq!(pruned, 1);
}

#[test]
fn chunk_shared_by_two_files_survives_one_removal() {
    let mut store = IndexStore::open_in_memory().unwrap();
    apply_file_sync(&mut store.conn, &plan("a.txt", "fh1", "shared")).unwrap();
    apply_file_sync(&mut store.conn, &plan("b.txt", "fh2", "shared")).unwrap();

    remove_file(&mut store.conn, "a.txt").unwrap();
    let pruned = prune_orphan_chunks(&mut store.conn).unwrap();

    assert_eq!(pruned, 0);
    assert!(get_indexed_file(&store.conn, "b.txt").unwrap().is_some());
}

#[test]
fn embeddings_are_tracked_as_missing_until_set() {
    let mut store = IndexStore::open_in_memory().unwrap();
    apply_file_sync(&mut store.conn, &plan("a.txt", "fh1", "ch1")).unwrap();

    let missing_before = get_chunks_without_embedding(&store.conn, "model-a").unwrap();
    assert_eq!(missing_before.len(), 1);

    set_chunk_embedding(&store.conn, "ch1", &[1, 2, 3, 4], "model-a").unwrap();

    let missing_after = get_chunks_without_embedding(&store.conn, "model-a").unwrap();
    assert!(missing_after.is_empty());
}

#[test]
fn changing_embedding_model_marks_chunk_as_missing_again() {
    let mut store = IndexStore::open_in_memory().unwrap();
    apply_file_sync(&mut store.conn, &plan("a.txt", "fh1", "ch1")).unwrap();
    set_chunk_embedding(&store.conn, "ch1", &[1, 2, 3, 4], "model-a").unwrap();

    let missing_for_other_model = get_chunks_without_embedding(&store.conn, "model-b").unwrap();
    assert_eq!(missing_for_other_model.len(), 1);
}

#[test]
fn resyncing_a_file_does_not_duplicate_file_chunk_rows() {
    let mut store = IndexStore::open_in_memory().unwrap();
    apply_file_sync(&mut store.conn, &plan("a.txt", "fh1", "ch1")).unwrap();
    apply_file_sync(&mut store.conn, &plan("a.txt", "fh1", "ch1")).unwrap();

    let mut stmt = store
        .conn
        .prepare("SELECT COUNT(*) FROM file_chunks WHERE relative_path = 'a.txt'")
        .unwrap();
    let count: i64 = stmt.query_row([], |r| r.get(0)).unwrap();
    assert_eq!(count, 1);
}

#[test]
fn store_persists_across_reopen_on_disk() {
    let dir = tempdir().unwrap();
    let db_path = dir.path().join(".syncrag").join("index.db");

    {
        let mut store = IndexStore::open(&db_path).unwrap();
        apply_file_sync(&mut store.conn, &plan("a.txt", "fh1", "ch1")).unwrap();
    }

    let reopened = IndexStore::open(&db_path).unwrap();
    let record = get_indexed_file(&reopened.conn, "a.txt").unwrap();
    assert!(record.is_some());
}
