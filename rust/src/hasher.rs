pub type ContentHash = [u8; 32];

pub fn hash_bytes(data: &[u8]) -> ContentHash {
    *blake3::hash(data).as_bytes()
}

pub fn hash_hex(data: &[u8]) -> String {
    blake3::hash(data).to_hex().to_string()
}

pub fn hash_to_hex(hash: &ContentHash) -> String {
    let mut hex = String::with_capacity(64);
    for byte in hash {
        hex.push_str(&format!("{byte:02x}"));
    }
    hex
}

pub fn hex_to_hash(hex: &str) -> Option<ContentHash> {
    if hex.len() != 64 {
        return None;
    }
    let mut out = [0u8; 32];
    for i in 0..32 {
        let byte_str = &hex[i * 2..i * 2 + 2];
        out[i] = u8::from_str_radix(byte_str, 16).ok()?;
    }
    Some(out)
}

pub struct IncrementalHasher {
    inner: blake3::Hasher,
}

impl IncrementalHasher {
    pub fn new() -> Self {
        Self {
            inner: blake3::Hasher::new(),
        }
    }

    pub fn update(&mut self, data: &[u8]) -> &mut Self {
        self.inner.update(data);
        self
    }

    pub fn finalize(&self) -> ContentHash {
        *self.inner.finalize().as_bytes()
    }
}

impl Default for IncrementalHasher {
    fn default() -> Self {
        Self::new()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn same_input_same_hash() {
        let a = hash_bytes(b"hello world");
        let b = hash_bytes(b"hello world");
        assert_eq!(a, b);
    }

    #[test]
    fn different_input_different_hash() {
        let a = hash_bytes(b"hello world");
        let b = hash_bytes(b"hello worlds");
        assert_ne!(a, b);
    }

    #[test]
    fn hex_roundtrip() {
        let h = hash_bytes(b"roundtrip test");
        let hex = hash_to_hex(&h);
        let back = hex_to_hash(&hex).unwrap();
        assert_eq!(h, back);
    }

    #[test]
    fn incremental_matches_oneshot() {
        let mut hasher = IncrementalHasher::new();
        hasher.update(b"hello ").update(b"world");
        let incremental = hasher.finalize();
        let oneshot = hash_bytes(b"hello world");
        assert_eq!(incremental, oneshot);
    }
}
