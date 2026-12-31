use crate::walker::FileEntry;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum FileChangeKind {
    Added,
    Modified,
    Deleted,
    Unchanged,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FileChange {
    pub relative_path: String,
    pub kind: FileChangeKind,
}

#[derive(Debug, Clone)]
pub struct IndexedFileRecord {
    pub relative_path: String,
    pub size: u64,
    pub modified_unix_ns: u128,
    pub content_hash: String,
}

pub fn diff_files(
    current: &[FileEntry],
    indexed: &[IndexedFileRecord],
) -> Vec<FileChange> {
    let indexed_by_path: HashMap<&str, &IndexedFileRecord> = indexed
        .iter()
        .map(|r| (r.relative_path.as_str(), r))
        .collect();

    let current_by_path: HashMap<&str, &FileEntry> = current
        .iter()
        .map(|e| (e.relative_path.as_str(), e))
        .collect();

    let mut changes = Vec::new();

    for entry in current {
        match indexed_by_path.get(entry.relative_path.as_str()) {
            None => changes.push(FileChange {
                relative_path: entry.relative_path.clone(),
                kind: FileChangeKind::Added,
            }),
            Some(record) => {
                let kind = if record.size != entry.size
                    || record.modified_unix_ns != entry.modified_unix_ns
                {
                    FileChangeKind::Modified
                } else {
                    FileChangeKind::Unchanged
                };
                changes.push(FileChange {
                    relative_path: entry.relative_path.clone(),
                    kind,
                });
            }
        }
    }

    for record in indexed {
        if !current_by_path.contains_key(record.relative_path.as_str()) {
            changes.push(FileChange {
                relative_path: record.relative_path.clone(),
                kind: FileChangeKind::Deleted,
            });
        }
    }

    changes
}

pub fn confirm_modification_by_content(
    candidate_hash: &str,
    previous_hash: &str,
) -> bool {
    candidate_hash != previous_hash
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum ChunkDiffKind {
    Keep,
    Add,
    Remove,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ChunkDiffEntry {
    pub content_hash: String,
    pub kind: ChunkDiffKind,
}

pub fn diff_chunks(previous_hashes: &[String], current_hashes: &[String]) -> Vec<ChunkDiffEntry> {
    let previous_set: std::collections::HashSet<&str> =
        previous_hashes.iter().map(|s| s.as_str()).collect();
    let current_set: std::collections::HashSet<&str> =
        current_hashes.iter().map(|s| s.as_str()).collect();

    let mut entries = Vec::new();

    for hash in current_hashes {
        let kind = if previous_set.contains(hash.as_str()) {
            ChunkDiffKind::Keep
        } else {
            ChunkDiffKind::Add
        };
        entries.push(ChunkDiffEntry {
            content_hash: hash.clone(),
            kind,
        });
    }

    for hash in previous_hashes {
        if !current_set.contains(hash.as_str()) {
            entries.push(ChunkDiffEntry {
                content_hash: hash.clone(),
                kind: ChunkDiffKind::Remove,
            });
        }
    }

    entries
}

#[cfg(test)]
mod tests {
    use super::*;

    fn entry(path: &str, size: u64, modified: u128) -> FileEntry {
        FileEntry {
            relative_path: path.to_string(),
            size,
            modified_unix_ns: modified,
        }
    }

    fn record(path: &str, size: u64, modified: u128, hash: &str) -> IndexedFileRecord {
        IndexedFileRecord {
            relative_path: path.to_string(),
            size,
            modified_unix_ns: modified,
            content_hash: hash.to_string(),
        }
    }

    #[test]
    fn detects_added_file() {
        let current = vec![entry("a.txt", 10, 1)];
        let indexed = vec![];
        let changes = diff_files(&current, &indexed);
        assert_eq!(changes.len(), 1);
        assert_eq!(changes[0].kind, FileChangeKind::Added);
    }

    #[test]
    fn detects_deleted_file() {
        let current = vec![];
        let indexed = vec![record("a.txt", 10, 1, "hash1")];
        let changes = diff_files(&current, &indexed);
        assert_eq!(changes.len(), 1);
        assert_eq!(changes[0].kind, FileChangeKind::Deleted);
    }

    #[test]
    fn detects_modified_by_size_change() {
        let current = vec![entry("a.txt", 20, 1)];
        let indexed = vec![record("a.txt", 10, 1, "hash1")];
        let changes = diff_files(&current, &indexed);
        assert_eq!(changes[0].kind, FileChangeKind::Modified);
    }

    #[test]
    fn detects_unchanged_file() {
        let current = vec![entry("a.txt", 10, 1)];
        let indexed = vec![record("a.txt", 10, 1, "hash1")];
        let changes = diff_files(&current, &indexed);
        assert_eq!(changes[0].kind, FileChangeKind::Unchanged);
    }

    #[test]
    fn chunk_diff_classifies_add_keep_remove() {
        let previous = vec!["h1".to_string(), "h2".to_string(), "h3".to_string()];
        let current = vec!["h2".to_string(), "h3".to_string(), "h4".to_string()];
        let diff = diff_chunks(&previous, &current);

        let kept: Vec<_> = diff
            .iter()
            .filter(|e| e.kind == ChunkDiffKind::Keep)
            .collect();
        let added: Vec<_> = diff
            .iter()
            .filter(|e| e.kind == ChunkDiffKind::Add)
            .collect();
        let removed: Vec<_> = diff
            .iter()
            .filter(|e| e.kind == ChunkDiffKind::Remove)
            .collect();

        assert_eq!(kept.len(), 2);
        assert_eq!(added.len(), 1);
        assert_eq!(removed.len(), 1);
        assert_eq!(added[0].content_hash, "h4");
        assert_eq!(removed[0].content_hash, "h1");
    }
}
