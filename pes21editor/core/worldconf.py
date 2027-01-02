"""The editor's leagues in `fl26world.txt`, the file the FL26 / FL 2027 Sider modules read (doc 18 sections 4 and 11).

With that file in `SiderAddons\\modules`, the modules only know the leagues it lists: a league created here
and missing from it is never registered in a season, and nobody goes up or down.  So, when the file exists,
every save keeps the editor's own leagues in step with it: created -> line added, linked / unlinked -> keys
updated, deleted -> line removed.  Any other line is left byte for byte.  The file is created only when the user
asks for it (Tools > Sider modules > Promotion and relegation of new leagues): its mere existence switches the
modules to world mode.

Format (Matozanato, docs/developers/fork/world-file.md): `league <reg> key=number ... name=<text>`; `name=` is
always last and takes the rest of the line, so keys go before it.

`conf = 0` for second divisions: the game gives every CONMEBOL league of a country 4 Libertadores spots, so a
second division that keeps its first division's confederation (4) floods the Libertadores.  It is needed in
BOTH places: Competition.bin (`PesDatabase.link_promotion_relegation`) and its line here.
Works only in a NEW Master League after restarting the game.
"""

from __future__ import annotations

import os
import re

from . import backup, chaincups
from .leagueflags import _NO_COUNTRY_AREAS, flag_country, league_reg_id
from .pesdb import EXTRA_LEAGUE_REG_IDS, NATIVE_SELECTABLE_REG_IDS

FILE_NAME = "fl26world.txt"
_LEAGUE_RE = re.compile(r"^(\s*league\s+)(\d+)(\b.*)$", re.IGNORECASE)


def world_path(sider_dir: str) -> str:
    return os.path.join(sider_dir, "modules", FILE_NAME)


# Select Team slot of each regulation id, as FL Mod Studio gives them (tools/fl26world.py DEFAULT_SLOT)
SLOTS = {11: 28, 60: 40, 61: 41, 62: 42, 93: 61, 94: 62, 96: 64, 98: 66, 138: 107, 139: 108, 140: 109,
         143: 110, 144: 111, 145: 112, 146: 113}
SLOTS.update({r: 124 + 254 - r for r in range(197, 255)})
SLOTS.update({r: 182 + r - 320 for r in range(320, 500) if r not in (394, 395)})
SLOTS.update({r: 362 + r - 920 for r in range(920, 1022)})
OUR_REGS = frozenset(NATIVE_SELECTABLE_REG_IDS + EXTRA_LEAGUE_REG_IDS)
MOVES = 3  # clubs going up / down between two linked leagues


def _split_name(rest: str) -> tuple[str, str]:
    """(keys, ' name=...') of what follows `league <reg>`."""
    i = re.search(r"\sname=", rest)
    return (rest[:i.start()], rest[i.start():]) if i else (rest, "")


def _set_key(rest: str, key: str, value: int | None) -> str:
    """`rest` with `key=value` set before the name (None removes the key)."""
    keys, name = _split_name(rest)
    pat = re.compile(rf"(?<=\s){key}=\S*")
    if value is None:
        keys = re.sub(rf"\s+{key}=\S*", "", keys)
    elif pat.search(keys):
        keys = pat.sub(f"{key}={value}", keys, count=1)
    else:
        keys = f"{keys.rstrip()} {key}={value}"
    return keys + name


def _get_key(rest: str, key: str) -> int | None:
    m = re.search(rf"\s{key}=(-?\d+)(?=\s|$)", _split_name(rest)[0])
    return int(m.group(1)) if m else None


def patch_text(text: str, reg_ids: set[int]) -> tuple[str, list[int]]:
    """Return (new text, reg ids changed): `conf=0` on each `league <reg_id> ...` line of `reg_ids`."""
    return _edit_lines(text, {r: {"conf": 0} for r in reg_ids}, set())


def _edit_lines(text: str, edits: dict[int, dict], gone: set[int]) -> tuple[str, list[int]]:
    changed: list[int] = []
    out = []
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        m = _LEAGUE_RE.match(body)
        reg = int(m.group(2)) if m else None
        if reg in gone:
            changed.append(reg)
            continue
        if reg in edits:
            rest = m.group(3)
            for key, value in edits[reg].items():
                rest = _set_key(rest, key, value)
            if rest != m.group(3):
                changed.append(reg)
                body, line = m.group(1) + m.group(2) + rest, line[len(body):]
                line = body + line
        out.append(line)
    return "".join(out), changed


def _tier(db, comp_id: int) -> int:
    tier, seen = 1, {comp_id}
    up = db.get_promotion_relegation(comp_id)[0]
    while up is not None and up not in seen:
        seen.add(up)
        tier, up = tier + 1, db.get_promotion_relegation(up)[0]
    return tier


def _links(db, comp_id: int) -> dict:
    """The keys that depend on the promotion / relegation links."""
    up, low = db.get_promotion_relegation(comp_id)
    return {
        "conf": 0 if up is not None else db.competitions[comp_id].conf,
        "tier": _tier(db, comp_id),
        "above": league_reg_id(db, up) if up is not None else None,
        "promote": MOVES if up is not None else 0,
        "demote": MOVES if low is not None else 0,
    }


def league_line(db, comp_id: int, cups: list | None = None) -> str:
    """The `league` line of a league of the editor."""
    comp, reg = db.competitions[comp_id], league_reg_id(db, comp_id)
    clubs = len(db.comp_teams.get(comp_id, []))
    country = flag_country(db, comp_id)[0]
    lk = _links(db, comp_id)
    keys = [("cid", comp_id), ("region", comp.area), ("country", country), ("conf", lk["conf"]),
            ("slot", SLOTS.get(reg)), ("tier", lk["tier"]), ("above", lk["above"]), ("promote", lk["promote"]),
            ("demote", lk["demote"]), ("clubs", clubs), ("legs", 1 if clubs > 28 else 2)]
    for cup, _up, low, size in cups or ():
        if low == reg and lk["above"]:
            keys += [("cup", cup), ("cupall", 1), ("cupn", size)]
            break
    name = " ".join((comp.name_en or comp.name or comp.code).split())
    return f"league {reg} " + " ".join(f"{k}={v}" for k, v in keys if v is not None) + f" name={name}"


def _has_country(db, comp_id: int) -> bool:
    return db.competitions[comp_id].area not in _NO_COUNTRY_AREAS


def our_leagues(db) -> list[int]:
    """Leagues on the regulation ids the editor hands out to new ones, first divisions first."""
    ids = [c.id for c in db.competitions.values() if league_reg_id(db, c.id) in OUR_REGS]
    return sorted(ids, key=lambda c: (_tier(db, c), league_reg_id(db, c)))


def _listed(text: str) -> set[int]:
    """Regulation ids the file already speaks for: league lines and the phases of its split leagues."""
    out = set()
    for line in text.splitlines():
        m = _LEAGUE_RE.match(line)
        if m:
            out.add(int(m.group(2)))
        elif re.match(r"\s*g?split\s", line):
            out.update(int(x) for x in re.findall(r"\d+", line))
    return out


def sync_text(db, text: str, cups: list | None = None, every: bool = False) -> str:
    """`text` with the editor's leagues of this session in step (every=True: all of them)."""
    touched = set(our_leagues(db))
    if not every:
        touched &= getattr(db, "world_touched", set()) | getattr(db, "world_conf0", set())
    edits, listed = {}, _listed(text)
    current = {int(m.group(2)): m.group(3) for m in map(_LEAGUE_RE.match, text.splitlines()) if m}
    for cid in touched:
        reg = league_reg_id(db, cid)
        if reg in current:
            want = _links(db, cid)
            for key in ("promote", "demote"):  # a number chosen by hand or by Mod Studio stays
                if want[key] and _get_key(current[reg], key):
                    del want[key]
            edits[reg] = want
    if re.search(r"^\s*world\s+PES21EditorAIo\s*$", text, re.MULTILINE):  # our file: keep the league sizes right too
        for cid in our_leagues(db):
            reg, clubs = league_reg_id(db, cid), len(db.comp_teams.get(cid, []))
            if clubs and reg in current and _get_key(current[reg], "clubs") is not None:
                edits.setdefault(reg, {})["clubs"] = clubs
    alive = {league_reg_id(db, c) for c in db.competitions}
    gone = {r for r in getattr(db, "world_gone", set()) if r in OUR_REGS and r not in alive}
    text, _ = _edit_lines(text, edits, gone)
    new = [c for c in our_leagues(db)
           if c in touched and _has_country(db, c) and league_reg_id(db, c) not in listed - gone]
    if new:
        nl = "\r\n" if "\r\n" in text else "\n"
        if text and not text.endswith("\n"):
            text += nl
        text += "".join(league_line(db, c, cups) + nl for c in new)
    return text


def _write(path: str, text: str, backup_root: str | None) -> None:
    backup.make_backup(path, backup_root)
    backup.write_atomic(path, text.encode("utf-8", errors="surrogateescape"))


def apply(db, sider_dir: str, backup_root: str | None = None) -> str | None:
    """On save: bring an EXISTING fl26world.txt in step with this session. Returns the path if changed."""
    path = world_path(sider_dir) if sider_dir else ""
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8", errors="surrogateescape", newline="") as fh:
        text = fh.read()
    new = sync_text(db, text, chaincups.read_cups(sider_dir))
    regs = {r for r in (league_reg_id(db, c) for c in getattr(db, "world_conf0", ())) if r}
    new, _ = patch_text(new, regs)
    if new == text:
        return None
    _write(path, new, backup_root)
    return path


def set_cup(sider_dir: str, cup_reg: int, lower_reg: int, size: int, backup_root: str | None = None) -> bool:
    """With a world file, fl26chain takes the cup's leagues from it and not from its own list: say it there too."""
    path = world_path(sider_dir)
    if not os.path.isfile(path):
        return False
    with open(path, encoding="utf-8", errors="surrogateescape", newline="") as fh:
        text = fh.read()
    new, changed = _edit_lines(text, {lower_reg: {"cup": cup_reg, "cupall": 1, "cupn": size}}, set())
    if changed:
        _write(path, new, backup_root)
    return bool(changed)


def create(db, sider_dir: str, backup_root: str | None = None) -> tuple[str, list[int]]:
    """The user's request: write every league of the editor into fl26world.txt, creating the file if needed."""
    leagues = our_leagues(db)
    if not leagues:
        raise ValueError("This database has no leagues created with the editor.")
    no_country = [db.competitions[c].name for c in leagues if not _has_country(db, c)]
    if no_country:
        raise ValueError("Choose the country first for: " + ", ".join(no_country))
    path = world_path(sider_dir)
    text = "# fl26world 1\nworld PES21EditorAIo\n"
    if os.path.isfile(path):
        with open(path, encoding="utf-8", errors="surrogateescape", newline="") as fh:
            text = fh.read()
    new = sync_text(db, text, chaincups.read_cups(sider_dir), every=True)
    _write(path, new, backup_root)
    return path, leagues
