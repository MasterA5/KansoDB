from __future__ import annotations

import json
import os
import re
import struct
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv()


from cryptography.fernet import InvalidToken

from kansodb.encrypter import KDBEncryption
from kansodb.serializer import KDBSerializer
from kansodb.types import _TYPES, Document, DocumentSchema
from kansodb.utils.generate_id import generate_quick_id

HEADER = struct.Struct(">4sB")
ENV_PASSWORD = os.getenv("KDB_PASSWORD")


class KansoDBLite:
    def __init__(
        self,
        db: Path | str,
        *,
        url: str | None = None,
        password: str | None = None,
        encrypted: bool = False,
    ):
        self.__data: Document = {}
        self.__db = Path(db)
        self.__url = url

        self.__encrypted = False
        self.__cipher = None
        self.__salt = None
        self.__password = ENV_PASSWORD or password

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
    def schemas(self):
        return self.__schemas

    @staticmethod
    def generate_safe_id(length: int = 32, prefix: str | None = None):
        return generate_quick_id(length=length, prefix=prefix)

    def _split_parts(self, key: str) -> tuple[str, str]:
        parts = key.split(".")

        if len(parts) != 2 or not parts[0] or not parts[1]:
            raise ValueError(f"'{key}' is not a valid ref, use 'collection.object'")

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
        collection, obj = self._split_parts(key)
        col_data = self.__data.get(collection)

        if col_data is None:
            return None

        if ":" in obj:
            safe_name, field = self._split_obj_fields(obj)
            target_obj = col_data.get(safe_name)

            if not isinstance(target_obj, dict):
                raise ValueError(
                    "You cannot access a field from a non-existent or non-dict object"
                )

            if field not in target_obj:
                raise ValueError(f"Invalid Reference To Field: {field}")

            return target_obj[field]

        return col_data.get(obj)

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

    def register_schema(self, schema_name: str, schema: DocumentSchema) -> bool:
        if not schema_name:
            raise ValueError("Schema name cannot be empty")

        if schema_name in self.__schemas:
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

            flags = 1 if self.__encrypted else 0

            header = HEADER.pack(b"KDB1", flags)

            if self.__encrypted:
                if self.__cipher is None or self.__salt is None:
                    return False

                binary_data = KDBEncryption.encrypt(binary_data, self.__cipher)

                binary_data = self.__salt + binary_data

            with self.db.open("wb") as f:
                f.write(header + binary_data)

            return True

        except (OSError, TypeError, ValueError):
            return False

    def load(self) -> bool:
        try:
            with self.db.open("rb") as f:
                raw = f.read()

            if len(raw) < HEADER.size:
                return False

            magic, flags = HEADER.unpack(raw[: HEADER.size])

            if magic != b"KDB1" or flags not in (0, 1):
                return False

            binary_data = raw[HEADER.size :]

            if flags == 1:
                if self.__password is None:
                    raise ValueError("Database password required")

                if len(binary_data) < 16:
                    return False

                self.__encrypted = True

                self.__salt = binary_data[:16]

                self.__cipher = KDBEncryption.from_password(
                    self.__password, self.__salt
                )

                binary_data = KDBEncryption.decrypt(binary_data[16:], self.__cipher)

            else:
                self.__encrypted = False
                self.__salt = None
                self.__cipher = None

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

        except (OSError, struct.error, TypeError, ValueError):
            return False

class KansoDBQueryLanguaje(KansoDBLite):
    """Interfaz de comandos sobre KansoDBLite."""

    def _parse_json(self, text: str) -> tuple[Any, str]:
        """Lee un valor JSON inicial y devuelve (valor, texto_restante)."""
        try:
            value, end = json.JSONDecoder().raw_decode(text.lstrip())
        except json.JSONDecodeError as error:
            raise ValueError(f"JSON inválido: {error.msg}") from error

        leading_spaces = len(text) - len(text.lstrip())
        return value, text[leading_spaces + end :].strip()

    def execute(self, query: str) -> Any:
        if not isinstance(query, str):
            raise TypeError("El comando debe ser un string")

        query = query.strip()
        if not query:
            raise ValueError("El comando no puede estar vacío")

        command, _, args = query.partition(" ")
        command = command.upper()
        args = args.strip()

        if command == "GET":
            if not args:
                raise ValueError("Uso: GET coleccion.objeto")
            return self.get(args)

        if command == "SET":
            match = re.match(r"^(\S+)\s+(.+)$", args, re.DOTALL)
            if not match:
                raise ValueError(
                    'Uso: SET coleccion.objeto {"campo": "valor"} [SCHEMA nombre]'
                )

            key, raw_value = match.groups()
            value, remaining = self._parse_json(raw_value)

            if not isinstance(value, dict):
                raise TypeError("SET requiere un objeto JSON")

            schema = None
            if remaining:
                schema_match = re.fullmatch(
                    r"SCHEMA\s+([A-Za-z_]\w*)",
                    remaining,
                    re.IGNORECASE,
                )
                if not schema_match:
                    raise ValueError("Después del JSON se esperaba: SCHEMA nombre")
                schema = schema_match.group(1)

            result = self.set(key, value, schema=schema)
            if not self.save():
                raise OSError("No se pudo guardar la base de datos")
            return result

        if command == "DEFINE":
            match = re.match(
                r"^SCHEMA\s+([A-Za-z_]\w*)\s+(.+)$",
                args,
                re.IGNORECASE | re.DOTALL,
            )
            if not match:
                raise ValueError(
                    'Uso: DEFINE SCHEMA nombre {"campo": "tipo"}'
                )

            schema_name, raw_schema = match.groups()
            schema, remaining = self._parse_json(raw_schema)

            if remaining:
                raise ValueError("Hay texto adicional después del esquema")
            if not isinstance(schema, dict):
                raise TypeError("El esquema debe ser un objeto JSON")

            return self.register_schema(schema_name, schema)

        if command in {"FIND", "FINDALL"}:
            match = re.match(r"^(\S+)\s+(.+)$", args, re.DOTALL)
            if not match:
                raise ValueError(
                    f'Uso: {command} coleccion {{"campo": "valor"}}'
                )

            collection, raw_query = match.groups()
            filters, remaining = self._parse_json(raw_query)

            if remaining:
                raise ValueError("Hay texto adicional después del filtro")
            if not isinstance(filters, dict):
                raise TypeError("El filtro debe ser un objeto JSON")

            if command == "FIND":
                return self.find(collection, filters)

            return self.findall(collection, filters)

        if command == "UPDATE":
            match = re.match(r"^(\S+)\s+(.+)$", args, re.DOTALL)
            if not match:
                raise ValueError(
                    'Uso: UPDATE coleccion.objeto {"campo": "nuevo valor"}'
                )

            key, raw_values = match.groups()
            values, remaining = self._parse_json(raw_values)

            if remaining:
                raise ValueError("Hay texto adicional después del objeto")
            if not isinstance(values, dict):
                raise TypeError("UPDATE requiere un objeto JSON")

            updated = self.update(key, values)
            if updated and not self.save():
                raise OSError("No se pudo guardar la base de datos")
            return updated

        if command == "DELETE":
            if not args:
                raise ValueError("Uso: DELETE coleccion.objeto")

            deleted = self.delete(args)
            if deleted and not self.save():
                raise OSError("No se pudo guardar la base de datos")
            return deleted

        if command == "SAVE":
            if args:
                raise ValueError("Uso: SAVE")
            return self.save()

        raise ValueError(f"Comando desconocido: {command}")