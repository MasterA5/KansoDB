import secrets


def generate_quick_id(length: int = 32, prefix: str | None = None) -> str:
    if not 1 <= length <= 1024:
        raise ValueError("The length must be between 1 and 1024")

    identifier = secrets.token_hex((length + 1) // 2)[:length]

    if prefix:
        return f"{prefix}-{identifier}"

    return identifier