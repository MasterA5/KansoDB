import pytest

from kansodb.query_languaje import KansoDBQuery


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "query.kdb"


@pytest.fixture
def db(db_path):
    return KansoDBQuery(db_path)


# ---------------------------------------------------------------------------
# SET / GET
# ---------------------------------------------------------------------------


def test_set_get_and_persist(db_path, db):
    obj_id = db.execute('SET users.u1 {"name": "ana", "age": 30}')

    assert isinstance(obj_id, str) and obj_id
    assert db.execute("GET users.u1")["name"] == "ana"

    reloaded = KansoDBQuery(db_path)
    assert reloaded.get("users.u1")["age"] == 30


def test_get_missing_returns_none(db):
    assert db.execute("GET users.missing") is None


def test_get_whole_collection(db):
    db.execute('SET users.u1 {"name": "ana"}')
    db.execute('SET users.u2 {"name": "luis"}')

    collection = db.execute("GET users")

    assert set(collection) == {"u1", "u2"}
    assert collection["u2"]["name"] == "luis"


def test_get_nested_subcollection(db):
    db.execute(
        'SET users.user1 {"name": "agus", "account": {"preferences": {"theme": "dark"}}}'
    )

    assert db.execute("GET users.user1:account.preferences:theme") == "dark"
    assert db.execute("GET users.user1:account.preferences") == {"theme": "dark"}


def test_set_with_schema(db):
    db.execute('DEFINE SCHEMA User {"name": "string", "age": "int"}')

    db.execute('SET users.u1 {"name": "ana", "age": 30} SCHEMA User')

    assert db.get("users.u1")["name"] == "ana"
    assert "User" in db.schemas


def test_set_errors(db):
    with pytest.raises(ValueError, match="Uso: SET"):
        db.execute("SET")

    with pytest.raises(ValueError, match="JSON inválido"):
        db.execute("SET users.u1 {bad json}")

    with pytest.raises(TypeError, match="objeto JSON"):
        db.execute('SET users.u1 "texto"')

    with pytest.raises(ValueError, match="SCHEMA nombre"):
        db.execute('SET users.u1 {"name": "ana"} NOTSCHEMA x')


def test_set_with_unknown_schema_raises(db):
    with pytest.raises(ValueError, match="Schema not found"):
        db.execute('SET users.u1 {"name": "ana"} SCHEMA Missing')


def test_get_requires_argument(db):
    with pytest.raises(ValueError, match="Uso: GET"):
        db.execute("GET")


# ---------------------------------------------------------------------------
# DEFINE
# ---------------------------------------------------------------------------


def test_define_schema(db):
    assert db.execute('DEFINE SCHEMA User {"name": "string"}') is True
    assert db.schemas["User"] == {"name": "string"}


def test_define_duplicate_returns_false(db):
    db.execute('DEFINE SCHEMA User {"name": "string"}')

    assert db.execute('DEFINE SCHEMA User {"name": "string"}') is False


def test_define_errors(db):
    with pytest.raises(ValueError, match="Uso: DEFINE"):
        db.execute("DEFINE users")

    with pytest.raises(TypeError, match="El esquema debe ser un objeto JSON"):
        db.execute("DEFINE SCHEMA User [1, 2]")

    with pytest.raises(ValueError, match="texto adicional"):
        db.execute('DEFINE SCHEMA User {"name": "string"} extra')


# ---------------------------------------------------------------------------
# FIND / FINDALL
# ---------------------------------------------------------------------------


def test_find_and_findall(db):
    db.execute('SET users.u1 {"name": "ana", "age": 30}')
    db.execute('SET users.u2 {"name": "ana", "age": 25}')
    db.execute('SET users.u3 {"name": "luis", "age": 25}')

    found = db.execute('FIND users {"name": "luis"}')
    matches = db.execute('FINDALL users {"name": "ana"}')

    assert found["name"] == "luis"
    assert len(matches) == 2
    assert db.execute('FIND users {"name": "nadie"}') is None
    assert db.execute('FINDALL users {"name": "nadie"}') == []


def test_find_errors(db):
    with pytest.raises(ValueError, match="Uso: FIND"):
        db.execute("FIND")

    with pytest.raises(TypeError, match="El filtro debe ser un objeto JSON"):
        db.execute("FIND users [1, 2]")

    with pytest.raises(ValueError, match="texto adicional"):
        db.execute('FIND users {"name": "ana"} extra')


# ---------------------------------------------------------------------------
# UPDATE
# ---------------------------------------------------------------------------


def test_update_and_persist(db_path, db):
    db.execute('SET users.u1 {"name": "ana", "age": 30}')

    assert db.execute('UPDATE users.u1 {"age": 31}') is True
    assert db.execute("GET users.u1")["age"] == 31

    reloaded = KansoDBQuery(db_path)
    assert reloaded.get("users.u1")["age"] == 31


def test_update_missing_returns_false(db):
    assert db.execute('UPDATE users.missing {"age": 31}') is False


def test_update_errors(db):
    with pytest.raises(ValueError, match="Uso: UPDATE"):
        db.execute("UPDATE")

    with pytest.raises(TypeError, match="UPDATE requiere un objeto JSON"):
        db.execute("UPDATE users.u1 [1]")

    with pytest.raises(ValueError, match="texto adicional"):
        db.execute('UPDATE users.u1 {"age": 31} extra')


# ---------------------------------------------------------------------------
# DELETE / SAVE
# ---------------------------------------------------------------------------


def test_delete_and_persist(db_path, db):
    db.execute('SET users.u1 {"name": "ana"}')

    assert db.execute("DELETE users.u1") is True
    assert db.execute("GET users.u1") is None
    assert db.execute("DELETE users.u1") is False

    reloaded = KansoDBQuery(db_path)
    assert reloaded.get("users.u1") is None


def test_delete_requires_argument(db):
    with pytest.raises(ValueError, match="Uso: DELETE"):
        db.execute("DELETE")


def test_save(db):
    assert db.execute("SAVE") is True

    with pytest.raises(ValueError, match="Uso: SAVE"):
        db.execute("SAVE extra")


# ---------------------------------------------------------------------------
# Parser y comandos inválidos
# ---------------------------------------------------------------------------


def test_parse_json_returns_remaining_text(db):
    value, remaining = db._parse_json('  {"a": 1}  resto')

    assert value == {"a": 1}
    assert remaining == "resto"


def test_parse_json_invalid_raises(db):
    with pytest.raises(ValueError, match="JSON inválido"):
        db._parse_json("{invalido")


def test_commands_are_case_insensitive(db):
    db.execute('set users.u1 {"name": "ana"}')

    assert db.execute("GeT users.u1")["name"] == "ana"


def test_invalid_commands(db):
    with pytest.raises(ValueError, match="no puede estar vacío"):
        db.execute("   ")

    with pytest.raises(TypeError, match="debe ser un string"):
        db.execute(123)

    with pytest.raises(ValueError, match="Comando desconocido: DROP"):
        db.execute("DROP users")
