# Architecture

The indexing path is implemented in Rust: directory walking, content
defined chunking, hashing, and the local SQLite store all run as
native code. The embedding and query layers are implemented in Python
so that embedding providers and vector backends can be swapped freely.
