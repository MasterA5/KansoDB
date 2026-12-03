import pytest

from kansodb.engine import HEADER, KansoDB
from kansodb.serializer import KDBSerializer


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "test.kdb"


@pytest.fixture
def db(db_path):
    return KansoDB(db_path)


def write_raw(path, magic, flags, payload):
    path.write_bytes(HEADER.pack(magic, flags) + payload)
    return path


# ---------------------------------------------------------------------------
# Creación, propiedades y formato del archivo
# ---------------------------------------------------------------------------


def test_creates_database_file_with_header(db_path, db):
    raw = db_path.read_bytes()

    assert db_path.exists()
    assert raw[:4] == b"KDB1"
    assert raw[4] == 0  # sin flags
    assert db.encrypted is False
    assert db.compressed is False


def test_properties(db_path):
    db = KansoDB(db_path, url="http://localhost")

    assert db.db == db_path
    assert db.url == "http://localhost"
    assert db.schemas == {}


def test_creates_missing_parent_directories(tmp_path):
    nested = tmp_path / "a" / "b" / "deep.kdb"

    db = KansoDB(nested)

    assert nested.exists()
    assert db.get("users.u1") is None


# ---------------------------------------------------------------------------
# CRUD básico
# ---------------------------------------------------------------------------


def test_set_and_get_document(db):
    obj_id = db.set("users.u1", {"name": "ana"})

    document = db.get("users.u1")

    assert isinstance(obj_id, str) and obj_id
    assert document == {"name": "ana", "_id": obj_id}


def test_set_preserves_provided_id(db):
    db.set("users.u1", {"_id": "custom-id", "name": "ana"})

    assert db.get("users.u1")["_id"] == "custom-id"


def test_set_copies_input_document(db):
    original = {"name": "ana"}
    db.set("users.u1", original)

    assert "_id" not in original
    assert db.get("users.u1") is not original


def test_set_rejects_non_dict(db):
    with pytest.raises(TypeError):
        db.set("users.u1", ["no", "es", "dict"])


def test_split_parts_allows_collection_only_key(db):
    # Una key sin punto representa la colección completa (objeto None).
    assert db._split_parts("users") == ("users", None)


def test_split_parts_ignores_segments_after_the_second(db):
    assert db._split_parts("a.b.c") == ("a", "b")


def test_split_parts_preserves_empty_segments(db):
    assert db._split_parts(".b") == ("", "b")
    assert db._split_parts("a.") == ("a", "")


def test_get_missing_collection_and_object_return_none(db):
    assert db.get("nothing.here") is None
    db.set("users.u1", {"name": "ana"})
    assert db.get("users.missing") is None


def test_get_collection_returns_all_documents(db):
    db.set("users.u1", {"name": "ana"})
    db.set("users.u2", {"name": "luis"})

    collection = db.get("users")

    assert set(collection) == {"u1", "u2"}
    assert collection["u1"]["name"] == "ana"
    assert collection["u2"]["name"] == "luis"


def test_get_missing_collection_only_returns_none(db):
    assert db.get("nothing") is None


def test_get_single_field(db):
    db.set("users.u1", {"name": "ana", "age": 30})

    assert db.get("users.u1:name") == "ana"
    assert db.get("users.u1:age") == 30


def test_get_field_errors(db):
    db.set("users.u1", {"name": "ana"})

    with pytest.raises(ValueError, match="Invalid Reference To Field"):
        db.get("users.u1:missing")

    with pytest.raises(TypeError, match="non-existent or non-dict"):
        db.get("users.missing:name")


# ---------------------------------------------------------------------------
# Subcolecciones
# ---------------------------------------------------------------------------


def test_get_nested_subcollection_field(db):
    db.set(
        "users.user1",
        {
            "name": "agus",
            "account": {
                "username": "aaguss",
                "email": "agus@gmail.com",
                "preferences": {"theme": "dark"},
            },
        },
    )

    assert db.get("users.user1:account.preferences:theme") == "dark"


def test_get_nested_subcollection_object(db):
    db.set(
        "users.user1",
        {"account": {"username": "aaguss", "preferences": {"theme": "dark"}}},
    )

    assert db.get("users.user1:account.preferences") == {"theme": "dark"}
    assert db.get("users.user1:account") == {
        "username": "aaguss",
        "preferences": {"theme": "dark"},
    }


def test_get_nested_subcollection_accepts_mixed_separators(db):
    db.set("users.user1", {"account": {"preferences": {"theme": "dark"}}})

    assert db.get("users.user1:account.preferences.theme") == "dark"
    assert db.get("users.user1.account.preferences.theme") == "dark"


def test_get_nested_subcollection_errors(db):
    db.set("users.user1", {"name": "agus", "account": {"username": "aaguss"}})

    with pytest.raises(ValueError, match="Invalid Reference To Field"):
        db.get("users.user1:account.missing")

    with pytest.raises(TypeError, match="non-existent or non-dict"):
        db.get("users.user1:name.foo")

    with pytest.raises(TypeError, match="non-existent or non-dict"):
        db.get("users.missing:account.theme")

    assert db.get("users.missing") is None


def test_update_document(db):
    db.set("users.u1", {"name": "ana", "age": 30})

    assert db.update("users.u1", {"age": 31}) is True
    assert db.get("users.u1")["age"] == 31
    assert db.get("users.u1")["name"] == "ana"


def test_update_missing_returns_false(db):
    assert db.update("nothing.here", {"x": 1}) is False

    db.set("users.u1", {"name": "ana"})
    assert db.update("users.missing", {"x": 1}) is False


def test_delete_document(db):
    db.set("users.u1", {"name": "ana"})

    assert db.delete("users.u1") is True
    assert db.get("users.u1") is None
    assert db.delete("users.u1") is False
    assert db.delete("nothing.here") is False


def test_delete_single_field(db):
    db.set("users.u1", {"name": "ana", "age": 30})

    assert db.delete("users.u1:age") is True

    document = db.get("users.u1")
    assert document["name"] == "ana"
    assert "age" not in document
    with pytest.raises(ValueError):
        db.get("users.u1:age")


def test_get_collection(db):
    db.set("users.u1", {"name": "ana"})

    collection = db.get_colecction("users")

    assert list(collection) == ["u1"]
    assert db.get_colecction("missing") is None


# ---------------------------------------------------------------------------
# Búsquedas
# ---------------------------------------------------------------------------


def test_find_returns_first_match(db):
    db.set("users.u1", {"name": "ana", "age": 30})
    db.set("users.u2", {"name": "luis", "age": 25})

    assert db.find("users", {"name": "luis"})["name"] == "luis"
    assert db.find("users", {"name": "nadie"}) is None
    assert db.find("missing", {"name": "luis"}) is None


def test_find_with_multiple_criteria(db):
    db.set("users.u1", {"name": "ana", "age": 30})
    db.set("users.u2", {"name": "ana", "age": 25})

    assert db.find("users", {"name": "ana", "age": 25})["age"] == 25


def test_findall_returns_all_matches(db):
    db.set("users.u1", {"name": "ana", "age": 30})
    db.set("users.u2", {"name": "ana", "age": 25})
    db.set("users.u3", {"name": "luis", "age": 25})

    matches = db.findall("users", {"name": "ana"})

    assert len(matches) == 2
    assert db.findall("users", {"name": "nadie"}) == []
    assert db.findall("missing", {"name": "ana"}) == []


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


def test_register_schema_and_persist(db_path, db):
    assert db.register_schema("User", {"name": "string", "age": {"type": "integer"}}) is True

    reloaded = KansoDB(db_path)

    assert reloaded.schemas["User"] == {"name": "string", "age": {"type": "integer"}}


def test_register_schema_duplicate_returns_false(db):
    db.register_schema("User", {"name": "string"})

    assert db.register_schema("User", {"name": "string"}) is False


def test_register_schema_validation(db):
    with pytest.raises(ValueError, match="cannot be empty"):
        db.register_schema("", {"name": "string"})

    with pytest.raises(TypeError, match="must be a dictionary"):
        db.register_schema("User", ["name"])

    with pytest.raises(ValueError, match="non-empty strings"):
        db.register_schema("User", {"": "string"})

    with pytest.raises(TypeError, match="Invalid definition"):
        db.register_schema("User", {"name": 123})

    with pytest.raises(ValueError, match="Unsupported schema type"):
        db.register_schema("User", {"name": "unknown"})

    with pytest.raises(ValueError, match="Unsupported schema type"):
        db.register_schema("User", {"name": {}})


def test_set_with_unknown_schema_raises(db):
    with pytest.raises(ValueError, match="Schema not found"):
        db.set("users.u1", {"name": "ana"}, schema="User")


def test_schema_required_field(db):
    db.register_schema("User", {"name": "string"})

    with pytest.raises(ValueError, match="Missing required field: name"):
        db.set("users.u1", {}, schema="User")


def test_schema_type_validation(db):
    db.register_schema("User", {"name": "string", "age": "int"})

    with pytest.raises(TypeError, match="expected string, got int"):
        db.set("users.u1", {"name": 1, "age": 20}, schema="User")

    # bool no debe aceptarse como int
    with pytest.raises(TypeError, match="expected int, got bool"):
        db.set("users.u1", {"name": "ana", "age": True}, schema="User")


def test_schema_optional_and_default(db):
    db.register_schema(
        "User",
        {
            "name": "string",
            "age": {"type": "int", "optional": True},
            "active": {"type": "bool", "default": True},
            "role": {"type": "string", "optional": True, "default": "user"},
        },
    )

    db.set("users.u1", {"name": "ana"}, schema="User")

    document = db.get("users.u1")
    assert "age" not in document
    assert document["active"] is True
    assert document["role"] == "user"


def test_schema_max_length_string(db):
    db.register_schema("User", {"name": {"type": "string", "max_length": 3}})

    db.set("users.u1", {"name": "ana"}, schema="User")

    with pytest.raises(ValueError, match="exceeds max_length=3"):
        db.set("users.u2", {"name": "abcd"}, schema="User")


def test_schema_max_length_integer(db):
    db.register_schema("User", {"age": {"type": "int", "max_length": 10}})

    db.set("users.u1", {"age": 10}, schema="User")

    with pytest.raises(ValueError, match="exceeds max_length=10"):
        db.set("users.u2", {"age": 11}, schema="User")


def test_schema_invalid_max_length(db):
    db.register_schema("User", {"name": {"type": "string", "max_length": "x"}})

    with pytest.raises(ValueError, match="non-negative integer"):
        db.set("users.u1", {"name": "ana"}, schema="User")

    db.register_schema("List", {"items": {"type": "list", "max_length": 2}})

    with pytest.raises(TypeError, match="not supported"):
        db.set("lists.l1", {"items": [1]}, schema="List")


# ---------------------------------------------------------------------------
# Persistencia y formato binario
# ---------------------------------------------------------------------------


def test_save_and_reload_plain_database(db_path, db):
    db.set("users.u1", {"name": "ana", "age": 30})
    db.set("users.u2", {"name": "luis", "age": 25})

    assert db.save() is True

    reloaded = KansoDB(db_path)

    assert reloaded.get("users.u1")["name"] == "ana"
    assert len(reloaded.findall("users", {})) == 2
    assert reloaded.encrypted is False
    assert reloaded.compressed is False


def test_load_legacy_payload_without_format_key(db_path):
    payload = KDBSerializer.encode({"users": {"u1": {"name": "legacy"}}})
    write_raw(db_path, b"KDB1", 0, payload)

    db = KansoDB(db_path)

    assert db.get("users.u1") == {"name": "legacy"}
    assert db.schemas == {}


def test_load_rejects_invalid_files(tmp_path):
    empty = tmp_path / "empty.kdb"
    empty.write_bytes(b"")

    with pytest.raises(ValueError, match="Unable to load"):
        KansoDB(empty)

    short = tmp_path / "short.kdb"
    short.write_bytes(b"KDB")

    with pytest.raises(ValueError, match="Unable to load"):
        KansoDB(short)

    bad_magic = write_raw(tmp_path / "magic.kdb", b"XXXX", 0, KDBSerializer.encode({}))

    with pytest.raises(ValueError, match="Unable to load"):
        KansoDB(bad_magic)

    bad_flags = write_raw(tmp_path / "flags.kdb", b"KDB1", 0b100, KDBSerializer.encode({}))

    with pytest.raises(ValueError, match="Unable to load"):
        KansoDB(bad_flags)


# ---------------------------------------------------------------------------
# Cifrado
# ---------------------------------------------------------------------------


def test_encrypted_database_requires_password(db_path):
    with pytest.raises(ValueError, match="Password is required"):
        KansoDB(db_path, encrypted=True)


def test_encrypted_database_roundtrip(db_path):
    db = KansoDB(db_path, encrypted=True, password="secret")
    db.set("users.u1", {"name": "ana"})
    db.save()

    raw = db_path.read_bytes()
    assert raw[4] & 1  # FLAG_ENCRYPTED

    reloaded = KansoDB(db_path, password="secret")

    assert reloaded.encrypted is True
    assert reloaded.get("users.u1")["name"] == "ana"


def test_encrypted_database_wrong_password(db_path):
    db = KansoDB(db_path, encrypted=True, password="secret")
    db.set("users.u1", {"name": "ana"})
    db.save()

    with pytest.raises(ValueError, match="Incorrect password or corrupted"):
        KansoDB(db_path, password="wrong")


def test_encrypted_database_without_password_on_load(db_path):
    db = KansoDB(db_path, encrypted=True, password="secret")
    db.save()

    # Sin contraseña la base cifrada no debe abrir.
    with pytest.raises(ValueError):
        KansoDB(db_path)


# ---------------------------------------------------------------------------
# Compresión y combinación con cifrado
# ---------------------------------------------------------------------------


def test_compressed_database_roundtrip(db_path):
    db = KansoDB(db_path, compressed=True)
    db.set("users.u1", {"name": "ana"})
    assert db.save() is True

    raw = db_path.read_bytes()
    assert raw[4] & 2  # FLAG_COMPRESSED

    reloaded = KansoDB(db_path)

    assert reloaded.compressed is True
    assert reloaded.get("users.u1")["name"] == "ana"


def test_encrypted_and_compressed_database_roundtrip(db_path):
    db = KansoDB(db_path, encrypted=True, compressed=True, password="secret")
    db.set("users.u1", {"name": "ana"})
    assert db.save() is True

    raw = db_path.read_bytes()
    assert raw[4] == 3  # ambos flags

    reloaded = KansoDB(db_path, password="secret")

    assert reloaded.encrypted is True
    assert reloaded.compressed is True
    assert reloaded.get("users.u1")["name"] == "ana"
