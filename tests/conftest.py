import pytest

import kansodb.engine as engine_module


@pytest.fixture(autouse=True)
def isolated_kdb_password(monkeypatch):
    """Evita que un KDB_PASSWORD real del entorno altere los tests."""
    monkeypatch.setattr(engine_module, "ENV_PASSWORD", None)
