from typing import Any

_TYPES = {
    "string": str,
    "str": str,
    "integer": int,
    "int": int,
    "float": float,
    "double": float,
    "bool": bool,
    "boolean": bool,
    "list": list,
    "array": list,
    "dict": dict,
}

Document = dict[str, Any]
DocumentSchema = dict[str, str] | dict[str, dict[str, Any]]