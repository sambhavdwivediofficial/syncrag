from enum import Enum

class FileChangeKind(Enum):
    Added: "FileChangeKind"
    Modified: "FileChangeKind"
    Deleted: "FileChangeKind"
    Unchanged: "FileChangeKind"

class FileChange:
    relative_path: str
    kind: FileChangeKind

class Chunk:
    offset: int
    length: int
    content_hash: str

class SyncPlanEntry:
    relative_path: str
    kind: FileChangeKind
    chunks: list[Chunk]

def scan_changes(root: str) -> list[FileChange]: ...
def chunk_file(
    root: str,
    relative_path: str,
    min_size: int | None = None,
    avg_size: int | None = None,
    max_size: int | None = None,
) -> list[Chunk]: ...
def chunk_bytes(
    data: bytes,
    min_size: int | None = None,
    avg_size: int | None = None,
    max_size: int | None = None,
) -> list[Chunk]: ...
def apply_sync(
    root: str,
    relative_path: str,
    size: int,
    modified_unix_ns: int,
    file_content_hash: str,
    chunks: list[tuple[int, int, str]],
) -> None: ...
def remove_from_index(root: str, relative_path: str) -> None: ...
def prune_orphans(root: str) -> int: ...
def chunks_needing_embedding(root: str, embedding_model: str) -> list[str]: ...
def store_chunk_embedding(
    root: str,
    content_hash: str,
    embedding: bytes,
    embedding_model: str,
) -> None: ...
def diff_chunk_hashes(
    previous: list[str],
    current: list[str],
) -> list[tuple[str, str]]: ...
def hash_hex(data: bytes) -> str: ...
