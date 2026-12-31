use crate::errors::{CoreError, CoreResult};
use ignore::WalkBuilder;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::time::UNIX_EPOCH;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FileEntry {
    pub relative_path: String,
    pub size: u64,
    pub modified_unix_ns: u128,
}

pub fn walk_directory(root: &Path) -> CoreResult<Vec<FileEntry>> {
    if !root.exists() {
        return Err(CoreError::Path(format!(
            "path does not exist: {}",
            root.display()
        )));
    }
    if !root.is_dir() {
        return Err(CoreError::Path(format!(
            "path is not a directory: {}",
            root.display()
        )));
    }

    let mut entries = Vec::new();
    let walker = WalkBuilder::new(root)
        .hidden(true)
        .git_ignore(true)
        .git_global(false)
        .git_exclude(false)
        .follow_links(false)
        .build();

    for result in walker {
        let dir_entry = result?;
        let path = dir_entry.path();

        if path.is_dir() {
            continue;
        }

        let metadata = dir_entry.metadata()?;
        let modified = metadata
            .modified()
            .ok()
            .and_then(|t| t.duration_since(UNIX_EPOCH).ok())
            .map(|d| d.as_nanos())
            .unwrap_or(0);

        let relative = path
            .strip_prefix(root)
            .map_err(|_| CoreError::Path(format!("failed to relativize path: {}", path.display())))?;

        entries.push(FileEntry {
            relative_path: normalize_path(relative),
            size: metadata.len(),
            modified_unix_ns: modified,
        });
    }

    Ok(entries)
}

pub fn read_file_bytes(root: &Path, relative_path: &str) -> CoreResult<Vec<u8>> {
    let full_path = resolve_relative(root, relative_path)?;
    Ok(std::fs::read(full_path)?)
}

pub fn resolve_relative(root: &Path, relative_path: &str) -> CoreResult<PathBuf> {
    let candidate = root.join(relative_path);
    let canonical_root = root
        .canonicalize()
        .map_err(|e| CoreError::Path(format!("failed to canonicalize root: {e}")))?;
    let canonical_candidate = candidate
        .canonicalize()
        .map_err(|e| CoreError::Path(format!("failed to resolve path '{relative_path}': {e}")))?;

    if !canonical_candidate.starts_with(&canonical_root) {
        return Err(CoreError::Path(format!(
            "path escapes indexed root: {relative_path}"
        )));
    }

    Ok(candidate)
}

fn normalize_path(path: &Path) -> String {
    path.components()
        .map(|c| c.as_os_str().to_string_lossy().to_string())
        .collect::<Vec<_>>()
        .join("/")
}

pub fn entries_by_path(entries: &[FileEntry]) -> HashMap<String, &FileEntry> {
    entries
        .iter()
        .map(|e| (e.relative_path.clone(), e))
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;
    use tempfile::tempdir;

    #[test]
    fn walks_nested_files_and_skips_hidden() {
        let dir = tempdir().unwrap();
        fs::write(dir.path().join("a.txt"), b"a").unwrap();
        fs::create_dir(dir.path().join("sub")).unwrap();
        fs::write(dir.path().join("sub").join("b.txt"), b"b").unwrap();
        fs::write(dir.path().join(".hidden"), b"h").unwrap();

        let entries = walk_directory(dir.path()).unwrap();
        let paths: Vec<_> = entries.iter().map(|e| e.relative_path.as_str()).collect();

        assert!(paths.contains(&"a.txt"));
        assert!(paths.contains(&"sub/b.txt"));
        assert!(!paths.contains(&".hidden"));
    }

    #[test]
    fn rejects_missing_root() {
        let result = walk_directory(Path::new("/this/path/does/not/exist/syncrag"));
        assert!(result.is_err());
    }

    #[test]
    fn resolve_relative_blocks_path_escape() {
        let dir = tempdir().unwrap();
        fs::write(dir.path().join("a.txt"), b"a").unwrap();
        let result = resolve_relative(dir.path(), "../../etc/passwd");
        assert!(result.is_err());
    }

    #[test]
    fn read_file_bytes_roundtrip() {
        let dir = tempdir().unwrap();
        fs::write(dir.path().join("a.txt"), b"hello").unwrap();
        let bytes = read_file_bytes(dir.path(), "a.txt").unwrap();
        assert_eq!(bytes, b"hello");
    }
}
