from typing import Any

import msgpack


class KDBSerializer:

    @staticmethod
    def encode(data: dict[str, Any]) -> bytes:
        return msgpack.packb(
            data,
            use_bin_type=True
        )

    @staticmethod
    def decode(data: bytes) -> dict[str, Any]:
        result = msgpack.unpackb(
            data,
            raw=False,
            strict_map_key=False
        )

        if not isinstance(result, dict):
            raise ValueError("Invalid KDB data")

        return result