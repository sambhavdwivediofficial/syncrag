use pyo3::exceptions::{PyIOError, PyRuntimeError, PyValueError};
use pyo3::PyErr;
use thiserror::Error;

#[derive(Debug, Error)]
pub enum CoreError {
    #[error("io error: {0}")]
    Io(#[from] std::io::Error),

    #[error("sqlite error: {0}")]
    Sqlite(#[from] rusqlite::Error),

    #[error("walk error: {0}")]
    Walk(#[from] ignore::Error),

    #[error("serialization error: {0}")]
    Serde(#[from] serde_json::Error),

    #[error("vector index error: {0}")]
    VectorIndex(#[from] heed::Error),

    #[error("hannoy index error: {0}")]
    HannoyIndex(#[from] hannoy::Error),

    #[error("invalid argument: {0}")]
    InvalidArgument(String),

    #[error("corrupt index: {0}")]
    CorruptIndex(String),

    #[error("path error: {0}")]
    Path(String),
}

pub type CoreResult<T> = Result<T, CoreError>;

impl From<CoreError> for PyErr {
    fn from(err: CoreError) -> PyErr {
        match err {
            CoreError::Io(e) => PyIOError::new_err(e.to_string()),
            CoreError::Sqlite(e) => PyRuntimeError::new_err(format!("index store error: {e}")),
            CoreError::Walk(e) => PyIOError::new_err(format!("directory walk error: {e}")),
            CoreError::Serde(e) => PyValueError::new_err(format!("serialization error: {e}")),
            CoreError::VectorIndex(e) => {
                PyRuntimeError::new_err(format!("vector index error: {e}"))
            }
            CoreError::HannoyIndex(e) => {
                PyRuntimeError::new_err(format!("hannoy index error: {e}"))
            }
            CoreError::InvalidArgument(msg) => PyValueError::new_err(msg),
            CoreError::CorruptIndex(msg) => {
                PyRuntimeError::new_err(format!("corrupt index: {msg}"))
            }
            CoreError::Path(msg) => PyValueError::new_err(msg),
        }
    }
}
