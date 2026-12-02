import json
from typing import Any

from lz4.frame import COMPRESSIONLEVEL_MAX, compress, decompress


class CompressorError(Exception):
    pass

class CompressorParseError(CompressorError):
    pass

class CompressError(CompressorError):
    pass

class DecompressError(CompressorError):
    pass


class Compressor:
    @staticmethod
    def _to_bytes(data: Any) -> bytes:
        if isinstance(data, bytes):
            return data
        if isinstance(data, str):
            return data.encode("utf-8")
        if isinstance(data, (dict, list)):
            return json.dumps(data).encode("utf-8")

        raise CompressorParseError(f"Tipo de dato no soportado: {type(data)}")

    @classmethod
    def compress(cls, data: Any, level: int = COMPRESSIONLEVEL_MAX) -> bytes | None:
        if data is None:
            return None

        raw_bytes = cls._to_bytes(data)

        try:
            return compress(raw_bytes, compression_level=level)
        except Exception as e:
            raise CompressError(f"Error al comprimir: {e}") from e

    @classmethod
    def decompress(
        cls,
        data: bytes | None,
        as_json: bool = False,
        as_bytes: bool = False,
    ) -> Any | None:
        if data is None:
            return None

        try:
            decompressed_bytes = decompress(data)

            if as_bytes:
                return decompressed_bytes

            text = decompressed_bytes.decode("utf-8")
            return json.loads(text) if as_json else text
        except Exception as e:
            raise DecompressError(f"Error al descomprimir: {e}") from e