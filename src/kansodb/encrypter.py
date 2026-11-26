import base64
import os
import secrets
import string

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt


def generate_password(length: int = 64) -> str:
    if length < 32:
        raise ValueError("Password length must be at least 32 characters")

    alphabet = string.ascii_letters + string.digits + "-_!@$%^&*"

    return "".join(secrets.choice(alphabet) for _ in range(length))


class KDBEncryption:
    @staticmethod
    def derive_key(password: str, salt: bytes) -> bytes:
        if not password:
            raise ValueError("Password cannot be empty")

        kdf = Scrypt(salt=salt, length=32, n=2**14, r=8, p=1)

        key = kdf.derive(password.encode("utf-8"))

        return base64.urlsafe_b64encode(key)

    @classmethod
    def create(cls, password: str) -> tuple[bytes, Fernet]:
        salt = os.urandom(16)
        key = cls.derive_key(password, salt)

        return salt, Fernet(key)

    @classmethod
    def from_password(cls, password: str, salt: bytes) -> Fernet:
        key = cls.derive_key(password, salt)

        return Fernet(key)

    @staticmethod
    def encrypt(data: bytes, cipher: Fernet) -> bytes:
        return cipher.encrypt(data)

    @staticmethod
    def decrypt(data: bytes, cipher: Fernet) -> bytes:
        return cipher.decrypt(data)
