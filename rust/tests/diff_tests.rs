use syncrag_core::diff::{diff_chunks, diff_files, ChunkDiffKind, FileChangeKind, IndexedFileRecord};
use syncrag_core::walker::FileEntry;

fn file(path: &str, size: u64, modified: u128) -> FileEntry {
    FileEntry {
        relative_path: path.to_string(),
        size,
        modified_unix_ns: modified,
    }
}

fn indexed(path: &str, size: u64, modified: u128, hash: &str) -> IndexedFileRecord {
    IndexedFileRecord {
        relative_path: path.to_string(),
        size,
        modified_unix_ns: modified,
        content_hash: hash.to_string(),
    }
}

#[test]
fn new_file_is_reported_as_added() {
    let current = vec![file("new.txt", 42, 100)];
    let indexed_files = vec![];
    let changes = diff_files(&current, &indexed_files);
    assert_eq!(changes.len(), 1);
    assert_eq!(changes[0].relative_path, "new.txt");
    assert_eq!(changes[0].kind, FileChangeKind::Added);
}

#[test]
fn removed_file_is_reported_as_deleted() {
    let current = vec![];
    let indexed_files = vec![indexed("gone.txt", 10, 1, "h")];
    let changes = diff_files(&current, &indexed_files);
    assert_eq!(changes.len(), 1);
    assert_eq!(changes[0].kind, FileChangeKind::Deleted);
}

#[test]
fn file_with_same_size_and_mtime_is_unchanged() {
    let current = vec![file("same.txt", 500, 777)];
    let indexed_files = vec![indexed("same.txt", 500, 777, "h")];
    let changes = diff_files(&current, &indexed_files);
    assert_eq!(changes[0].kind, FileChangeKind::Unchanged);
}

#[test]
fn file_with_changed_mtime_is_modified() {
    let current = vec![file("same.txt", 500, 999)];
    let indexed_files = vec![indexed("same.txt", 500, 777, "h")];
    let changes = diff_files(&current, &indexed_files);
    assert_eq!(changes[0].kind, FileChangeKind::Modified);
}

#[test]
fn multiple_files_are_each_classified_independently() {
    let current = vec![
        file("added.txt", 1, 1),
        file("unchanged.txt", 2, 2),
        file("modified.txt", 30, 3),
    ];
    let indexed_files = vec![
        indexed("unchanged.txt", 2, 2, "h1"),
        indexed("modified.txt", 3, 3, "h2"),
        indexed("deleted.txt", 4, 4, "h3"),
    ];

    let changes = diff_files(&current, &indexed_files);
    assert_eq!(changes.len(), 4);

    let find = |path: &str| changes.iter().find(|c| c.relative_path == path).unwrap();
    assert_eq!(find("added.txt").kind, FileChangeKind::Added);
    assert_eq!(find("unchanged.txt").kind, FileChangeKind::Unchanged);
    assert_eq!(find("modified.txt").kind, FileChangeKind::Modified);
    assert_eq!(find("deleted.txt").kind, FileChangeKind::Deleted);
}

#[test]
fn chunk_diff_keeps_shared_hashes_and_flags_the_rest() {
    let previous = vec!["a".to_string(), "b".to_string()];
    let current = vec!["b".to_string(), "c".to_string()];
    let diff = diff_chunks(&previous, &current);

    let kept = diff.iter().filter(|e| e.kind == ChunkDiffKind::Keep).count();
    let added = diff.iter().filter(|e| e.kind == ChunkDiffKind::Add).count();
    let removed = diff.iter().filter(|e| e.kind == ChunkDiffKind::Remove).count();

    assert_eq!(kept, 1);
    assert_eq!(added, 1);
    assert_eq!(removed, 1);
}

#[test]
fn identical_chunk_lists_produce_only_keeps() {
    let hashes = vec!["x".to_string(), "y".to_string(), "z".to_string()];
    let diff = diff_chunks(&hashes, &hashes);
    assert!(diff.iter().all(|e| e.kind == ChunkDiffKind::Keep));
}
