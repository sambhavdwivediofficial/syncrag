use crate::errors::CoreResult;
use rusqlite::Connection;

pub const SCHEMA_VERSION: i32 = 1;

pub fn initialize(conn: &Connection) -> CoreResult<()> {
    conn.execute_batch(
        "
        PRAGMA journal_mode = WAL;
        PRAGMA synchronous = NORMAL;
        PRAGMA foreign_keys = ON;

        CREATE TABLE IF NOT EXISTS meta (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS files (
            relative_path     TEXT PRIMARY KEY,
            size              INTEGER NOT NULL,
            modified_unix_ns  INTEGER NOT NULL,
            content_hash      TEXT NOT NULL,
            last_synced_at    INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS chunks (
            content_hash   TEXT PRIMARY KEY,
            size           INTEGER NOT NULL,
            embedding      BLOB,
            embedding_model TEXT,
            created_at     INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS file_chunks (
            relative_path  TEXT NOT NULL,
            chunk_order    INTEGER NOT NULL,
            content_hash   TEXT NOT NULL,
            offset         INTEGER NOT NULL,
            length         INTEGER NOT NULL,
            PRIMARY KEY (relative_path, chunk_order),
            FOREIGN KEY (relative_path) REFERENCES files(relative_path) ON DELETE CASCADE,
            FOREIGN KEY (content_hash) REFERENCES chunks(content_hash) ON DELETE RESTRICT
        );

        CREATE INDEX IF NOT EXISTS idx_file_chunks_hash ON file_chunks(content_hash);
        ",
    )?;

    let existing: Option<String> = conn
        .query_row(
            "SELECT value FROM meta WHERE key = 'schema_version'",
            [],
            |row| row.get(0),
        )
        .ok();

    if existing.is_none() {
        conn.execute(
            "INSERT INTO meta (key, value) VALUES ('schema_version', ?1)",
            [SCHEMA_VERSION.to_string()],
        )?;
    }

    Ok(())
}

pub fn schema_version(conn: &Connection) -> CoreResult<Option<i32>> {
    let value: Option<String> = conn
        .query_row(
            "SELECT value FROM meta WHERE key = 'schema_version'",
            [],
            |row| row.get(0),
        )
        .ok();
    Ok(value.and_then(|v| v.parse().ok()))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn initialize_creates_tables_and_version() {
        let conn = Connection::open_in_memory().unwrap();
        initialize(&conn).unwrap();
        let version = schema_version(&conn).unwrap();
        assert_eq!(version, Some(SCHEMA_VERSION));
    }

    #[test]
    fn initialize_is_idempotent() {
        let conn = Connection::open_in_memory().unwrap();
        initialize(&conn).unwrap();
        initialize(&conn).unwrap();
        let version = schema_version(&conn).unwrap();
        assert_eq!(version, Some(SCHEMA_VERSION));
    }
}
