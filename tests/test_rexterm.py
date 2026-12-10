from agents_hub import rexterm


PS = """\
ttys001  /bin/zsh -l TERM=xterm REX_BLOCK=block:aaa-1 HOME=/u
ttys001  claude --resume x PATH=/bin REX_BLOCK=block:aaa-1
ttys004  claude NOREX_BLOCK=block:zzz
??       /usr/sbin/daemon REX_BLOCK=block:ccc-3
ttys007  vim FOO=1
"""


def test_blocks_by_tty_reads_env():
    assert rexterm.blocks_by_tty(PS) == {"ttys001": "block:aaa-1"}


def test_tab_map_labels(monkeypatch):
    monkeypatch.setattr(rexterm, "blocks_by_tty", lambda: {"ttys001": "block:aaa-1", "ttys002": "block:gone"})
    monkeypatch.setattr(rexterm, "places", lambda: {"block:aaa-1": rexterm.Place("session:1", "Work", 3)})
    assert rexterm.tab_map() == {"ttys001": "Work:t3"}


def test_places_walks_windows(monkeypatch):
    def fake(*args):
        if args[0] == "ls":
            return {"sessions": [{"session_id": "session:1", "label": "Work"}]}
        return {"label": "Work", "windows": [
            {"layers": [{"blocks": [{"block_id": "block:a"}]}]},
            {"layers": [{"blocks": [{"block_id": "block:b"}, {"block_id": "block:c"}]}]}]}
    monkeypatch.setattr(rexterm, "_rex_json", fake)
    got = rexterm.places()
    assert got["block:a"].label == "Work:t1" and got["block:c"].label == "Work:t2"


def test_new_tab_args(monkeypatch):
    calls = []
    monkeypatch.setattr(rexterm, "_rex", lambda *a: calls.append(a) or "")
    rexterm.new_tab("/my dir", ["claude", "--resume", "a b"], label="Topic")
    assert calls == [("window", "new", "Topic", "-c", "/my dir", "--", "claude", "--resume", "a b")]


def test_focus_uses_block_session(monkeypatch):
    calls = []
    monkeypatch.setattr(rexterm, "blocks_by_tty", lambda: {"ttys001": "block:a"})
    monkeypatch.setattr(rexterm, "places", lambda: {"block:a": rexterm.Place("session:1", "Work", 1)})
    monkeypatch.setattr(rexterm, "_rex", lambda *a: calls.append(a) or "")
    assert rexterm.focus("ttys001") is True
    assert calls == [("focus", "-s", "block:a", "block:a")]
    assert rexterm.focus("ttys009") is False
