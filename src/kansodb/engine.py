from __future__ import annotations

import os
import struct
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv()


from cryptography.fernet import InvalidToken

from kansodb.compressor import Compressor, CompressorError
from kansodb.encrypter import KDBEncryption
from kansodb.serializer import KDBSerializer
from kansodb.types import _TYPES, Document, DocumentSchema
from kansodb.utils.generate_id import generate_quick_id

HEADER = struct.Struct(">4sB")

FLAG_ENCRYPTED = 1 << 0
FLAG_COMPRESSED = 1 << 1
VALID_FLAGS = FLAG_ENCRYPTED | FLAG_COMPRESSED

ENV_PASSWORD = os.getenv("KDB_PASSWORD")


class KansoDB:
    def __init__(
        self,
        db: Path | str,
        *,
        url: str | None = None,
        password: str | None = None,
        encrypted: bool = False,
        compressed: bool = False,
    ):
        self.__data: Document = {}
        self.__db = Path(db)
        self.__url = url

        self.__encrypted = False
        self.__cipher = None
        self.__salt = None
        self.__password = ENV_PASSWORD or password
        self.__compressed = compressed

        self.__serializer = KDBSerializer()
        self.__schemas = {}
        self.__client = None

        if self.db.exists():
            if not self.load():
                raise ValueError("Unable to load KDB database")

        else:
            if encrypted:
                if not password:
                    raise ValueError("Password is required")

                self.__encrypted = True

                self.__salt, self.__cipher = KDBEncryption.create(password)

            if not self.save():
                raise OSError("Unable to create KDB database")

    @property
    def db(self):
        return self.__db

    @property
    def url(self):
        return self.__url

    @property
    def encrypted(self) -> bool:
        return self.__encrypted

    @property
    def compressed(self) -> bool:
        return self.__compressed

    @property
    def schemas(self):
        return self.__schemas

    @staticmethod
    def generate_safe_id(length: int = 32, prefix: str | None = None):
        return generate_quick_id(length=length, prefix=prefix)

    def _split_parts(self, key: str) -> tuple[str, str]:
        parts = key.split(".")

        if len(parts) < 2:
            return parts[0], None

        return parts[0], parts[1]

    def _split_obj_fields(self, key: str):
        parts = key.split(":", 1)
        return parts[0], parts[1]

    def _matches(self, obj: dict, query: dict) -> bool:
        return all(obj.get(field) == value for field, value in query.items())

    def _match_type(self, type_name: str):
        return _TYPES.get(type_name.lower())

    def _validate_schema(
        self,
        value: Document,
        schema_name: str,
    ) -> Document:
        schema = self.__schemas.get(schema_name)

        if schema is None:
            raise ValueError(f"Schema not found: {schema_name}")

        document = value.copy()

        for field, definition in schema.items():
            if isinstance(definition, str):
                field_type = definition
                optional = False
                has_default = False
                default = None
                max_length = None

            elif isinstance(definition, dict):
                field_type = definition.get("type")
                optional = definition.get("optional", False)
                has_default = "default" in definition
                default = definition.get("default")
                max_length = definition.get("max_length")

            else:
                raise TypeError(f"Invalid definition for field: {field}")

            expected_type = self._match_type(field_type)

            if expected_type is None:
                raise ValueError(f"Unsupported type for '{field}': {field_type}")

            if field not in document:
                if has_default:
                    document[field] = default
                elif optional:
                    continue
                else:
                    raise ValueError(f"Missing required field: {field}")

            field_value = document[field]

            # Validar tipo.
            if expected_type is int:
                valid_type = type(field_value) is int
            else:
                valid_type = isinstance(field_value, expected_type)

            if not valid_type:
                raise TypeError(
                    f"Invalid type for '{field}': "
                    f"expected {field_type}, got {type(field_value).__name__}"
                )

            # Validar límite de longitud o valor.
            if max_length is not None:
                if type(max_length) is not int or max_length < 0:
                    raise ValueError(
                        f"max_length for '{field}' must be a non-negative integer"
                    )

                if isinstance(field_value, str):
                    exceeds_limit = len(field_value) > max_length
                elif type(field_value) is int:
                    exceeds_limit = field_value > max_length
                else:
                    raise TypeError(f"max_length is not supported for '{field_type}'")

                if exceeds_limit:
                    raise ValueError(f"Field '{field}' exceeds max_length={max_length}")

        return document

    def set(self, key: str, value: Document, schema: str | None = None) -> str:
        if not isinstance(value, dict):
            raise TypeError("El valor debe ser un diccionario")

        doc = self.get(key)

        if doc:
            return doc

        collection, obj = self._split_parts(key)

        document = value.copy()

        if schema is not None:
            document = self._validate_schema(document, schema)

        obj_id = document.get("_id")
        if obj_id is None:
            obj_id = generate_quick_id()
            document["_id"] = obj_id

        col_data = self.__data.setdefault(collection, {})
        col_data[obj] = document

        return obj_id

    def get(self, key: str) -> Any | None:
        collection, separator, path = key.partition(".")

        col_data = self.__data.get(collection)

        if col_data is None:
            return None

        if not separator or not path:
            return col_data

        parts = path.replace(":", ".").split(".")
        target = col_data.get(parts[0])

        if len(parts) == 1:
            return target

        for field in parts[1:]:
            if not isinstance(target, dict):
                raise TypeError(
                    "You cannot access a field from a non-existent or non-dict object"
                )

            if field not in target:
                raise ValueError(f"Invalid Reference To Field: {field}")

            target = target[field]

        return target

    def get_colecction(self, key: str):

        col_data = self.__data.get(key)

        return col_data

    def update(self, key: str, values: Document) -> bool:
        collection, obj = self._split_parts(key)

        col_data = self.__data.get(collection)

        if col_data is None:
            return False

        target = col_data.get(obj)

        if not isinstance(target, dict):
            return False

        target.update(values)

        return True

    def find(self, key: str, query: Document, **filters) -> Document:
        col_data = self.__data.get(key)

        if col_data is None:
            return None

        for obj in col_data.values():
            if isinstance(obj, dict) and self._matches(obj, query):
                return obj

        return None

    def findall(self, key: str, query: Document) -> list[Document]:

        col_data = self.__data.get(key)

        if col_data is None:
            return []

        return [
            obj
            for obj in col_data.values()
            if isinstance(obj, dict) and self._matches(obj, query)
        ]

    def delete(self, key: str) -> bool:
        collection, obj = self._split_parts(key)

        col_data = self.__data.get(collection)

        if col_data is None:
            return False

        if ":" in obj:
            # Obj Name # Field
            safe_name, field = self._split_obj_fields(obj)

            # Data
            target_obj = col_data.get(safe_name)

            # Delete This data
            del target_obj[field]

            return True

        if obj not in col_data:
            return False

        del col_data[obj]

        return True

    def register_schema(self, schema_name: str, schema: DocumentSchema, overwrite: bool = True) -> bool:
        if not schema_name:
            raise ValueError("Schema name cannot be empty")

        if schema_name in self.__schemas and not overwrite:
            return False

        if not isinstance(schema, dict):
            raise TypeError("Schema must be a dictionary")

        for field, definition in schema.items():
            if not isinstance(field, str) or not field:
                raise ValueError("Schema field names must be non-empty strings")

            # Aceptar tanto "string" como {"type": "string", ...}
            if isinstance(definition, str):
                field_type = definition
            elif isinstance(definition, dict):
                field_type = definition.get("type")
            else:
                raise TypeError(f"Invalid definition for field: {field}")

            if not isinstance(field_type, str) or self._match_type(field_type) is None:
                raise ValueError(f"Unsupported schema type: {field_type}")

        self.__schemas[schema_name] = schema.copy()

        if not self.save():
            del self.__schemas[schema_name]
            raise OSError("Could not persist schema")

        return True

    def save(self) -> bool:
        try:
            self.db.parent.mkdir(parents=True, exist_ok=True)

            payload = {
                "__kdb_format__": 1,
                "data": self.__data,
                "schemas": self.__schemas,
            }

            binary_data = self.__serializer.encode(payload)

            flags = 0

            if self.__compressed:
                compressed_data = Compressor.compress(binary_data)

                if compressed_data is None:
                    return False

                binary_data = compressed_data
                flags |= FLAG_COMPRESSED

            if self.__encrypted:
                if self.__cipher is None or self.__salt is None:
                    return False

                flags |= FLAG_ENCRYPTED

                binary_data = KDBEncryption.encrypt(binary_data, self.__cipher)

                binary_data = self.__salt + binary_data

            header = HEADER.pack(b"KDB1", flags)

            with self.db.open("wb") as f:
                f.write(header + binary_data)

            return True

        except (OSError, TypeError, ValueError, CompressorError):
            return False

    def load(self) -> bool:
        try:
            with self.db.open("rb") as f:
                raw = f.read()

            if len(raw) < HEADER.size:
                return False

            magic, flags = HEADER.unpack(raw[: HEADER.size])

            if magic != b"KDB1" or flags & ~VALID_FLAGS:
                return False

            self.__encrypted = bool(flags & FLAG_ENCRYPTED)
            self.__compressed = bool(flags & FLAG_COMPRESSED)

            binary_data = raw[HEADER.size :]

            if self.__encrypted:
                if self.__password is None:
                    raise ValueError("Database password required")

                if len(binary_data) < 16:
                    return False

                self.__salt = binary_data[:16]

                self.__cipher = KDBEncryption.from_password(
                    self.__password, self.__salt
                )

                binary_data = KDBEncryption.decrypt(binary_data[16:], self.__cipher)

            else:
                self.__salt = None
                self.__cipher = None

            if self.__compressed:
                binary_data = Compressor.decompress(binary_data, as_bytes=True)

                if binary_data is None:
                    return False

            decoded = self.__serializer.decode(binary_data)

            if not isinstance(decoded, dict):
                return False

            if decoded.get("__kdb_format__") == 1:
                data = decoded.get("data")
                schemas = decoded.get("schemas")

                if not isinstance(data, dict) or not isinstance(schemas, dict):
                    return False

                self.__data = data
                self.__schemas = schemas
            else:
                self.__data = decoded
                self.__schemas = {}

            self.__password = None
            return True

        except InvalidToken:
            raise ValueError("Incorrect password or corrupted database")

        except (OSError, struct.error, TypeError, ValueError, CompressorError):
            return False
