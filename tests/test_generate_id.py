import pytest

from kansodb.engine import KansoDBLite
from kansodb.utils.generate_id import generate_quick_id


def test_default_id_is_32_hex_chars():
    value = generate_quick_id()

    assert len(value) == 32
    assert all(char in "0123456789abcdef" for char in value)


def test_custom_length_and_prefix():
    value = generate_quick_id(length=8, prefix="user")

    assert value.startswith("user-")
    assert len(value) == len("user-") + 8


def test_ids_are_unique():
    assert generate_quick_id() != generate_quick_id()


@pytest.mark.parametrize("length", [0, -1, 1025])
def test_invalid_length_raises(length):
    with pytest.raises(ValueError, match="between 1 and 1024"):
        generate_quick_id(length=length)


def test_engine_safe_id_wrapper():
    value = KansoDBLite.generate_safe_id(length=12, prefix="doc")

    assert value.startswith("doc-")
    assert len(value) == len("doc-") + 12
