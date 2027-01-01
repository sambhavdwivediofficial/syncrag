use std::path::Path;

use heed::EnvOpenOptions;
use hannoy::distances::Cosine;
use hannoy::{Database as HannoyDatabase, Reader, Writer};
use rand::rngs::StdRng;
use rand::SeedableRng;

use crate::errors::{CoreError, CoreResult};

const DEFAULT_MAP_SIZE: usize = 10 * 1024 * 1024 * 1024;
const DEFAULT_EF_CONSTRUCTION: usize = 100;
const DEFAULT_EF_SEARCH: usize = 64;

pub struct HnswIndex {
    env: heed::Env,
    database: HannoyDatabase<Cosine>,
    dimension: usize,
}

impl HnswIndex {
    pub fn open(path: &Path, dimension: usize) -> CoreResult<Self> {
        std::fs::create_dir_all(path)?;

        let env = unsafe {
            EnvOpenOptions::new()
                .map_size(DEFAULT_MAP_SIZE)
                .max_dbs(1)
                .open(path)
                .map_err(|e| CoreError::CorruptIndex(format!("failed to open hnsw env: {e}")))?
        };

        let mut wtxn = env
            .write_txn()
            .map_err(|e| CoreError::CorruptIndex(format!("failed to open write txn: {e}")))?;
        let database: HannoyDatabase<Cosine> = env
            .create_database(&mut wtxn, None)
            .map_err(|e| CoreError::CorruptIndex(format!("failed to create hnsw db: {e}")))?;
        wtxn.commit()
            .map_err(|e| CoreError::CorruptIndex(format!("failed to commit hnsw db: {e}")))?;

        Ok(Self {
            env,
            database,
            dimension,
        })
    }

    pub fn upsert(&self, item_id: u32, vector: &[f32]) -> CoreResult<()> {
        if vector.len() != self.dimension {
            return Err(CoreError::InvalidArgument(format!(
                "vector dimension mismatch: expected {}, got {}",
                self.dimension,
                vector.len()
            )));
        }

        let writer: Writer<Cosine> = Writer::new(self.database, 0, self.dimension);

        let mut wtxn = self
            .env
            .write_txn()
            .map_err(|e| CoreError::CorruptIndex(format!("failed to open write txn: {e}")))?;

        writer
            .del_item(&mut wtxn, item_id)
            .map_err(|e| CoreError::CorruptIndex(format!("failed to clear stale item: {e}")))?;

        writer
            .add_item(&mut wtxn, item_id, vector)
            .map_err(|e| CoreError::CorruptIndex(format!("failed to add item: {e}")))?;

        let mut rng = StdRng::seed_from_u64(item_id as u64);
        writer
            .builder(&mut rng)
            .ef_construction(DEFAULT_EF_CONSTRUCTION)
            .build::<16, 32>(&mut wtxn)
            .map_err(|e| CoreError::CorruptIndex(format!("failed to build hnsw graph: {e}")))?;

        wtxn.commit()
            .map_err(|e| CoreError::CorruptIndex(format!("failed to commit upsert: {e}")))?;

        Ok(())
    }

    pub fn delete(&self, item_id: u32) -> CoreResult<bool> {
        let writer: Writer<Cosine> = Writer::new(self.database, 0, self.dimension);

        let mut wtxn = self
            .env
            .write_txn()
            .map_err(|e| CoreError::CorruptIndex(format!("failed to open write txn: {e}")))?;

        let existed = writer
            .del_item(&mut wtxn, item_id)
            .map_err(|e| CoreError::CorruptIndex(format!("failed to delete item: {e}")))?;

        wtxn.commit()
            .map_err(|e| CoreError::CorruptIndex(format!("failed to commit delete: {e}")))?;

        Ok(existed)
    }

    pub fn search(&self, query_vector: &[f32], top_k: usize) -> CoreResult<Vec<(u32, f32)>> {
        if query_vector.len() != self.dimension {
            return Err(CoreError::InvalidArgument(format!(
                "query vector dimension mismatch: expected {}, got {}",
                self.dimension,
                query_vector.len()
            )));
        }

        let rtxn = self
            .env
            .read_txn()
            .map_err(|e| CoreError::CorruptIndex(format!("failed to open read txn: {e}")))?;

        let reader: Reader<Cosine> = Reader::open(&rtxn, 0, self.database)
            .map_err(|e| CoreError::CorruptIndex(format!("failed to open hnsw reader: {e}")))?;

        let results = reader
            .nns(top_k)
            .ef_search(DEFAULT_EF_SEARCH.max(top_k))
            .by_vector(&rtxn, query_vector)
            .map_err(|e| CoreError::CorruptIndex(format!("hnsw search failed: {e}")))?;

        Ok(results
            .into_iter()
            .map(|(item_id, distance)| (item_id, 1.0 - distance))
            .collect())
    }
}
