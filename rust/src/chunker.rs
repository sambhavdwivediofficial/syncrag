use crate::hasher::{hash_bytes, ContentHash};
use fastcdc::v2020::FastCDC;
use serde::{Deserialize, Serialize};

pub const DEFAULT_MIN_CHUNK_SIZE: u32 = 2048;
pub const DEFAULT_AVG_CHUNK_SIZE: u32 = 8192;
pub const DEFAULT_MAX_CHUNK_SIZE: u32 = 32768;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Chunk {
    pub offset: u64,
    pub length: u32,
    pub content_hash: String,
}

#[derive(Debug, Clone, Copy)]
pub struct ChunkerConfig {
    pub min_size: u32,
    pub avg_size: u32,
    pub max_size: u32,
}

impl Default for ChunkerConfig {
    fn default() -> Self {
        Self {
            min_size: DEFAULT_MIN_CHUNK_SIZE,
            avg_size: DEFAULT_AVG_CHUNK_SIZE,
            max_size: DEFAULT_MAX_CHUNK_SIZE,
        }
    }
}

pub fn chunk_content(data: &[u8], config: ChunkerConfig) -> Vec<Chunk> {
    if data.is_empty() {
        return Vec::new();
    }

    if data.len() < config.min_size as usize {
        let full_hash: ContentHash = hash_bytes(data);
        return vec![Chunk {
            offset: 0,
            length: data.len() as u32,
            content_hash: crate::hasher::hash_to_hex(&full_hash),
        }];
    }

    let chunker = FastCDC::new(
        data,
        config.min_size as usize,
        config.avg_size as usize,
        config.max_size as usize,
    );
    chunker
        .map(|entry| {
            let slice = &data[entry.offset..entry.offset + entry.length];
            let content_hash = crate::hasher::hash_hex(slice);
            Chunk {
                offset: entry.offset as u64,
                length: entry.length as u32,
                content_hash,
            }
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample_data(size: usize) -> Vec<u8> {
        (0..size).map(|i| (i % 251) as u8).collect()
    }

    #[test]
    fn empty_input_produces_no_chunks() {
        let chunks = chunk_content(&[], ChunkerConfig::default());
        assert!(chunks.is_empty());
    }

    #[test]
    fn small_input_produces_single_chunk() {
        let data = b"a short string shorter than min size";
        let chunks = chunk_content(data, ChunkerConfig::default());
        assert_eq!(chunks.len(), 1);
        assert_eq!(chunks[0].length as usize, data.len());
    }

    #[test]
    fn chunking_is_deterministic() {
        let data = sample_data(200_000);
        let first = chunk_content(&data, ChunkerConfig::default());
        let second = chunk_content(&data, ChunkerConfig::default());
        assert_eq!(first.len(), second.len());
        for (a, b) in first.iter().zip(second.iter()) {
            assert_eq!(a.content_hash, b.content_hash);
            assert_eq!(a.offset, b.offset);
            assert_eq!(a.length, b.length);
        }
    }

    #[test]
    fn edit_leaves_chunks_before_it_untouched_and_some_after_it_unaffected() {
        let mut data = sample_data(4_000_000);
        let original = chunk_content(&data, ChunkerConfig::default());

        let edit_point = 2_000_000;
        data.insert(edit_point, 0xFF);
        let edited = chunk_content(&data, ChunkerConfig::default());

        let chunks_before_edit: Vec<_> = original
            .iter()
            .take_while(|c| (c.offset + c.length as u64) <= edit_point as u64)
            .collect();

        assert!(
            !chunks_before_edit.is_empty(),
            "expected at least one chunk entirely before the edit point"
        );

        for original_chunk in &chunks_before_edit {
            let matched = edited
                .iter()
                .any(|c| c.content_hash == original_chunk.content_hash);
            assert!(
                matched,
                "chunk entirely before the edit point must be unaffected by the edit"
            );
        }

        let original_hashes: std::collections::HashSet<_> =
            original.iter().map(|c| c.content_hash.clone()).collect();
        let edited_hashes: std::collections::HashSet<_> =
            edited.iter().map(|c| c.content_hash.clone()).collect();
        let shared_after_edit = original_hashes
            .intersection(&edited_hashes)
            .count()
            .saturating_sub(chunks_before_edit.len());

        assert!(
            shared_after_edit > 0,
            "expected at least one chunk after the edit point to resynchronize and match again"
        );
    }

    #[test]
    fn reassembled_chunks_cover_full_input() {
        let data = sample_data(500_000);
        let chunks = chunk_content(&data, ChunkerConfig::default());
        let mut covered: u64 = 0;
        for chunk in &chunks {
            assert_eq!(chunk.offset, covered);
            covered += chunk.length as u64;
        }
        assert_eq!(covered, data.len() as u64);
    }
}
