import string

import pytest

from kansodb.encrypter import KDBEncryption, generate_password


def test_generate_password_defaults_to_64_chars():
    password = generate_password()

    assert len(password) == 64
    allowed = set(string.ascii_letters + string.digits + "-_!@$%^&*")
    assert set(password) <= allowed


@pytest.mark.parametrize("length", [0, 31])
def test_generate_password_rejects_short_lengths(length):
    with pytest.raises(ValueError, match="at least 32"):
        generate_password(length)


def test_derive_key_requires_password():
    with pytest.raises(ValueError, match="cannot be empty"):
        KDBEncryption.derive_key("", b"0" * 16)


def test_derive_key_is_deterministic_per_salt():
    salt = b"0" * 16

    first = KDBEncryption.derive_key("secret", salt)
    second = KDBEncryption.derive_key("secret", salt)
    other_salt = KDBEncryption.derive_key("secret", b"1" * 16)

    assert first == second
    assert first != other_salt


def test_create_and_decrypt_roundtrip():
    salt, cipher = KDBEncryption.create("secret")

    assert len(salt) == 16
    encrypted = KDBEncryption.encrypt(b"datos", cipher)

    assert encrypted != b"datos"
    assert KDBEncryption.decrypt(encrypted, cipher) == b"datos"


def test_from_password_reuses_salt():
    salt, cipher = KDBEncryption.create("secret")
    encrypted = KDBEncryption.encrypt(b"datos", cipher)

    rebuilt = KDBEncryption.from_password("secret", salt)

    assert KDBEncryption.decrypt(encrypted, rebuilt) == b"datos"
