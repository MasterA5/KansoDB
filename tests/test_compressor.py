import pytest

from kansodb.compressor import Compressor, CompressorParseError, DecompressError


def test_compress_none_returns_none():
    assert Compressor.compress(None) is None


def test_roundtrip_bytes_as_bytes():
    raw = b"hello kansodb" * 100

    compressed = Compressor.compress(raw)

    assert isinstance(compressed, bytes)
    assert Compressor.decompress(compressed, as_bytes=True) == raw


def test_roundtrip_string():
    text = "texto de prueba" * 50

    assert Compressor.decompress(Compressor.compress(text)) == text


def test_roundtrip_dict_as_json():
    data = {"name": "ana", "age": 30}

    compressed = Compressor.compress(data)

    assert Compressor.decompress(compressed, as_json=True) == data


def test_roundtrip_list_as_json():
    data = [1, 2, {"x": "y"}]

    compressed = Compressor.compress(data)

    assert Compressor.decompress(compressed, as_json=True) == data


def test_compress_unsupported_type_raises():
    with pytest.raises(CompressorParseError):
        Compressor.compress(123)


def test_decompress_none_returns_none():
    assert Compressor.decompress(None) is None


def test_decompress_invalid_data_raises():
    with pytest.raises(DecompressError):
        Compressor.decompress(b"no es lz4")
