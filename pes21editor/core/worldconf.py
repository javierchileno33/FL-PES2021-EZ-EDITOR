"""conf = 0 for second divisions in `fl26world.txt` (doc 18 section 11).

The game gives every CONMEBOL league of a country 4 Libertadores spots, so a second division that keeps its
first division's confederation (4) floods the Libertadores.  The fix needs `conf = 0` in BOTH places at once:
Competition.bin (done by `PesDatabase.link_promotion_relegation`) and the league's line of `fl26world.txt`
(done here).  Only an EXISTING world file is edited, and only the `conf=` field of an existing `league <reg>`
line: this module never creates the file (its mere existence switches the FL26 modules to world mode).
Works only in a NEW Master League after restarting the game.
"""

from __future__ import annotations

import os
import re

from . import backup
from .leagueflags import league_reg_id

FILE_NAME = "fl26world.txt"
_LEAGUE_RE = re.compile(r"^(\s*league\s+)(\d+)(\b.*)$", re.IGNORECASE)
_CONF_RE = re.compile(r"(\bconf=)\d+")


def world_path(sider_dir: str) -> str:
    return os.path.join(sider_dir, "modules", FILE_NAME)


def patch_text(text: str, reg_ids: set[int]) -> tuple[str, list[int]]:
    """Return (new text, reg ids changed): `conf=0` on each `league <reg_id> ...` line of `reg_ids`."""
    changed: list[int] = []
    out = []
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        eol = line[len(body):]
        m = _LEAGUE_RE.match(body)
        if m and int(m.group(2)) in reg_ids:
            rest = m.group(3)
            if _CONF_RE.search(rest):
                new_rest = _CONF_RE.sub(r"\g<1>0", rest, count=1)
            else:
                new_rest = rest + " conf=0"
            if new_rest != rest:
                changed.append(int(m.group(2)))
                body = m.group(1) + m.group(2) + new_rest
        out.append(body + eol)
    return "".join(out), changed


def apply(db, sider_dir: str, backup_root: str | None = None) -> str | None:
    """Write conf=0 into fl26world.txt for the second divisions linked this session. Returns the path if changed."""
    ids = getattr(db, "world_conf0", None)
    path = world_path(sider_dir) if sider_dir else ""
    if not ids or not os.path.isfile(path):
        return None
    regs = {r for r in (league_reg_id(db, c) for c in ids) if r}
    if not regs:
        return None
    with open(path, encoding="utf-8", errors="replace", newline="") as fh:
        text = fh.read()
    new, changed = patch_text(text, regs)
    if not changed:
        return None
    backup.make_backup(path, backup_root)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(new)
    return path
