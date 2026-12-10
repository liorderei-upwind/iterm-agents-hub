"""Rex control through the rex CLI.

Rex gives each terminal pane a block ID and puts it in REX_BLOCK in the pane's
environment. A process on a pane's tty inherits it, so `ps -E` maps tty -> block.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass

REX_TIMEOUT_S = 5
_FALLBACK_REX = ("/Users/{user}/Library/Application Support/com.superlogical.rex/RexServer/"
                 "Versions/Current/Rex Server.app/Contents/MacOS/rex")
_BLOCK_RE = re.compile(r"(?:^|\s)REX_BLOCK=(block:[0-9A-Za-z-]+)")


class RexError(RuntimeError):
    pass


@dataclass(frozen=True)
class Place:
    session_id: str
    session_label: str
    tab_index: int  # 1-based, as Rex shows tabs

    @property
    def label(self) -> str:
        return f"{self.session_label}:t{self.tab_index}"


def in_rex() -> bool:
    """True when this process runs inside a Rex pane."""
    return bool(os.environ.get("REX_BLOCK")) and rex_path() is not None


def rex_path() -> str | None:
    retVal = shutil.which("rex")
    if retVal is None:
        candidate = os.path.expanduser(_FALLBACK_REX.format(user=os.environ.get("USER", "")))
        retVal = candidate if os.access(candidate, os.X_OK) else None
    return retVal


def blocks_by_tty(ps_output: str | None = None) -> dict[str, str]:
    """Map tty name (e.g. 'ttys002') to the Rex block ID of the pane on that tty."""
    if ps_output is None:
        ps_output = subprocess.run(
            ["ps", "-Eww", "-U", str(os.getuid()), "-o", "tty=,command="],
            capture_output=True, text=True, timeout=REX_TIMEOUT_S,
            env={**os.environ, "LC_ALL": "C"}).stdout
    retVal: dict[str, str] = {}
    for line in ps_output.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) == 2 and parts[0] not in ("??", "-"):
            m = _BLOCK_RE.search(parts[1])
            if m:
                retVal.setdefault(parts[0].removeprefix("/dev/"), m.group(1))
    return retVal


def places() -> dict[str, Place]:
    """Map block ID to its session and tab position, for every Rex session."""
    retVal: dict[str, Place] = {}
    for s in _rex_json("ls").get("sessions", []):
        sid = s.get("session_id")
        if not sid:
            continue
        inspected = _rex_json("session", "inspect", sid)
        label = inspected.get("label") or s.get("label") or sid[-8:]
        for ti, w in enumerate(inspected.get("windows", []), start=1):
            for layer in w.get("layers", []):
                for b in layer.get("blocks", []):
                    if b.get("block_id"):
                        retVal[b["block_id"]] = Place(sid, label, ti)
    return retVal


def tab_map() -> dict[str, str]:
    """Map tty name to a '<session>:t<tab>' label."""
    block_by_tty = blocks_by_tty()
    place_by_block = places() if block_by_tty else {}
    return {tty: place_by_block[b].label for tty, b in block_by_tty.items() if b in place_by_block}


def focus(tty: str) -> bool:
    block = blocks_by_tty().get(tty)
    retVal = False
    if block is not None and block in places():
        _rex("focus", "-s", block, block)
        retVal = True
    return retVal


def new_tab(cwd: str, argv: list[str], label: str | None = None) -> None:
    """Open a tab in this pane's session and run argv there through the login shell."""
    args = ["window", "new"]
    if label:
        args.append(label)
    args += ["-c", cwd, "--", *argv]
    _rex(*args)


def _rex_json(*args: str) -> dict:
    try:
        retVal = json.loads(_rex(*args, "--json"))
    except ValueError as e:
        raise RexError("rex returned no JSON") from e
    return retVal if isinstance(retVal, dict) else {}


def _rex(*args: str) -> str:
    exe = rex_path()
    if exe is None:
        raise RexError("rex CLI not found")
    try:
        proc = subprocess.run([exe, *args], capture_output=True, text=True, timeout=REX_TIMEOUT_S)
    except subprocess.TimeoutExpired as e:
        raise RexError("Rex did not answer in time") from e
    if proc.returncode != 0:
        raise RexError(proc.stderr.strip() or "rex failed")
    return proc.stdout
