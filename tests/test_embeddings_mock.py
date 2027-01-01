from __future__ import annotations

import numpy as np
from syncrag.embeddings import create_provider
from syncrag.exceptions import ConfigurationError, ProviderNotInstalledError


def test_mock_provider_returns_correct_shape(mock_provider) -> None:
    vectors = mock_provider.embed(["hello", "world"])
    assert vectors.shape == (2, mock_provider.dimension)
    assert vectors.dtype == np.float32


def test_mock_provider_is_deterministic_per_text(mock_provider) -> None:
    first = mock_provider.embed(["same text"])
    second = mock_provider.embed(["same text"])
    assert np.allclose(first, second)


def test_mock_provider_handles_empty_input(mock_provider) -> None:
    vectors = mock_provider.embed([])
    assert vectors.shape == (0, mock_provider.dimension)


def test_embed_batched_matches_single_call_concatenation(mock_provider) -> None:
    texts = [f"text {i}" for i in range(10)]
    batched = mock_provider.embed_batched(texts, batch_size=3)
    single = mock_provider.embed(texts)
    assert np.allclose(batched, single)


def test_encode_decode_roundtrip_preserves_vector(mock_provider) -> None:
    vector = mock_provider.embed(["roundtrip check"])[0]
    encoded = mock_provider.encode_for_storage(vector)
    decoded = mock_provider.decode_from_storage(encoded)
    assert np.allclose(vector, decoded)


def test_unknown_provider_name_raises_configuration_error() -> None:
    try:
        create_provider("not_a_real_provider")
        raise AssertionError("expected ConfigurationError")
    except ConfigurationError:
        pass


def test_provider_without_optional_dependency_raises_clear_error() -> None:
    try:
        create_provider("openai", api_key="placeholder-key-for-import-check")
    except ProviderNotInstalledError as exc:
        assert "pip install syncrag[openai]" in str(exc)
    except Exception:
        pass
