import fcntl
import os

import pytest

from agents_hub import cli
from agents_hub.config import Paths


def test_second_instance_iterm_error_no_traceback(tmp_path, monkeypatch, capsys):
    paths = Paths(tmp_path / "claude", tmp_path / "cache")
    paths.cache_dir.mkdir(parents=True)
    paths.lock_file.write_text("ttys009")
    holder = os.open(paths.lock_file, os.O_RDWR)
    fcntl.flock(holder, fcntl.LOCK_EX | fcntl.LOCK_NB)
    monkeypatch.setattr(cli, "default_paths", lambda: paths)
    monkeypatch.setattr(cli.rexterm, "in_rex", lambda: False)

    def boom(tty):
        raise cli.iterm.ItermError("no iTerm")
    monkeypatch.setattr(cli.iterm, "focus", boom)
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 1
    assert "already running" in capsys.readouterr().err
    os.close(holder)


def test_rex_hub_ignores_open_iterm_hub(tmp_path, monkeypatch):
    paths = Paths(tmp_path / "claude", tmp_path / "cache")
    paths.cache_dir.mkdir(parents=True)
    holder = os.open(paths.lock_file, os.O_RDWR | os.O_CREAT)
    fcntl.flock(holder, fcntl.LOCK_EX | fcntl.LOCK_NB)
    monkeypatch.setattr(cli, "default_paths", lambda: paths)
    monkeypatch.setattr(cli.rexterm, "in_rex", lambda: True)
    monkeypatch.setattr(cli.iterm, "own_tty", lambda: "ttys001")
    monkeypatch.setattr(cli.iterm, "focus", lambda tty: pytest.fail("must not jump to the iTerm hub"))
    ran = []
    monkeypatch.setattr(cli, "HubApp", lambda paths: type("A", (), {"run": lambda self: ran.append(1)})())
    cli.main()
    assert ran == [1]
    assert paths.rex_lock_file.read_text() == "ttys001"
    os.close(holder)
