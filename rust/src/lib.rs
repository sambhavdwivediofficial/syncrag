pub mod chunker;
pub mod diff;
pub mod errors;
pub mod hasher;
pub mod store;
pub mod walker;

use chunker::{chunk_content, Chunk, ChunkerConfig};
use diff::{diff_chunks, diff_files, ChunkDiffEntry, FileChangeKind, IndexedFileRecord};
use errors::CoreError;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use pyo3::PyErr;
use std::path::PathBuf;
use store::atomic;
use store::IndexStore;
use walker::{read_file_bytes, walk_directory, FileEntry};

#[pyclass(name = "FileChangeKind", eq, eq_int)]
#[derive(Clone, Copy, PartialEq, Eq)]
pub enum PyFileChangeKind {
    Added,
    Modified,
    Deleted,
    Unchanged,
}

impl From<FileChangeKind> for PyFileChangeKind {
    fn from(kind: FileChangeKind) -> Self {
        match kind {
            FileChangeKind::Added => PyFileChangeKind::Added,
            FileChangeKind::Modified => PyFileChangeKind::Modified,
            FileChangeKind::Deleted => PyFileChangeKind::Deleted,
            FileChangeKind::Unchanged => PyFileChangeKind::Unchanged,
        }
    }
}

#[pyclass(name = "FileChange")]
pub struct PyFileChange {
    #[pyo3(get)]
    pub relative_path: String,
    #[pyo3(get)]
    pub kind: PyFileChangeKind,
}

#[pyclass(name = "Chunk")]
#[derive(Clone)]
pub struct PyChunk {
    #[pyo3(get)]
    pub offset: u64,
    #[pyo3(get)]
    pub length: u32,
    #[pyo3(get)]
    pub content_hash: String,
}

impl From<Chunk> for PyChunk {
    fn from(c: Chunk) -> Self {
        PyChunk {
            offset: c.offset,
            length: c.length,
            content_hash: c.content_hash,
        }
    }
}

#[pyclass(name = "SyncPlanEntry")]
pub struct PySyncPlanEntry {
    #[pyo3(get)]
    pub relative_path: String,
    #[pyo3(get)]
    pub kind: PyFileChangeKind,
    #[pyo3(get)]
    pub chunks: Vec<PyChunk>,
}

fn open_store(root: &std::path::Path) -> PyResult<IndexStore> {
    let db_path = root.join(".syncrag").join("index.db");
    IndexStore::open(&db_path).map_err(|e: CoreError| PyErr::from(e))
}

#[pyfunction]
fn scan_changes(root: String) -> PyResult<Vec<PyFileChange>> {
    let root_path = PathBuf::from(&root);
    let current_entries: Vec<FileEntry> =
        walk_directory(&root_path).map_err(|e: CoreError| PyErr::from(e))?;

    let store = open_store(&root_path)?;
    let indexed_records: Vec<IndexedFileRecord> =
        atomic::list_indexed_files(&store.conn).map_err(|e: CoreError| PyErr::from(e))?;

    let changes = diff_files(&current_entries, &indexed_records);

    Ok(changes
        .into_iter()
        .filter(|c| c.kind != FileChangeKind::Unchanged)
        .map(|c| PyFileChange {
            relative_path: c.relative_path,
            kind: c.kind.into(),
        })
        .collect())
}

#[pyfunction]
#[pyo3(signature = (root, relative_path, min_size=None, avg_size=None, max_size=None))]
fn chunk_file(
    root: String,
    relative_path: String,
    min_size: Option<u32>,
    avg_size: Option<u32>,
    max_size: Option<u32>,
) -> PyResult<Vec<PyChunk>> {
    let root_path = PathBuf::from(&root);
    let data = read_file_bytes(&root_path, &relative_path).map_err(|e: CoreError| PyErr::from(e))?;

    let config = ChunkerConfig {
        min_size: min_size.unwrap_or(chunker::DEFAULT_MIN_CHUNK_SIZE),
        avg_size: avg_size.unwrap_or(chunker::DEFAULT_AVG_CHUNK_SIZE),
        max_size: max_size.unwrap_or(chunker::DEFAULT_MAX_CHUNK_SIZE),
    };

    let chunks = chunk_content(&data, config);
    Ok(chunks.into_iter().map(PyChunk::from).collect())
}

#[pyfunction]
#[pyo3(signature = (data, min_size=None, avg_size=None, max_size=None))]
fn chunk_bytes(
    data: &Bound<'_, PyBytes>,
    min_size: Option<u32>,
    avg_size: Option<u32>,
    max_size: Option<u32>,
) -> PyResult<Vec<PyChunk>> {
    let config = ChunkerConfig {
        min_size: min_size.unwrap_or(chunker::DEFAULT_MIN_CHUNK_SIZE),
        avg_size: avg_size.unwrap_or(chunker::DEFAULT_AVG_CHUNK_SIZE),
        max_size: max_size.unwrap_or(chunker::DEFAULT_MAX_CHUNK_SIZE),
    };

    let chunks = chunk_content(data.as_bytes(), config);
    Ok(chunks.into_iter().map(PyChunk::from).collect())
}

#[pyfunction]
fn apply_sync(
    root: String,
    relative_path: String,
    size: u64,
    modified_unix_ns: u128,
    file_content_hash: String,
    chunks: Vec<(u64, u32, String)>,
) -> PyResult<()> {
    let root_path = PathBuf::from(&root);
    let mut store = open_store(&root_path)?;

    let chunk_structs: Vec<Chunk> = chunks
        .into_iter()
        .map(|(offset, length, content_hash)| Chunk {
            offset,
            length,
            content_hash,
        })
        .collect();

    let plan = atomic::FileSyncPlan {
        relative_path,
        size,
        modified_unix_ns,
        file_content_hash,
        chunks: chunk_structs,
    };

    atomic::apply_file_sync(&mut store.conn, &plan).map_err(|e: CoreError| PyErr::from(e))
}

#[pyfunction]
fn remove_from_index(root: String, relative_path: String) -> PyResult<()> {
    let root_path = PathBuf::from(&root);
    let mut store = open_store(&root_path)?;
    atomic::remove_file(&mut store.conn, &relative_path).map_err(|e: CoreError| PyErr::from(e))
}

#[pyfunction]
fn prune_orphans(root: String) -> PyResult<usize> {
    let root_path = PathBuf::from(&root);
    let mut store = open_store(&root_path)?;
    atomic::prune_orphan_chunks(&mut store.conn).map_err(|e: CoreError| PyErr::from(e))
}

#[pyfunction]
fn chunks_needing_embedding(root: String, embedding_model: String) -> PyResult<Vec<String>> {
    let root_path = PathBuf::from(&root);
    let store = open_store(&root_path)?;
    atomic::get_chunks_without_embedding(&store.conn, &embedding_model)
        .map_err(|e: CoreError| PyErr::from(e))
}

#[pyfunction]
fn store_chunk_embedding(
    root: String,
    content_hash: String,
    embedding: &Bound<'_, PyBytes>,
    embedding_model: String,
) -> PyResult<()> {
    let root_path = PathBuf::from(&root);
    let store = open_store(&root_path)?;
    atomic::set_chunk_embedding(&store.conn, &content_hash, embedding.as_bytes(), &embedding_model)
        .map_err(|e: CoreError| PyErr::from(e))
}

#[pyfunction]
fn diff_chunk_hashes(previous: Vec<String>, current: Vec<String>) -> Vec<(String, String)> {
    diff_chunks(&previous, &current)
        .into_iter()
        .map(|entry: ChunkDiffEntry| {
            let kind = match entry.kind {
                diff::ChunkDiffKind::Keep => "keep",
                diff::ChunkDiffKind::Add => "add",
                diff::ChunkDiffKind::Remove => "remove",
            };
            (entry.content_hash, kind.to_string())
        })
        .collect()
}

#[pyfunction]
fn hash_hex(data: &Bound<'_, PyBytes>) -> String {
    hasher::hash_hex(data.as_bytes())
}

#[pymodule]
fn _core(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<PyFileChangeKind>()?;
    m.add_class::<PyFileChange>()?;
    m.add_class::<PyChunk>()?;
    m.add_class::<PySyncPlanEntry>()?;

    m.add_function(wrap_pyfunction!(scan_changes, m)?)?;
    m.add_function(wrap_pyfunction!(chunk_file, m)?)?;
    m.add_function(wrap_pyfunction!(chunk_bytes, m)?)?;
    m.add_function(wrap_pyfunction!(apply_sync, m)?)?;
    m.add_function(wrap_pyfunction!(remove_from_index, m)?)?;
    m.add_function(wrap_pyfunction!(prune_orphans, m)?)?;
    m.add_function(wrap_pyfunction!(chunks_needing_embedding, m)?)?;
    m.add_function(wrap_pyfunction!(store_chunk_embedding, m)?)?;
    m.add_function(wrap_pyfunction!(diff_chunk_hashes, m)?)?;
    m.add_function(wrap_pyfunction!(hash_hex, m)?)?;

    m.add("CoreError", m.py().get_type::<PyValueError>())?;

    Ok(())
}
