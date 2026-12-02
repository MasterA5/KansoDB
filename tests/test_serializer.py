import msgpack
import pytest

from kansodb.serializer import KDBSerializer


def test_encode_decode_roundtrip():
    data = {
        "users": {"u1": {"name": "ana", "age": 30, "tags": ["a", "b"]}},
        "active": True,
        "score": 1.5,
        "empty": None,
    }

    assert KDBSerializer.decode(KDBSerializer.encode(data)) == data


def test_decode_rejects_non_dict_payload():
    with pytest.raises(TypeError, match="Invalid KDB data"):
        KDBSerializer.decode(msgpack.packb([1, 2, 3]))
