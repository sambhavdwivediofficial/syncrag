use std::path::Path;

use hannoy::distances::Cosine;
use hannoy::{Database as HannoyDatabase, Reader, Writer};
use heed::{CommitOrAbort, Env, EnvOpenOptions, WithoutTls};
use rand::rngs::StdRng;
use rand::SeedableRng;

use crate::errors::{CoreError, CoreResult};

const DEFAULT_MAP_SIZE: usize = 10 * 1024 * 1024 * 1024;
const DEFAULT_EF_CONSTRUCTION: usize = 100;
const DEFAULT_EF_SEARCH: usize = 64;

pub struct HnswIndex {
    env: Env<WithoutTls>,
    dimension: usize,
}

impl HnswIndex {
    pub fn open(path: &Path, dimension: usize) -> CoreResult<Self> {
        std::fs::create_dir_all(path)?;

        let mut env_builder = EnvOpenOptions::new().read_txn_without_tls();
        env_builder.map_size(DEFAULT_MAP_SIZE).max_dbs(1);
        let env: Env<WithoutTls> = unsafe {
            env_builder
                .open(path)
                .map_err(|e| CoreError::CorruptIndex(format!("failed to open hnsw env: {e}")))?
        };

        let wtxn = env
            .write_txn()
            .map_err(|e| CoreError::CorruptIndex(format!("failed to open write txn: {e}")))?;

        env.create_databases_and_commit(
            wtxn,
            |opener, wtxn| -> Result<CommitOrAbort<(), heed::Error>, heed::Error> {
                let _db: HannoyDatabase<'_, Cosine> = opener.create_database(wtxn, None)?;
                Ok(CommitOrAbort::Commit(()))
            },
        )
        .map_err(|e: heed::Error| CoreError::CorruptIndex(format!("failed to create hnsw db: {e}")))?;

        Ok(Self { env, dimension })
    }

    pub fn upsert(&self, item_id: u32, vector: &[f32]) -> CoreResult<()> {
        if vector.len() != self.dimension {
            return Err(CoreError::InvalidArgument(format!(
                "vector dimension mismatch: expected {}, got {}",
                self.dimension,
                vector.len()
            )));
        }

        let dimension = self.dimension;

        let wtxn = self
            .env
            .write_txn()
            .map_err(|e| CoreError::CorruptIndex(format!("failed to open write txn: {e}")))?;

        let result = self.env.create_databases_and_commit(
            wtxn,
            move |opener, wtxn| -> Result<CommitOrAbort<(), CoreError>, CoreError> {
                let database: HannoyDatabase<'_, Cosine> = opener
                    .create_database(wtxn, None)
                    .map_err(|e| CoreError::CorruptIndex(format!("failed to open hnsw db: {e}")))?;

                let writer: Writer<Cosine> = Writer::new(database, 0, dimension);

                writer
                    .del_item(wtxn, item_id)
                    .map_err(|e| CoreError::CorruptIndex(format!("failed to clear stale item: {e}")))?;

                writer
                    .add_item(wtxn, item_id, vector)
                    .map_err(|e| CoreError::CorruptIndex(format!("failed to add item: {e}")))?;

                let mut rng = StdRng::seed_from_u64(item_id as u64);
                writer
                    .builder(&mut rng)
                    .ef_construction(DEFAULT_EF_CONSTRUCTION)
                    .build::<16, 32>(wtxn)
                    .map_err(|e| CoreError::CorruptIndex(format!("failed to build hnsw graph: {e}")))?;

                Ok(CommitOrAbort::Commit(()))
            },
        );

        match result {
            Ok(CommitOrAbort::Commit(())) => Ok(()),
            Ok(CommitOrAbort::Abort(err)) => Err(err),
            Err(err) => Err(err),
        }
    }

    pub fn delete(&self, item_id: u32) -> CoreResult<bool> {
        let dimension = self.dimension;
        let mut existed_out: Option<bool> = None;

        let wtxn = self
            .env
            .write_txn()
            .map_err(|e| CoreError::CorruptIndex(format!("failed to open write txn: {e}")))?;

        let existed_slot = &mut existed_out;

        let result = self.env.create_databases_and_commit(
            wtxn,
            move |opener, wtxn| -> Result<CommitOrAbort<(), CoreError>, CoreError> {
                let database: HannoyDatabase<'_, Cosine> = opener
                    .create_database(wtxn, None)
                    .map_err(|e| CoreError::CorruptIndex(format!("failed to open hnsw db: {e}")))?;

                let writer: Writer<Cosine> = Writer::new(database, 0, dimension);

                let existed = writer
                    .del_item(wtxn, item_id)
                    .map_err(|e| CoreError::CorruptIndex(format!("failed to delete item: {e}")))?;

                *existed_slot = Some(existed);

                Ok(CommitOrAbort::Commit(()))
            },
        );

        match result {
            Ok(CommitOrAbort::Commit(())) => Ok(existed_out.unwrap_or(false)),
            Ok(CommitOrAbort::Abort(err)) => Err(err),
            Err(err) => Err(err),
        }
    }

    pub fn search(&self, query_vector: &[f32], top_k: usize) -> CoreResult<Vec<(u32, f32)>> {
        if query_vector.len() != self.dimension {
            return Err(CoreError::InvalidArgument(format!(
                "query vector dimension mismatch: expected {}, got {}",
                self.dimension,
                query_vector.len()
            )));
        }

        let mut results_out: Vec<(u32, f32)> = Vec::new();

        let rtxn = self
            .env
            .read_txn()
            .map_err(|e| CoreError::CorruptIndex(format!("failed to open read txn: {e}")))?;

        let results_slot = &mut results_out;

        let result = self.env.open_databases_and_commit(
            rtxn,
            move |opener, rtxn| -> Result<CommitOrAbort<(), CoreError>, CoreError> {
                let database: HannoyDatabase<'_, Cosine> = match opener
                    .open_database(rtxn, None)
                    .map_err(|e| CoreError::CorruptIndex(format!("failed to open hnsw db: {e}")))?
                {
                    Some(database) => database,
                    None => return Ok(CommitOrAbort::Commit(())),
                };

                let reader: Reader<Cosine> = Reader::open(rtxn, 0, database).map_err(|e| {
                    CoreError::CorruptIndex(format!("failed to open hnsw reader: {e}"))
                })?;

                let searched = reader
                    .nns(top_k)
                    .ef_search(DEFAULT_EF_SEARCH.max(top_k))
                    .by_vector(rtxn, query_vector)
                    .map_err(|e| CoreError::CorruptIndex(format!("hnsw search failed: {e}")))?;

                *results_slot = searched
                    .into_nns()
                    .into_iter()
                    .map(|(item_id, distance)| (item_id, 1.0 - distance))
                    .collect();

                Ok(CommitOrAbort::Commit(()))
            },
        );

        match result {
            Ok(CommitOrAbort::Commit(())) => Ok(results_out),
            Ok(CommitOrAbort::Abort(err)) => Err(err),
            Err(err) => Err(err),
        }
    }
}
