pub mod atomic;
pub mod schema;

use crate::errors::CoreResult;
use rusqlite::Connection;
use std::path::Path;

pub struct IndexStore {
    pub conn: Connection,
}

impl IndexStore {
    pub fn open(db_path: &Path) -> CoreResult<Self> {
        if let Some(parent) = db_path.parent() {
            std::fs::create_dir_all(parent)?;
        }
        let conn = Connection::open(db_path)?;
        schema::initialize(&conn)?;
        Ok(Self { conn })
    }

    pub fn open_in_memory() -> CoreResult<Self> {
        let conn = Connection::open_in_memory()?;
        schema::initialize(&conn)?;
        Ok(Self { conn })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    #[test]
    fn open_creates_db_file_and_schema() {
        let dir = tempdir().unwrap();
        let db_path = dir.path().join(".syncrag").join("index.db");
        let store = IndexStore::open(&db_path).unwrap();
        assert!(db_path.exists());
        let version = schema::schema_version(&store.conn).unwrap();
        assert_eq!(version, Some(schema::SCHEMA_VERSION));
    }

    #[test]
    fn reopening_existing_db_preserves_data() {
        let dir = tempdir().unwrap();
        let db_path = dir.path().join(".syncrag").join("index.db");

        {
            let mut store = IndexStore::open(&db_path).unwrap();
            let plan = atomic::FileSyncPlan {
                relative_path: "a.txt".to_string(),
                size: 10,
                modified_unix_ns: 1,
                file_content_hash: "h".to_string(),
                chunks: vec![],
            };
            atomic::apply_file_sync(&mut store.conn, &plan).unwrap();
        }

        let store = IndexStore::open(&db_path).unwrap();
        let record = atomic::get_indexed_file(&store.conn, "a.txt").unwrap();
        assert!(record.is_some());
    }
}
