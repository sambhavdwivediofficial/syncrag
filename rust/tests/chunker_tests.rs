use _core::chunker::{chunk_content, ChunkerConfig};

fn sample_data(size: usize) -> Vec<u8> {
    (0..size).map(|i| (i % 191) as u8).collect()
}

#[test]
fn empty_input_yields_no_chunks() {
    let chunks = chunk_content(&[], ChunkerConfig::default());
    assert!(chunks.is_empty());
}

#[test]
fn tiny_input_below_min_size_is_one_chunk() {
    let data = b"tiny";
    let chunks = chunk_content(data, ChunkerConfig::default());
    assert_eq!(chunks.len(), 1);
    assert_eq!(chunks[0].length as usize, data.len());
}

#[test]
fn large_input_is_split_into_multiple_chunks() {
    let data = sample_data(1_000_000);
    let chunks = chunk_content(&data, ChunkerConfig::default());
    assert!(chunks.len() > 1);
}

#[test]
fn chunk_boundaries_are_contiguous_and_complete() {
    let data = sample_data(750_000);
    let chunks = chunk_content(&data, ChunkerConfig::default());
    let mut cursor: u64 = 0;
    for chunk in &chunks {
        assert_eq!(chunk.offset, cursor);
        cursor += chunk.length as u64;
    }
    assert_eq!(cursor, data.len() as u64);
}

#[test]
fn appending_data_only_affects_the_final_chunk() {
    let base = sample_data(400_000);
    let mut extended = base.clone();
    extended.extend(sample_data(50_000));

    let base_chunks = chunk_content(&base, ChunkerConfig::default());
    let extended_chunks = chunk_content(&extended, ChunkerConfig::default());

    assert!(
        extended_chunks.len() >= base_chunks.len(),
        "appending data should never reduce the number of chunks"
    );

    let base_prefix_len = base_chunks.len() - 1;

    let base_prefix_hashes: Vec<_> = base_chunks[..base_prefix_len]
        .iter()
        .map(|c| c.content_hash.clone())
        .collect();
    let extended_prefix_hashes: Vec<_> = extended_chunks[..base_prefix_len]
        .iter()
        .map(|c| c.content_hash.clone())
        .collect();

    assert_eq!(
        base_prefix_hashes, extended_prefix_hashes,
        "every chunk before the original file's final chunk must be unaffected by appended data"
    );
}

#[test]
fn custom_chunk_size_bounds_are_respected() {
    let data = sample_data(300_000);
    let config = ChunkerConfig {
        min_size: 4096,
        avg_size: 16384,
        max_size: 65536,
    };
    let chunks = chunk_content(&data, config);
    for chunk in &chunks[..chunks.len() - 1] {
        assert!(chunk.length >= config.min_size);
        assert!(chunk.length <= config.max_size);
    }
}
