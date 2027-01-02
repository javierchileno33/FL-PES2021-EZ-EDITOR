"""Keep what the editor shows, what Sider loads and EDIT00000000 in step with each other.

Shared by EZ EDITOR and EZ MISC. EDITOR (doc 24 of the knowledge repo explains each case):
- a game update brings a newer Player.bin, which the older copy in Sider's livecpk would hide;
- with an EDIT00000000 the game takes the squads from it, not from PlayerAssignment.bin;
- the save file is checked before it is written, so an editor never leaves it damaged;
- programs that only read the game's .cpk files (Fldailyedit) get the players created here.
"""

import copy
import os

from . import cpk, lineup
from .backup import write_atomic
from .editfile import EditFile
from .gamefiles import parse_sider_roots
from .pesdb import P_REC, PESDB_PREFIX, AssignmentRecord, wesys_unpack

PLAYER_BIN = PESDB_PREFIX + "Player.bin"
WATCHED_TABLES = ("Player", "Team", "PlayerAssignment", "Tactics", "TacticsFormation",
                  "Competition", "CompetitionEntry", "CompetitionRegulation")
EXPORT_TABLES = ("Player", "Team", "PlayerAssignment", "Coach", "Tactics", "TacticsFormation")


# ------------------------------------------------------------------ Player.bin after a game update
def _records(raw: bytes) -> dict[int, bytes]:
    out: dict[int, bytes] = {}
    for off in range(0, len(raw) - P_REC + 1, P_REC):
        out.setdefault(int.from_bytes(raw[off + 8:off + 12], "little"), raw[off:off + P_REC])
    return out


def merge_players(live: dict[int, bytes], archives: list[dict[int, bytes]]) -> tuple[dict[int, bytes], int, int] | None:
    """Three-way merge of Sider's players with the newest archive (`archives`: newest first).

    The archive that `live` was made from is the one it has most in common with. Players that still
    are as in that archive take the newest data; the ones created or changed by the user stay as they
    are. Returns (players, added, updated), or None when `live` already comes from the newest archive
    or is a different database (less than half of it matches any archive).
    """
    if not live or len(archives) < 2:
        return None
    scores = []
    for arc in archives:
        same = sum(1 for pid, rec in live.items() if arc.get(pid) == rec)
        scores.append((same - sum(1 for pid in arc if pid not in live), same))
    best = max(range(len(archives)), key=lambda i: (scores[i][0], -i))
    if best == 0 or scores[best][1] * 2 < len(live):
        return None
    new, base = archives[0], archives[best]
    merged = dict(live)
    updated = added = 0
    for pid, rec in new.items():
        mine = live.get(pid)
        if mine is None:
            merged[pid] = rec
            added += 1
        elif mine != rec and base.get(pid) == mine:
            merged[pid] = rec
            updated += 1
    return (dict(sorted(merged.items())), added, updated) if added or updated else None


def update_players(db, game_files) -> str:
    """Bring in a game update hidden by Sider's Player.bin. Returns a note for the user ('' = nothing).

    Only in memory: the table is marked as changed, and the next save writes it with a backup.
    """
    if not (game_files.where(PLAYER_BIN) or "").startswith("livecpk/"):
        return ""
    if os.path.isfile(os.path.join(game_files.game_dir, "PES2021.exe")):
        return ""
    archives = [wesys_unpack(arc.read(PLAYER_BIN))[0] for arc in game_files.cpks if PLAYER_BIN in arc.files]
    live = _records(db.players.to_raw_bytes())
    result = merge_players(live, [_records(raw) for raw in archives])
    if result is None:
        return ""
    players, added, updated = result
    db.players.load_raw(b"".join(players.values()))
    db._player_order = db.players._order
    db.rebuild_indexes()
    db.dirty_tables.add("Player")
    return (
        "Football Life was updated, but Sider was still loading the older player list.\n\n"
        f"{added} new players were added and {updated} were updated. "
        "Players you created or edited were kept as they are.\n\nSave to apply it to the game."
    )


# ------------------------------------------------------------------ squads
def use_edit_squads(db, edit_file: EditFile) -> int:
    """Show each squad as EDIT00000000 has it: same players, shirt numbers and line-up order.

    The game reads squads from the save file when there is one, so PlayerAssignment.bin can be older
    (transfers made in the game, by Fldailyedit or by an update). Returns how many squads differed.
    """
    next_row = max((a.row_id for a in db.assignments), default=0) + 1
    current: dict[int, dict[int, AssignmentRecord]] = {}
    for a in db.assignments:
        current.setdefault(a.team_id, {}).setdefault(a.player_id, a)
    changed = 0
    for tid in edit_file.squads:
        squad = [(pid, num) for pid, num in edit_file.ordered_squad(tid) if pid in db.players]
        if tid not in db.teams or not squad:
            continue
        have = current.get(tid, {})
        differs = set(have) != {pid for pid, _ in squad}
        rows: dict[int, AssignmentRecord] = {}
        for place, (pid, num) in enumerate(squad):
            if pid in rows:
                continue
            a = have.get(pid)
            if a is None:
                a = AssignmentRecord(next_row, pid, tid, 0)
                next_row += 1
            if num:
                a.shirt_num = num
            if differs:
                a.order = place
            a.place = place
            rows[pid] = a
        current[tid] = rows
        changed += differs
    db.assignments = [a for rows in current.values() for a in rows.values()]
    db.rebuild_indexes()
    return changed


def first_game_plan(session) -> int | None:
    """Team of the first Game Plan of EDIT00000000, the one the game also uses for clubs missing from it."""
    e = session.edit_file
    return min(e.gp_slots, key=e.gp_slots.get) if e is not None and e.gp_slots else None


def line_up_missing_clubs(session) -> int:
    """Make the game field the right XI of the clubs EDIT00000000 has no room for. Returns how many there are.

    The file holds 750 clubs and Football Life already uses 745. For any other club the game takes the
    line-up of the FIRST Game Plan (Ireland), which are positions in Ireland's squad: new clubs started with
    strikers at full back. With that first line-up stored as 0, 1, 2... they field `order` 0..10, their own
    XI. The first team keeps its players, XI, captain and takers.
    """
    db, e = session.db, session.edit_file
    if e is None or not e.gp_slots:
        return 0
    missing = [tid for tid in db.teams if tid not in e.gp_slots and dict.get(db.team_squads, tid)]
    if not missing:
        return 0
    first = first_game_plan(session)
    if e.gp_lineup_order[first] != list(range(40)) and first in db.teams and first not in session.modified_squads:
        for i, a in enumerate(db.team_squads[first]):
            a.order = i
        session.mark_squad_modified(first)
    return len(missing)


def best_elevens(session, team_ids=None) -> int:
    """Put the best XI for its formation in each team (default: all). Returns how many teams changed.

    The formation is the one the game uses: the Game Plan in EDIT00000000, or TacticsFormation.bin for a
    team that is not in it. A team in EDIT00000000 is marked as changed, so that saving writes the squad
    there too: reordering only PlayerAssignment.bin mixes up its line-up (doc 05 of the knowledge repo, 15).
    """
    db, e = session.db, session.edit_file
    changed = 0
    for tid in list(dict.keys(db.team_squads) if team_ids is None else team_ids):
        team = db.teams.get(tid)
        if team is None or (team_ids is None and getattr(team, "is_internal_ml", False)):
            continue
        slots = list(session.team_formation(tid, 0))[:11]
        if len(slots) < 11:
            continue
        in_edit = e is not None and tid in e.gp_slots
        if in_edit:  # a starter the editor does not show (created in the game) keeps his place
            slots = [s for s, (pid, _) in zip(slots, e.ordered_squad(tid)) if pid in db.players]
        before = sorted(dict.get(db.team_squads, tid, []), key=lambda a: a.place)
        new = db.best_eleven_for_formation(tid, slots) if slots else before
        if [a.player_id for a in new] == [a.player_id for a in before]:
            continue
        for i, a in enumerate(new):
            a.order = i
        dict.__setitem__(db.team_squads, tid, new)
        db.dirty_tables.add("PlayerAssignment")
        if in_edit:
            session.mark_squad_modified(tid)
        changed += 1
    return changed


# ------------------------------------------------------------------ EDIT00000000
def staged_edit(session) -> EditFile:
    """A copy of the session's EDIT00000000 with the pending changes, repaired and checked.

    Raises ValueError, leaving everything as it was, when the result would be damaged.
    """
    db = session.db
    fit = lambda pid, role: lineup.score(db.players.get(pid), role)  # noqa: E731
    e = copy.deepcopy(session.edit_file)
    e.repair(db.players, fit)
    before = e.problems(db.players)
    for tid in session.modified_teams:
        t = db.teams.get(tid)
        if t is not None:
            e.put_team_name(tid, t.name, t.short_name)
    for tid in sorted(session.modified_squads):
        old = e.ordered_squad(tid)
        squad = [(a.player_id, a.shirt_num) for a in db.team_squads.get(tid, [])]
        for i, item in enumerate(old):  # players the editor does not show (created in the game) stay
            if item[0] not in db.players:
                squad.insert(min(i, len(squad)), item)
        if len(squad) > 40:
            raise ValueError(f"{e.teams.get(tid, (tid,))[0]} has {len(squad)} players and the limit is 40. Nothing was saved.")
        e.put_squad(tid, squad, fit)
        signed = {pid for pid, _ in squad} - {pid for pid, _ in old}
        e.release_elsewhere(tid, signed, fit, keep=session.modified_squads)
    for tid, variant in session.modified_tactics:
        e.put_gameplan_formation(tid, variant, session.team_formation(tid, variant))
    new = [text for key, text in e.problems(db.players).items() if key not in before]
    if new:
        more = f"\n(and {len(new) - 8} more)" if len(new) > 8 else ""
        raise ValueError(
            "Nothing was saved, because EDIT00000000 would be left with errors:\n- " + "\n- ".join(new[:8]) + more
        )
    return e


# ------------------------------------------------------------------ changes made by other programs
class ChangedOutside(ValueError):
    """Another program wrote the same files after they were loaded."""


class FileWatch:
    """Remembers the save file and Sider's tables as they were loaded."""

    def __init__(self, edit_path: str, sider_dir: str, out_root: str):
        self.edit_path, self.sider_dir, self.out_root = edit_path, sider_dir, out_root
        self.accept()

    def _state(self) -> dict[str, tuple]:
        paths = [self.edit_path] if self.edit_path else []
        for root in {*parse_sider_roots(self.sider_dir), self.out_root}:
            folder = os.path.join(root, *PESDB_PREFIX.strip("/").split("/"))
            if root and os.path.isdir(folder):
                paths += [os.path.join(folder, f"{t}.bin") for t in WATCHED_TABLES]
        out = {}
        for p in paths:
            if os.path.isfile(p):
                st = os.stat(p)
                out[p] = (st.st_mtime_ns, st.st_size)
        return out

    def accept(self) -> None:
        self.state = self._state()

    def changed(self) -> list[str]:
        now = self._state()
        return sorted({os.path.basename(p) for p in now.keys() | self.state.keys() if now.get(p) != self.state.get(p)})

    def check(self) -> None:
        names = self.changed()
        if names:
            raise ChangedOutside(
                "Another program changed these files after you opened them here: " + ", ".join(names) + ".\n\n"
                "Nothing was saved, because saving now would undo those changes. Close this program, open it "
                "again and repeat your changes."
            )


# ------------------------------------------------------------------ Fldailyedit
def fldailyedit_dir(edit_path: str) -> str:
    """`...\\SPGAME\\fldailyedit` for `...\\SPGAME\\Football Life\\<year>\\save\\EDIT00000000`."""
    folder = os.path.abspath(edit_path)
    for _ in range(4):
        folder = os.path.dirname(folder)
    return os.path.join(folder, "fldailyedit")


def export_for_fldailyedit(game_files, out_root: str, edit_path: str) -> str:
    """Refresh the folder chosen as "Game folder" in Fldailyedit, which cannot read Sider's tables.

    Only when that folder exists. Returns the file written, or ''.
    """
    if not edit_path or not os.path.isdir(fldailyedit_dir(edit_path)):
        return ""
    files: dict[str, bytes] = {}
    for table in EXPORT_TABLES:
        inner = f"{PESDB_PREFIX}{table}.bin"
        own = os.path.join(out_root, *inner.split("/"))
        if os.path.isfile(own):  # our folder is the first one Sider reads
            with open(own, "rb") as fh:
                files[inner] = fh.read()
        else:
            blob = game_files.read(inner)
            if blob:
                files[inner] = blob
    dst = os.path.join(fldailyedit_dir(edit_path), "download", "data_extra.cpk")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    write_atomic(dst, cpk.build(files))
    return dst
