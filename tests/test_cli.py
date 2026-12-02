import sys

import pytest

from kansodb import cli
from kansodb.engine import KansoDBLite


def run_cli(monkeypatch, argv, inputs):
    iterator = iter(inputs)
    monkeypatch.setattr(sys, "argv", ["kdb", *argv])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(iterator))
    cli.main()


def test_help_and_exit(monkeypatch, tmp_path, capsys):
    db_path = tmp_path / "cli.kdb"

    run_cli(monkeypatch, [str(db_path), "-e", "false", "-c", "false"], ["HELP", "EXIT"])

    out = capsys.readouterr().out
    assert "KansoDBLite CLI" in out
    assert "SET coleccion.objeto" in out
    assert "CLI cerrada." in out
    assert db_path.exists()


def test_set_and_get_from_cli(monkeypatch, tmp_path, capsys):
    db_path = tmp_path / "cli.kdb"

    run_cli(
        monkeypatch,
        [str(db_path), "-e", "false", "-c", "false"],
        ['SET users.u1 {"name": "ana"}', "GET users.u1", "EXIT"],
    )

    out = capsys.readouterr().out
    assert '"name": "ana"' in out
    assert KansoDBLite(db_path).get("users.u1")["name"] == "ana"


def test_command_error_is_reported(monkeypatch, tmp_path, capsys):
    db_path = tmp_path / "cli.kdb"

    run_cli(monkeypatch, [str(db_path), "-e", "false", "-c", "false"], ["GET", "EXIT"])

    out = capsys.readouterr().out
    assert "Error: Uso: GET coleccion.objeto" in out


def test_empty_input_is_ignored(monkeypatch, tmp_path, capsys):
    db_path = tmp_path / "cli.kdb"

    run_cli(monkeypatch, [str(db_path), "-e", "false", "-c", "false"], ["", "   ", "EXIT"])

    out = capsys.readouterr().out
    assert "Error" not in out


def test_keyboard_interrupt_exits_cleanly(monkeypatch, tmp_path, capsys):
    db_path = tmp_path / "cli.kdb"

    def interrupt(_prompt=""):
        raise KeyboardInterrupt

    monkeypatch.setattr(sys, "argv", ["kdb", str(db_path), "-e", "false", "-c", "false"])
    monkeypatch.setattr("builtins.input", interrupt)

    cli.main()

    out = capsys.readouterr().out
    assert "CLI cerrada." in out


def test_encrypted_and_compressed_database_from_cli(monkeypatch, tmp_path, capsys):
    db_path = tmp_path / "cli.kdb"

    run_cli(
        monkeypatch,
        [str(db_path), "-p", "secret", "-e", "true", "-c", "true"],
        ['SET users.u1 {"name": "ana"}', "EXIT"],
    )

    reloaded = KansoDBLite(db_path, password="secret")

    assert reloaded.encrypted is True
    assert reloaded.compressed is True
    assert reloaded.get("users.u1")["name"] == "ana"
    assert "CLI cerrada." in capsys.readouterr().out


def test_flags_are_optional(monkeypatch, tmp_path, capsys):
    """La CLI debería abrir sin -e/-c; los flags tienen valores por defecto."""
    db_path = tmp_path / "cli.kdb"

    run_cli(monkeypatch, [str(db_path)], ["EXIT"])

    out = capsys.readouterr().out
    assert "KansoDBLite CLI" in out
    assert db_path.exists()
