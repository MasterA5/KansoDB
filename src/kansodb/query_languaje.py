import json
import re
from typing import Any

from kansodb.engine import KansoDBLite


class KansoDBQuery(KansoDBLite):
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