"""Unified EditorSession: loads GameFiles + PesDatabase + optional EDIT00000000 overlay, saves safely."""

import os
import shutil
import sys

from ..config import BACKUP_DIR, CACHE_DIR, GameProfile
from . import backup, leagueflags, menuorder, rating, worldconf
from .editfile import EditFile
from .gamefiles import GameFiles
from .kits import KitsManager
from .pesdb import PesDatabase

FL27_LUA_MODULES = (
    "fl26caps.lua",
    "fl26regs2000.lua",
    "fl26hdr255.lua",
    "fl26slots465.lua",
)


def _resources_dir() -> str:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, "pes21editor", "resources")
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "resources")


def install_fl27_leagues_engine(sider_dir: str, backup_root: str | None = None) -> list[str]:
    """Install Matozanato's MIT-licensed FL 2027 Sider Lua capacity modules into `sider_dir\\modules`
    and register them in `sider.ini` (with automatic backup).
    """
    if os.path.isfile(os.path.join(sider_dir or "", "PES2021.exe")):
        raise ValueError("The FL26 modules patch FL_2027.exe and stop PES 2021 from starting; they are not installed on PES 2021.")
    if not sider_dir or not os.path.isdir(sider_dir):
        raise ValueError("Sider folder not configured or does not exist.")
    src_dir = os.path.join(_resources_dir(), "sider_fl27")
    if not os.path.isdir(src_dir):
        raise FileNotFoundError(f"Bundled Sider Lua modules not found: {src_dir}")

    mod_dir = os.path.join(sider_dir, "modules")
    os.makedirs(mod_dir, exist_ok=True)
    installed: list[str] = []
    for name in FL27_LUA_MODULES:
        src = os.path.join(src_dir, name)
        dst = os.path.join(mod_dir, name)
        if os.path.isfile(src):
            shutil.copy2(src, dst)
            installed.append(dst)

    ini_path = os.path.join(sider_dir, "sider.ini")
    if os.path.isfile(ini_path):
        backup.make_backup(ini_path, backup_root)
        with open(ini_path, encoding="utf-8", errors="replace") as fh:
            lines = fh.readlines()
        lower_set = {m.lower() for m in FL27_LUA_MODULES}
        cleaned = [
            ln for ln in lines
            if not any(m in ln.lower() for m in lower_set)
            and "fl 2027 new leagues engine" not in ln.lower()
        ]
        block = ["\n; FL 2027 New Leagues Engine (Matozanato, MIT)\n"] + [
            f'\tlua.module = "{m}"\n' for m in FL27_LUA_MODULES
        ]
        insert_idx = None
        for i, ln in enumerate(cleaned):
            if ln.strip().lower().startswith("luajit.ext.enabled"):
                insert_idx = i + 1
                break
        if insert_idx is None:
            cleaned.extend(block)
        else:
            cleaned[insert_idx:insert_idx] = block
        with open(ini_path, "w", encoding="utf-8") as fh:
            fh.writelines(cleaned)
    return installed


# Load order of the Mod Studio / FL26 pack's modules (taken from a working pack install).
PACK_LUA_ORDER = (
    "fl26gameguard.lua", "fl26caps.lua", "fl26match.lua", "fl26appcap.lua", "fl26regs600.lua",
    "fl26slots250.lua", "fl26slot7.lua", "fl26guards.lua", "fl26regfast.lua", "fl26walk.lua",
    "fl26compcache.lua", "fl26joindll.lua", "fl26hdr255.lua", "fl26chain.lua", "fl26comptab.lua",
    "fl26slotnames.lua", "fl26clubs.lua", "fl26regen.lua", "fl26editlist.lua", "fl26edit.lua",
    "fl26rank.lua", "fl26deeprank.lua", "fl26reg128.lua", "fl26catlist.lua", "fl26squadlist.lua",
    "fl26confgroups.lua", "fl26swiss.lua", "fl26augseason.lua", "fl26lateguards.lua",
    "fl26seasonend.lua", "fl26wm.lua",
)
# Superseded by our own larger-capacity modules when those are installed.
_PACK_SUPERSEDED = {"fl26regs600.lua": "fl26regs2000.lua", "fl26slots250.lua": "fl26slots465.lua"}


def install_fl27_pack_modules(sider_dir: str, backup_root: str | None = None) -> tuple[list[str], list[str]]:
    """Copy the bundled FL26 pack modules (`resources/sider_pack`, .lua/.dll/.bin) into
    `sider_dir\\modules` and register the missing ones in `sider.ini`, in the pack's order.

    Never overwrites a module that is already there, never removes or reorders a line already in
    sider.ini, and skips `fl26regs600` / `fl26slots250` when `fl26regs2000` / `fl26slots465` are
    registered (they do the same with a larger capacity). Returns (files copied, modules registered).
    """
    if os.path.isfile(os.path.join(sider_dir or "", "PES2021.exe")):
        raise ValueError("The FL26 modules patch FL_2027.exe and stop PES 2021 from starting; they are not installed on PES 2021.")
    if not sider_dir or not os.path.isdir(sider_dir):
        raise ValueError("Sider folder not configured or does not exist.")
    src_dir = os.path.join(_resources_dir(), "sider_pack")
    if not os.path.isdir(src_dir):
        raise FileNotFoundError(f"Bundled pack modules not found: {src_dir}")
    mod_dir = os.path.join(sider_dir, "modules")
    os.makedirs(mod_dir, exist_ok=True)
    copied: list[str] = []
    for name in sorted(os.listdir(src_dir)):
        dst = os.path.join(mod_dir, name)
        if not os.path.exists(dst):
            shutil.copy2(os.path.join(src_dir, name), dst)
            copied.append(name)

    registered: list[str] = []
    ini_path = os.path.join(sider_dir, "sider.ini")
    if not os.path.isfile(ini_path):
        return copied, registered
    with open(ini_path, encoding="utf-8", errors="replace", newline="") as fh:
        text = fh.read()
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(nl)

    def active_modules() -> set[str]:
        out = set()
        for ln in lines:
            t = ln.strip()
            if t.lower().startswith("lua.module"):
                out.add(t.split("=", 1)[1].strip().strip('"').replace("/", "\\").lower())
        return out

    have = active_modules()
    todo = []
    for name in PACK_LUA_ORDER:
        if name.lower() in have or not os.path.isfile(os.path.join(mod_dir, name)):
            continue
        sup = _PACK_SUPERSEDED.get(name)
        if sup and sup.lower() in have:
            continue
        todo.append(name)
    if todo:
        backup.make_backup(ini_path, backup_root)
        idx = None
        for i, ln in enumerate(lines):
            t = ln.strip().lower()
            if t.startswith("lua.module") and "fl26" in t:
                idx = i
        if idx is None:
            idx = next((i for i, ln in enumerate(lines) if ln.strip().lower().startswith("luajit.ext.enabled")), None)
        block = [f'\tlua.module = "{m}"' for m in todo]
        if idx is None:
            lines.extend(block)
        else:
            lines[idx + 1:idx + 1] = block
        with open(ini_path, "w", encoding="utf-8", newline="") as fh:
            fh.write(nl.join(lines))
        registered = todo
    return copied, registered


def ensure_sider_livecpk_root(sider_dir: str, folder_name: str, backup_root: str | None = None) -> bool:
    """Ensure `cpk.root = ".\\livecpk\\<folder_name>"` is registered FIRST in sider.ini.

    If it already exists below another `cpk.root` (such as FLOTPE), moves it to the top so
    saved pesdb tables are never shadowed by older overrides.
    """
    if not sider_dir:
        return False
    ini_path = os.path.join(sider_dir, "sider.ini")
    if not os.path.isfile(ini_path):
        return False
    target_line = f'cpk.root = ".\\livecpk\\{folder_name}"'
    with open(ini_path, encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()

    first_cpk_idx = None
    existing_idx = None
    for i, line in enumerate(lines):
        s = line.strip()
        if not s or s.startswith(";"):
            continue
        if s.lower().startswith("cpk.root"):
            if first_cpk_idx is None:
                first_cpk_idx = i
            if folder_name.lower() in s.lower():
                existing_idx = i

    if existing_idx is not None and existing_idx == first_cpk_idx:
        return False

    backup.make_backup(ini_path, backup_root)
    if existing_idx is not None:
        line_to_move = lines.pop(existing_idx)
        lines.insert(first_cpk_idx if first_cpk_idx is not None else 0, line_to_move)
    else:
        insert_idx = first_cpk_idx
        if insert_idx is None:
            for i, line in enumerate(lines):
                if line.strip().lower().startswith("livecpk.enabled"):
                    insert_idx = i + 1
                    break
        if insert_idx is None:
            lines.append("\n" + target_line + "\n")
        else:
            lines.insert(insert_idx, target_line + "\n")
    with open(ini_path, "w", encoding="utf-8") as fh:
        fh.writelines(lines)
    return True


class EditorSession:
    """Holds the active game's virtual FS, database, EDIT00000000 overlay, and kits manager."""

    def __init__(self, profile: GameProfile):
        self.profile = profile
        toc_cache = os.path.join(CACHE_DIR, f"toc_{profile.game_id}")
        self.game_files = GameFiles(profile.game_dir, profile.sider_dir, cache_dir=toc_cache)

        # Load pesdb from explicit pesdb_dir if valid, otherwise directly from GameFiles (livecpk -> CPK)
        if profile.pesdb_dir and os.path.isfile(os.path.join(profile.pesdb_dir, "Team.bin")):
            self.db = PesDatabase(profile.pesdb_dir)
        else:
            self.db = PesDatabase(self.game_files)

        self.edit_file: EditFile | None = None
        self.edit_error: str = ""
        self._try_load_edit_overlay()
        try:
            leagueflags.load_overrides(self.db, profile.sider_dir)
        except Exception:
            pass
        try:
            menuorder.load(self.db, profile.sider_dir)
        except Exception:
            pass
        try:
            # the game's real league order, logged by flmenuorder.lua in sider.log
            menuorder.load_game_order(self.db, profile.game_dir, profile.sider_dir)
        except Exception:
            pass

        self.kits = KitsManager(
            self.game_files,
            sider_dir=profile.sider_dir,
            output_livecpk_dir=profile.output_livecpk_dir(),
        )
        self.modified_players: set[int] = set()
        self.modified_teams: set[int] = set()
        self.modified_squads: set[int] = set()
        self.modified_tactics: set[tuple[int, int]] = set()  # (team_id, variant)

    @property
    def output_livecpk_dir(self) -> str:
        """Same attribute name as FL: OTPE's session, used by the shared core/kitreg.py."""
        return self.profile.output_livecpk_dir()

    @property
    def sider_dir(self) -> str:
        return self.profile.sider_dir

    def _try_load_edit_overlay(self) -> None:
        ef_path = self.profile.edit_file
        kf_path = self.profile.key_file
        if not ef_path or not os.path.isfile(ef_path) or not kf_path or not os.path.isfile(kf_path):
            # No EDIT00000000: the game fields PlayerAssignment `order` 0..10 as the Starting XI,
            # so show squads in that order (what the game uses), not a computed best XI.
            return
        try:
            with open(kf_path, "rb") as fh:
                key_blob = fh.read()
            ef = EditFile(ef_path, key_blob)
            self.edit_file = ef
            # Apply team names from EDIT00000000 over base pesdb. Players are always shown as they
            # are in Player.bin: the option file stores them in a different format.
            for tid, (tname, tshort) in ef.teams.items():
                if tid in self.db.teams and tname and tname.strip() != "-":
                    self.db.teams[tid].name = tname
                    if tshort and tshort.strip() != "-":
                        self.db.teams[tid].short_name = tshort
            # Reorder every team's squad to match the real EDIT00000000 Game Plan Starting XI
            for tid in list(self.db.team_squads.keys()):
                ordered = ef.ordered_squad(tid)
                if not ordered:
                    continue
                by_pid = {a.player_id: a for a in self.db.team_squads[tid]}
                new_squad = []
                seen = set()
                for pid, num in ordered:
                    a = by_pid.get(pid)
                    if a is not None and pid not in seen:
                        if num:
                            a.shirt_num = num
                        new_squad.append(a)
                        seen.add(pid)
                for a in self.db.team_squads[tid]:
                    if a.player_id not in seen:
                        new_squad.append(a)
                # CRITICAL: Do NOT mutate `a.order` here!
                # `EDIT00000000` Game Plan stores `lineup_order[0..39]` as indices into the original
                # `PlayerAssignment.bin` `order` sequence. Overwriting `a.order` and saving
                # `PlayerAssignment.bin` causes FL_2027.exe to double-permute the lineup (putting
                # bench defenders/GKs into the Starting XI).
                dict.__setitem__(self.db.team_squads, tid, new_squad)
        except Exception as exc:
            self.edit_error = str(exc)
            self.edit_file = None
            # EDIT00000000 unreadable: show PlayerAssignment `order`, which is what the game uses then.

    def team_formation(self, team_id: int, variant: int = 0):
        """Return the 11 FormationSlots from EDIT00000000 Game Plan if present, else TacticsFormation.bin."""
        if self.edit_file is not None and team_id in self.edit_file.gp_formations:
            vlist = self.edit_file.gp_formations[team_id]
            if vlist and len(vlist[variant % len(vlist)]) == 11:
                return vlist[variant % len(vlist)]
        return self.db.team_formation(team_id, variant)

    @property
    def is_dirty(self) -> bool:
        return bool(
            self.db.dirty_tables
            or self.modified_players
            or self.modified_teams
            or self.modified_squads
            or self.modified_tactics
        )

    @property
    def edit_file_dirty(self) -> bool:
        """Changes that live in EDIT00000000: names, squads and formations (players go to Player.bin)."""
        return bool(self.modified_teams or self.modified_squads or self.modified_tactics)

    def players_overridden_by_game(self) -> list[str]:
        """Modified players the option file also holds: the game uses that copy, not Player.bin."""
        if self.edit_file is None:
            return []
        return [self.db.players[pid].name for pid in sorted(self.modified_players)
                if pid in self.edit_file.player_slots and pid in self.db.players]

    def _slot_fit(self, player_id: int, role: int) -> int:
        """How good a player is in a formation role (used to replace a starter who left)."""
        return rating.fit(self.db.players.get(player_id), role)

    def update_formation(self, team_id: int, variant: int, slots) -> None:
        self.db.set_team_formation(team_id, variant, slots)
        if self.edit_file is not None and team_id in self.edit_file.gp_formations:
            self.edit_file.put_gameplan_formation(team_id, variant, slots)
        self.modified_tactics.add((team_id, variant % 3))

    def mark_player_modified(self, player_id: int) -> None:
        self.db.mark_player_dirty(player_id)
        self.modified_players.add(player_id)

    def mark_team_modified(self, team_id: int) -> None:
        self.db.mark_team_dirty(team_id)
        self.modified_teams.add(team_id)

    def mark_squad_modified(self, team_id: int) -> None:
        self.db.dirty_tables.add("PlayerAssignment")
        self.modified_squads.add(team_id)

    def save_livecpk(self, out_root: str | None = None, register_sider: bool = True) -> list[str]:
        target_root = out_root or self.profile.output_livecpk_dir()
        if not target_root:
            raise ValueError("No output livecpk folder configured")
        bdir = os.path.join(BACKUP_DIR, self.profile.game_id)
        pesdb_dir = os.path.join(target_root, "common", "etc", "pesdb")
        tables = set(self.db.dirty_tables)
        if tables and out_root is None:
            tables |= self.db.stale_tables(target_root)
        for tbl in tables:
            existing = os.path.join(pesdb_dir, f"{tbl}.bin")
            if os.path.isfile(existing):
                backup.make_backup(existing, bdir)
        written = self.db.write_livecpk(target_root, tables)
        if register_sider and self.profile.sider_dir and out_root is None:
            ensure_sider_livecpk_root(self.profile.sider_dir, self.profile.output_livecpk_name, bdir)
            if self.profile.game_id == "fl2027":
                try:
                    flags = leagueflags.install(self.db, self.profile.sider_dir, backup_root=bdir)
                    if flags and written:
                        written.append(flags)
                except Exception:
                    pass
                try:
                    wc = worldconf.apply(self.db, self.profile.sider_dir, backup_root=bdir)
                    if wc and written:
                        written.append(wc)
                except Exception:
                    pass
                try:
                    mo = menuorder.install(self.db, self.profile.sider_dir, backup_root=bdir)
                    if mo and written:
                        written.append(mo)
                except Exception:
                    pass
            # Auto-install FL 2027 Sider Lua capacity modules if custom leagues/teams are present
            needs_lua = (
                self.profile.game_id == "fl2027"
                and (any(cid >= 150 for cid in self.db.competitions) or len(self.db.teams) > 745)
            )
            if needs_lua:
                caps_path = os.path.join(self.profile.sider_dir, "modules", "fl26caps.lua")
                if not os.path.isfile(caps_path):
                    try:
                        install_fl27_leagues_engine(self.profile.sider_dir, backup_root=bdir)
                    except Exception:
                        pass
        self.db.dirty_tables.clear()
        self.modified_players.clear()
        return written

    def save_edit_file(self, dst_path: str | None = None) -> str:
        if self.edit_file is None:
            raise ValueError("EDIT00000000 is not loaded (missing file or fl_key.bin)")
        target = dst_path or self.edit_file.path
        bdir = os.path.join(BACKUP_DIR, self.profile.game_id)
        if os.path.isfile(target):
            backup.make_backup(target, bdir)

        # Player changes are saved in Player.bin (save_livecpk); clean what older versions left here.
        self.edit_file.remove_misplaced_players(self.db.players)
        self.edit_file.repair_roles()
        for tid in self.modified_teams:
            t = self.db.teams.get(tid)
            if t is not None:
                self.edit_file.put_team_name(tid, t.name, t.short_name)
        for tid in self.modified_squads:
            squad = [(a.player_id, a.shirt_num) for a in self.db.team_squads.get(tid, [])]
            self.edit_file.put_squad(tid, squad, self._slot_fit)
        for tid, var in self.modified_tactics:
            slots = self.team_formation(tid, var)
            self.edit_file.put_gameplan_formation(tid, var, slots)

        saved = self.edit_file.save(target)
        self.modified_teams.clear()
        self.modified_squads.clear()
        self.modified_tactics.clear()
        return saved
