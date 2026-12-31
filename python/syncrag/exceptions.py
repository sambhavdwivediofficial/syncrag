from __future__ import annotations


class SyncragError(Exception):
    pass


class IndexNotFoundError(SyncragError):
    def __init__(self, root: str) -> None:
        self.root = root
        super().__init__(f"no syncrag index found at '{root}'; call sync() first")


class InvalidRootError(SyncragError):
    def __init__(self, root: str, reason: str) -> None:
        self.root = root
        self.reason = reason
        super().__init__(f"invalid index root '{root}': {reason}")


class CorruptIndexError(SyncragError):
    def __init__(self, root: str, detail: str) -> None:
        self.root = root
        self.detail = detail
        super().__init__(f"index at '{root}' appears corrupt: {detail}")


class EmbeddingError(SyncragError):
    def __init__(self, provider: str, detail: str) -> None:
        self.provider = provider
        self.detail = detail
        super().__init__(f"embedding provider '{provider}' failed: {detail}")


class EmbeddingDimensionMismatchError(EmbeddingError):
    def __init__(self, provider: str, expected: int, got: int) -> None:
        self.expected = expected
        self.got = got
        super().__init__(
            provider,
            f"expected embedding dimension {expected}, got {got}",
        )


class ProviderNotInstalledError(SyncragError):
    def __init__(self, provider: str, extra: str) -> None:
        self.provider = provider
        self.extra = extra
        super().__init__(
            f"the '{provider}' provider requires an optional dependency; "
            f"install it with: pip install syncrag[{extra}]"
        )


class VectorStoreError(SyncragError):
    def __init__(self, store: str, detail: str) -> None:
        self.store = store
        self.detail = detail
        super().__init__(f"vector store '{store}' failed: {detail}")


class QueryError(SyncragError):
    pass


class ConfigurationError(SyncragError):
    pass
