"""Unified EditorSession: loads GameFiles + PesDatabase + optional EDIT00000000 overlay, saves safely."""

import os

from ..config import BACKUP_DIR, CACHE_DIR, GameProfile
from . import backup, gamesync, leagueflags, menuorder, worldconf
from .editfile import EditFile
from .gamefiles import GameFiles
from .kits import KitsManager
from .packmodules import install_fl27_leagues_engine
from .pesdb import PesDatabase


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
        # Said to the user once the window is open ('' = nothing)
        self.sync_note: str = ""
        if not self.db.pesdb_dir:
            self.sync_note = gamesync.update_players(self.db, self.game_files)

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
        self.watch = gamesync.FileWatch(profile.edit_file, profile.sider_dir, profile.output_livecpk_dir())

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
            # Squads, shirt numbers and line-ups as the game uses them. `place` holds the line-up order;
            # the `order` of PlayerAssignment.bin is only rewritten for the squads that change.
            gamesync.use_edit_squads(self.db, ef)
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
        if out_root is None:
            self.watch.check()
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
        if written and out_root is None and self.profile.game_id == "fl2027":
            try:
                exported = gamesync.export_for_fldailyedit(self.game_files, target_root, self.profile.edit_file)
                if exported:
                    written.append(exported)
            except OSError:
                pass  # open in Fldailyedit: refreshed on the next save
        self.db.dirty_tables.clear()
        self.modified_players.clear()
        if out_root is None:
            self.watch.accept()
        return written

    def check_save(self) -> None:
        """Raise, before anything is written, when the pending changes cannot be saved safely."""
        self.watch.check()
        gamesync.line_up_missing_clubs(self)
        if self.edit_file is not None and self.edit_file_dirty:
            gamesync.staged_edit(self)

    def save_edit_file(self, dst_path: str | None = None) -> str:
        if self.edit_file is None:
            raise ValueError("EDIT00000000 is not loaded (missing file or fl_key.bin)")
        target = dst_path or self.edit_file.path
        if dst_path is None:
            self.watch.check()
        staged = gamesync.staged_edit(self)  # raises before anything is written
        bdir = os.path.join(BACKUP_DIR, self.profile.game_id)
        if os.path.isfile(target):
            backup.make_backup(target, bdir)
        saved = staged.save(target)
        self.edit_file = staged
        if dst_path is None:
            self.watch.accept()
        self.modified_teams.clear()
        self.modified_squads.clear()
        self.modified_tactics.clear()
        return saved
