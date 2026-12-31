use crate::chunker::Chunk;
use crate::diff::IndexedFileRecord;
use crate::errors::CoreResult;
use rusqlite::{params, Connection, OptionalExtension};
use std::time::{SystemTime, UNIX_EPOCH};

fn now_unix() -> i64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs() as i64)
        .unwrap_or(0)
}

pub struct FileSyncPlan {
    pub relative_path: String,
    pub size: u64,
    pub modified_unix_ns: u128,
    pub file_content_hash: String,
    pub chunks: Vec<Chunk>,
}

pub fn apply_file_sync(conn: &mut Connection, plan: &FileSyncPlan) -> CoreResult<()> {
    let tx = conn.transaction()?;
    let synced_at = now_unix();

    tx.execute(
        "DELETE FROM file_chunks WHERE relative_path = ?1",
        params![plan.relative_path],
    )?;

    tx.execute(
        "INSERT INTO files (relative_path, size, modified_unix_ns, content_hash, last_synced_at)
         VALUES (?1, ?2, ?3, ?4, ?5)
         ON CONFLICT(relative_path) DO UPDATE SET
            size = excluded.size,
            modified_unix_ns = excluded.modified_unix_ns,
            content_hash = excluded.content_hash,
            last_synced_at = excluded.last_synced_at",
        params![
            plan.relative_path,
            plan.size as i64,
            plan.modified_unix_ns.to_string(),
            plan.file_content_hash,
            synced_at,
        ],
    )?;

    for (order, chunk) in plan.chunks.iter().enumerate() {
        tx.execute(
            "INSERT INTO chunks (content_hash, size, embedding, embedding_model, created_at)
             VALUES (?1, ?2, NULL, NULL, ?3)
             ON CONFLICT(content_hash) DO NOTHING",
            params![chunk.content_hash, chunk.length as i64, synced_at],
        )?;

        tx.execute(
            "INSERT INTO file_chunks (relative_path, chunk_order, content_hash, offset, length)
             VALUES (?1, ?2, ?3, ?4, ?5)",
            params![
                plan.relative_path,
                order as i64,
                chunk.content_hash,
                chunk.offset as i64,
                chunk.length as i64,
            ],
        )?;
    }

    tx.commit()?;
    Ok(())
}

pub fn remove_file(conn: &mut Connection, relative_path: &str) -> CoreResult<()> {
    let tx = conn.transaction()?;
    tx.execute(
        "DELETE FROM file_chunks WHERE relative_path = ?1",
        params![relative_path],
    )?;
    tx.execute(
        "DELETE FROM files WHERE relative_path = ?1",
        params![relative_path],
    )?;
    tx.commit()?;
    Ok(())
}

pub fn prune_orphan_chunks(conn: &mut Connection) -> CoreResult<usize> {
    let tx = conn.transaction()?;
    let removed = tx.execute(
        "DELETE FROM chunks
         WHERE content_hash NOT IN (SELECT DISTINCT content_hash FROM file_chunks)",
        [],
    )?;
    tx.commit()?;
    Ok(removed)
}

pub fn get_indexed_file(conn: &Connection, relative_path: &str) -> CoreResult<Option<IndexedFileRecord>> {
    let result = conn
        .query_row(
            "SELECT relative_path, size, modified_unix_ns, content_hash FROM files WHERE relative_path = ?1",
            params![relative_path],
            |row| {
                let modified_str: String = row.get(2)?;
                Ok(IndexedFileRecord {
                    relative_path: row.get(0)?,
                    size: row.get::<_, i64>(1)? as u64,
                    modified_unix_ns: modified_str.parse().unwrap_or(0),
                    content_hash: row.get(3)?,
                })
            },
        )
        .optional()?;
    Ok(result)
}

pub fn list_indexed_files(conn: &Connection) -> CoreResult<Vec<IndexedFileRecord>> {
    let mut stmt = conn.prepare(
        "SELECT relative_path, size, modified_unix_ns, content_hash FROM files",
    )?;
    let rows = stmt.query_map([], |row| {
        let modified_str: String = row.get(2)?;
        Ok(IndexedFileRecord {
            relative_path: row.get(0)?,
            size: row.get::<_, i64>(1)? as u64,
            modified_unix_ns: modified_str.parse().unwrap_or(0),
            content_hash: row.get(3)?,
        })
    })?;

    let mut out = Vec::new();
    for row in rows {
        out.push(row?);
    }
    Ok(out)
}

pub fn set_chunk_embedding(
    conn: &Connection,
    content_hash: &str,
    embedding: &[u8],
    embedding_model: &str,
) -> CoreResult<()> {
    conn.execute(
        "UPDATE chunks SET embedding = ?1, embedding_model = ?2 WHERE content_hash = ?3",
        params![embedding, embedding_model, content_hash],
    )?;
    Ok(())
}

pub fn get_chunks_without_embedding(
    conn: &Connection,
    embedding_model: &str,
) -> CoreResult<Vec<String>> {
    let mut stmt = conn.prepare(
        "SELECT content_hash FROM chunks
         WHERE embedding IS NULL OR embedding_model IS NULL OR embedding_model != ?1",
    )?;
    let rows = stmt.query_map(params![embedding_model], |row| row.get::<_, String>(0))?;
    let mut out = Vec::new();
    for row in rows {
        out.push(row?);
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::store::schema::initialize;

    fn open_test_db() -> Connection {
        let conn = Connection::open_in_memory().unwrap();
        initialize(&conn).unwrap();
        conn
    }

    fn sample_plan(path: &str) -> FileSyncPlan {
        FileSyncPlan {
            relative_path: path.to_string(),
            size: 100,
            modified_unix_ns: 12345,
            file_content_hash: "filehash".to_string(),
            chunks: vec![Chunk {
                offset: 0,
                length: 100,
                content_hash: "chunkhash1".to_string(),
            }],
        }
    }

    #[test]
    fn apply_sync_then_read_back() {
        let mut conn = open_test_db();
        let plan = sample_plan("a.txt");
        apply_file_sync(&mut conn, &plan).unwrap();

        let record = get_indexed_file(&conn, "a.txt").unwrap().unwrap();
        assert_eq!(record.size, 100);
        assert_eq!(record.content_hash, "filehash");
    }

    #[test]
    fn resync_replaces_file_chunks() {
        let mut conn = open_test_db();
        let mut plan = sample_plan("a.txt");
        apply_file_sync(&mut conn, &plan).unwrap();

        plan.chunks = vec![Chunk {
            offset: 0,
            length: 50,
            content_hash: "chunkhash2".to_string(),
        }];
        plan.file_content_hash = "filehash2".to_string();
        apply_file_sync(&mut conn, &plan).unwrap();

        let record = get_indexed_file(&conn, "a.txt").unwrap().unwrap();
        assert_eq!(record.content_hash, "filehash2");

        let mut stmt = conn
            .prepare("SELECT COUNT(*) FROM file_chunks WHERE relative_path = 'a.txt'")
            .unwrap();
        let count: i64 = stmt.query_row([], |r| r.get(0)).unwrap();
        assert_eq!(count, 1);
    }

    #[test]
    fn remove_file_deletes_records() {
        let mut conn = open_test_db();
        let plan = sample_plan("a.txt");
        apply_file_sync(&mut conn, &plan).unwrap();
        remove_file(&mut conn, "a.txt").unwrap();

        let record = get_indexed_file(&conn, "a.txt").unwrap();
        assert!(record.is_none());
    }

    #[test]
    fn prune_orphan_chunks_removes_unreferenced() {
        let mut conn = open_test_db();
        let plan = sample_plan("a.txt");
        apply_file_sync(&mut conn, &plan).unwrap();
        remove_file(&mut conn, "a.txt").unwrap();

        let pruned = prune_orphan_chunks(&mut conn).unwrap();
        assert_eq!(pruned, 1);
    }

    #[test]
    fn shared_chunk_across_files_is_not_duplicated() {
        let mut conn = open_test_db();
        let plan_a = sample_plan("a.txt");
        let plan_b = sample_plan("b.txt");
        apply_file_sync(&mut conn, &plan_a).unwrap();
        apply_file_sync(&mut conn, &plan_b).unwrap();

        let mut stmt = conn
            .prepare("SELECT COUNT(*) FROM chunks WHERE content_hash = 'chunkhash1'")
            .unwrap();
        let count: i64 = stmt.query_row([], |r| r.get(0)).unwrap();
        assert_eq!(count, 1);
    }
}
